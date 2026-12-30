// Package stardrop owns a promotion ledger independent of paid top-ups and QQ.
package stardrop

import (
	"context"
	"database/sql"
	"errors"
	"fmt"

	"github.com/shopspring/decimal"
)

var (
	ErrInvalid  = errors.New("invalid promotion input")
	ErrConflict = errors.New("promotion state changed")
)

type Store struct{ DB *sql.DB }

// Both the application Ent transaction and database/sql implement this subset.
type Tx interface {
	ExecContext(context.Context, string, ...any) (sql.Result, error)
	QueryContext(context.Context, string, ...any) (*sql.Rows, error)
}

// Capture runs only inside the original successful credit transaction, while
// the user and source rows are locked. The campaign and source switches at
// credit time are authoritative, regardless of when a code was created.
// The settings share lock serializes changes with credits. No backfill.
// The two savepoints preserve a valid deposit on promotion failure and retain
// a captured receipt for ordered reconciliation if issuance fails.
func Capture(ctx context.Context, tx Tx, uid, codeID int64, source string) error {
	if _, err := tx.ExecContext(ctx, "SAVEPOINT stardrop_capture"); err != nil {
		return err
	}
	result, err := tx.ExecContext(ctx, `INSERT INTO stardrop_events(period_id,code_id,user_id,source,amount,version,threshold_cents,min_cents,max_cents,user_limit,total_limit)
 SELECT s.id,r.id,r.used_by,r.type,r.value,s.version,s.threshold_cents,s.min_cents,s.max_cents,s.user_limit,s.total_limit
 FROM redeem_codes r JOIN users u ON u.id=r.used_by CROSS JOIN stardrop_settings s
 WHERE r.id=$1 AND r.used_by=$2 AND r.type=$3 AND r.status='used' AND r.value>0 AND u.role='user' AND u.deleted_at IS NULL
 AND s.ended_at IS NULL AND s.enabled
 AND ((r.type='balance' AND s.codes_enabled) OR (r.type='admin_balance' AND s.admin_enabled))
 FOR SHARE OF s
 ON CONFLICT(code_id) DO NOTHING`, codeID, uid, source)
	if err != nil {
		_, restore := tx.ExecContext(ctx, "ROLLBACK TO SAVEPOINT stardrop_capture")
		return errors.Join(err, restore)
	}
	n, err := result.RowsAffected()
	if err != nil || n == 0 {
		return err
	}
	if _, err = tx.ExecContext(ctx, "SAVEPOINT stardrop_issue"); err != nil {
		return err
	}
	if err = issue(ctx, tx, uid); err != nil {
		_, restore := tx.ExecContext(ctx, "ROLLBACK TO SAVEPOINT stardrop_issue")
		return fmt.Errorf("pending stardrop receipt: %w", errors.Join(err, restore))
	}
	return nil
}

type progress struct {
	remainder decimal.Decimal
	step      int
	issued    int
}

// A partially filled box keeps the threshold it started with. Subsequent
// boxes use the new threshold. Keep all eight decimals, never round up. The
// bounded loop also handles an arbitrarily large deposit without int overflow.
func advance(prior, amount decimal.Decimal, first, threshold, available int) progress {
	p := progress{remainder: prior.Add(amount), step: first}
	for p.issued < available {
		cost := decimal.New(int64(p.step), -2)
		if p.remainder.LessThan(cost) {
			break
		}
		p.remainder = p.remainder.Sub(cost)
		p.issued++
		p.step = threshold
	}
	if p.issued == available {
		p.remainder = decimal.Zero
		p.step = threshold
	}
	return p
}

// Process the oldest committed qualification first. User lock is held by
// either the balance credit or Retry. Supply is locked last across users.
func issue(ctx context.Context, tx Tx, uid int64) error {
	rows, err := tx.QueryContext(ctx, `SELECT e.id,e.period_id,e.amount,e.threshold_cents,COALESCE(prev.remainder,0),
 CASE WHEN prev.remainder>0 THEN prev.next_step_cents ELSE e.threshold_cents END,
 GREATEST(0,LEAST(e.user_limit-(SELECT count(*) FROM stardrop_boxes b JOIN stardrop_events a ON a.id=b.event_id WHERE b.user_id=e.user_id AND a.period_id=e.period_id),e.total_limit-s.issued))
 FROM stardrop_events e JOIN stardrop_supply s ON s.id=e.period_id JOIN stardrop_settings r ON r.id=e.period_id
 LEFT JOIN LATERAL (SELECT remainder,next_step_cents FROM stardrop_events p WHERE p.user_id=e.user_id AND p.processed_at IS NOT NULL
   AND p.period_id>=r.progress_from AND (p.period_id,p.id)<(e.period_id,e.id) ORDER BY p.period_id DESC,p.id DESC LIMIT 1) prev ON true
 WHERE e.user_id=$1 AND e.processed_at IS NULL ORDER BY e.id LIMIT 1 FOR UPDATE OF s,e`, uid)
	if err != nil {
		return err
	}
	defer func() { _ = rows.Close() }()
	if !rows.Next() {
		return rows.Err()
	}
	var id, periodID int64
	var prior, amount decimal.Decimal
	var first, threshold, available int
	if err = rows.Scan(&id, &periodID, &amount, &threshold, &prior, &first, &available); err != nil {
		return err
	}
	if err = rows.Close(); err != nil {
		return err
	}
	p := advance(prior, amount, first, threshold, available)
	if p.issued > 0 {
		if _, err = tx.ExecContext(ctx, `INSERT INTO stardrop_boxes(event_id,user_id,ordinal) SELECT $1,$2,generate_series(1,$3::int)`, id, uid, p.issued); err != nil {
			return err
		}
		if _, err = tx.ExecContext(ctx, `UPDATE stardrop_supply SET issued=issued+$1 WHERE id=$2`, p.issued, periodID); err != nil {
			return err
		}
	}
	_, err = tx.ExecContext(ctx, `UPDATE stardrop_events SET prior=$1,first_step_cents=$2,available=$3,issued=$4,remainder=$5,next_step_cents=$6,processed_at=clock_timestamp() WHERE id=$7`, prior, first, available, p.issued, p.remainder, p.step, id)
	return err
}

func (s Store) Retry(ctx context.Context, eventID int64) error {
	tx, err := s.DB.BeginTx(ctx, nil)
	if err != nil {
		return err
	}
	defer func() { _ = tx.Rollback() }()
	var uid int64
	err = tx.QueryRowContext(ctx, `SELECT u.id FROM users u JOIN stardrop_events e ON u.id=e.user_id WHERE e.id=$1 AND u.deleted_at IS NULL FOR UPDATE OF u`, eventID).Scan(&uid)
	if errors.Is(err, sql.ErrNoRows) {
		return ErrInvalid
	}
	if err != nil {
		return err
	}
	var oldest int64
	if err = tx.QueryRowContext(ctx, `SELECT COALESCE(min(id),0) FROM stardrop_events WHERE user_id=$1 AND processed_at IS NULL`, uid).Scan(&oldest); err != nil {
		return err
	}
	if oldest != eventID {
		return ErrConflict
	}
	if err = issue(ctx, tx, uid); err != nil {
		return err
	}
	return tx.Commit()
}
