package stardrop

import (
	"context"
	"crypto/rand"
	"database/sql"
	"errors"
	"math/big"
	"time"

	"github.com/lib/pq"
	"github.com/shopspring/decimal"
)

// This is the entire user-facing contract. Unopened boxes have no preselected
// prize. No private limits, reward range or source identifiers leave the server.
type Box struct {
	PeriodID int64      `json:"period_id"`
	ID       int64      `json:"id"`
	Issued   time.Time  `json:"issued_at"`
	Opened   *time.Time `json:"opened_at,omitempty"`
	Cents    int        `json:"cents,omitempty"`
}
type Wallet struct {
	PeriodID         int64           `json:"period_id"`
	Name             string          `json:"name"`
	Started          bool            `json:"started"`
	Ended            bool            `json:"ended"`
	CurrentThreshold int             `json:"current_threshold_cents"`
	Enabled          bool            `json:"enabled"`
	Codes            bool            `json:"codes_enabled"`
	Admin            bool            `json:"admin_enabled"`
	Full             bool            `json:"full"`
	Pending          bool            `json:"pending"`
	Progress         decimal.Decimal `json:"progress"`
	Threshold        int             `json:"threshold_cents"`
	Boxes            []Box           `json:"boxes"`
}

func (s Store) Wallet(ctx context.Context, uid int64) (Wallet, error) {
	w := Wallet{Boxes: []Box{}}
	tx, err := s.DB.BeginTx(ctx, &sql.TxOptions{ReadOnly: true, Isolation: sql.LevelRepeatableRead})
	if err != nil {
		return w, err
	}
	defer func() { _ = tx.Rollback() }()
	err = tx.QueryRowContext(ctx, `SELECT r.id,r.name,r.started_at IS NOT NULL,r.ended_at IS NOT NULL,r.threshold_cents,r.enabled,r.codes_enabled,r.admin_enabled,
 s.issued>=r.total_limit OR r.user_limit<=(SELECT count(*) FROM stardrop_boxes b JOIN stardrop_events a ON a.id=b.event_id WHERE b.user_id=$1 AND a.period_id=r.id),
 EXISTS(SELECT 1 FROM stardrop_events WHERE user_id=$1 AND processed_at IS NULL),
 COALESCE(p.remainder,0),CASE WHEN p.remainder>0 THEN p.next_step_cents ELSE r.threshold_cents END
 FROM (SELECT * FROM stardrop_settings ORDER BY id DESC LIMIT 1) r JOIN stardrop_supply s USING(id)
 LEFT JOIN LATERAL (SELECT remainder,next_step_cents FROM stardrop_events WHERE user_id=$1 AND processed_at IS NOT NULL
   AND period_id BETWEEN r.progress_from AND r.id ORDER BY period_id DESC,id DESC LIMIT 1) p ON true`, uid).
		Scan(&w.PeriodID, &w.Name, &w.Started, &w.Ended, &w.CurrentThreshold, &w.Enabled, &w.Codes, &w.Admin, &w.Full, &w.Pending, &w.Progress, &w.Threshold)
	if err != nil {
		return w, err
	}
	rows, err := tx.QueryContext(ctx, `SELECT e.period_id,b.id,b.issued_at,b.opened_at,CASE WHEN b.opened_at IS NOT NULL THEN COALESCE(c.cents,0) ELSE 0 END
 FROM stardrop_boxes b JOIN stardrop_events e ON e.id=b.event_id LEFT JOIN stardrop_credits c ON b.id=c.box_id WHERE b.user_id=$1 ORDER BY b.opened_at DESC NULLS FIRST,b.id`, uid)
	if err != nil {
		return w, err
	}
	defer func() { _ = rows.Close() }()
	for rows.Next() {
		var b Box
		if err = rows.Scan(&b.PeriodID, &b.ID, &b.Issued, &b.Opened, &b.Cents); err != nil {
			return w, err
		}
		w.Boxes = append(w.Boxes, b)
	}
	if err = rows.Err(); err != nil {
		return w, err
	}
	return w, tx.Commit()
}

type Award struct {
	Count int `json:"count"`
	Cents int `json:"cents"`
}

// Explicit IDs make a retry refer to the exact same set, never to the next
// unopened box. Reject stale or mixed batches in full, and refresh the wallet.
func (s Store) Open(ctx context.Context, uid int64, ids []int64) (Award, error) {
	if uid <= 0 || len(ids) == 0 || len(ids) > 100 {
		return Award{}, ErrInvalid
	}
	tx, err := s.DB.BeginTx(ctx, nil)
	if err != nil {
		return Award{}, err
	}
	defer func() { _ = tx.Rollback() }()
	var before, after decimal.Decimal
	err = tx.QueryRowContext(ctx, `SELECT balance FROM users WHERE id=$1 AND role='user' AND status='active' AND deleted_at IS NULL FOR UPDATE`, uid).Scan(&before)
	if errors.Is(err, sql.ErrNoRows) {
		return Award{}, ErrInvalid
	}
	if err != nil {
		return Award{}, err
	}
	rows, err := tx.QueryContext(ctx, `SELECT b.id,e.min_cents,e.max_cents FROM stardrop_boxes b JOIN stardrop_events e ON e.id=b.event_id
 WHERE b.user_id=$1 AND b.id=ANY($2) AND b.opened_at IS NULL ORDER BY b.id FOR UPDATE OF b`, uid, pq.Array(ids))
	if err != nil {
		return Award{}, err
	}
	defer func() { _ = rows.Close() }()
	var ordered []int64
	var cents []int64
	var a Award
	for rows.Next() {
		var id, low, high int64
		if err = rows.Scan(&id, &low, &high); err != nil {
			return Award{}, err
		}
		n, drawErr := rand.Int(rand.Reader, big.NewInt(high-low+1))
		if drawErr != nil {
			return Award{}, drawErr
		}
		prize := low + n.Int64()
		ordered = append(ordered, id)
		cents = append(cents, prize)
		a.Cents += int(prize)
		a.Count++
	}
	if err = rows.Err(); err != nil {
		return Award{}, err
	}
	if a.Count != len(ids) {
		return Award{}, ErrConflict
	}
	result, err := tx.ExecContext(ctx, `WITH prizes AS (SELECT * FROM unnest($2::bigint[],$3::integer[]) AS p(id,cents)),
 opened AS (UPDATE stardrop_boxes b SET opened_at=clock_timestamp() FROM prizes p WHERE b.id=p.id AND b.user_id=$1 AND b.opened_at IS NULL RETURNING b.id,b.user_id,p.cents)
 INSERT INTO stardrop_credits(box_id,user_id,cents) SELECT id,user_id,cents FROM opened`, uid, pq.Array(ordered), pq.Array(cents))
	if err != nil {
		return Award{}, err
	}
	n, err := result.RowsAffected()
	if err != nil {
		return Award{}, err
	}
	if n != int64(a.Count) {
		return Award{}, ErrConflict
	}
	// Direct promotional credit, never a redeem code, referral or paid recharge.
	err = tx.QueryRowContext(ctx, `UPDATE users SET balance=balance+$1::numeric/100,updated_at=now() WHERE id=$2 RETURNING balance`, a.Cents, uid).Scan(&after)
	if err != nil {
		return Award{}, err
	}
	if !after.Sub(before).Equal(decimal.New(int64(a.Cents), -2)) {
		return Award{}, errors.New("stardrop credit mismatch")
	}
	if err = tx.Commit(); err != nil {
		return Award{}, err
	}
	return a, nil
}
