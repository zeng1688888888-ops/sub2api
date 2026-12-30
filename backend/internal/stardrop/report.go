package stardrop

import (
	"context"
	"database/sql"
	"strconv"
	"strings"
	"time"
	"unicode/utf8"

	"github.com/Wei-Shaw/sub2api/internal/checkin"
)

type Filter struct {
	PeriodID int64  `form:"period_id"`
	Kind     string `form:"kind"`
	Start    string `form:"start"`
	End      string `form:"end"`
	User     string `form:"user"`
	Source   string `form:"source"`
	State    string `form:"state"`
	ID       int64  `form:"id"`
	Issues   bool   `form:"issues"`
	Page     int    `form:"page,default=1"`
}

type Row struct {
	PeriodID  int64      `json:"period_id,omitempty"`
	UserID    int64      `json:"user_id"`
	Email     string     `json:"email"`
	Username  string     `json:"username"`
	Source    string     `json:"source"`
	State     string     `json:"state"`
	Issue     string     `json:"issue"`
	Date      string     `json:"date"`
	Streak    int        `json:"streak,omitempty"`
	EventID   int64      `json:"event_id,omitempty"`
	CodeID    int64      `json:"code_id,omitempty"`
	BoxID     int64      `json:"box_id,omitempty"`
	Amount    string     `json:"amount,omitempty"`
	Prior     string     `json:"prior,omitempty"`
	Remainder string     `json:"remainder,omitempty"`
	Step      int        `json:"step_cents,omitempty"`
	Count     int        `json:"count,omitempty"`
	Created   *time.Time `json:"created_at,omitempty"`
	Issued    *time.Time `json:"issued_at,omitempty"`
	Opened    *time.Time `json:"opened_at,omitempty"`
	Cents     int        `json:"cents"`
}

// Period totals are independent of date, user and status filters. A box
// opened after rollover still belongs to the period that issued it.
type Period struct {
	Rules
	Issued         int    `json:"issued"`
	Opened         int    `json:"opened"`
	Paid           int64  `json:"paid_cents"`
	Reserved       int64  `json:"reserved_cents"`
	SupplyMismatch bool   `json:"supply_mismatch"`
	Pending        int    `json:"pending"`
	FirstPending   string `json:"first_pending,omitempty"`
}

type Report struct {
	Periods        []Period `json:"periods,omitempty"`
	Today          string   `json:"today"`
	Start          string   `json:"start"`
	End            string   `json:"end"`
	Total          int      `json:"total"`
	Cents          int64    `json:"cents"`
	Issues         int      `json:"issues"`
	Unverified     int      `json:"unverified"`
	SpendMismatch  []string `json:"spend_mismatch"`
	Issued         int      `json:"issued"`
	Reserved       int64    `json:"reserved_cents"`
	SupplyMismatch bool     `json:"supply_mismatch"`
	Rows           []Row    `json:"rows"`
}

// Compare the original credit, snapshot and streak, never today's settings.
// A legacy QQ import is continuity evidence, not a new payment. An exhausted
// budget may legitimately reduce a reward (including down to zero).
const checkinRows = `SELECT 0::bigint AS period_id,d.user_id,d.source,d.checked_on::text AS day,d.streak,
 0::bigint AS event_id,0::bigint AS code_id,0::bigint AS box_id,'' AS amount,'' AS prior,'' AS remainder,0 AS step,0 AS issued,
 NULL::timestamptz AS created_at,NULL::timestamptz AS issued_at,NULL::timestamptz AS opened_at,
 COALESCE(a.credited_cents,d.base_cents+d.bonus_cents) AS cents,
 CASE WHEN a.user_id IS NULL THEN 'unverified' WHEN d.limited THEN 'limited' ELSE 'checked' END AS state,
 CASE WHEN d.streak<>COALESCE(prev.streak,0)+1 THEN 'streak'
 WHEN a.user_id IS NULL AND d.checked_on>(SELECT (started_at AT TIME ZONE 'Asia/Shanghai')::date FROM daily_checkin_audit_start WHERE id=1) THEN 'missing_receipt'
 WHEN a.credited_cents<>d.base_cents+d.bonus_cents THEN 'credit'
 WHEN d.base_cents>a.max_cents OR d.bonus_cents>a.expected_bonus_cents
 OR (NOT d.limited AND (d.base_cents<a.min_cents OR d.bonus_cents<>a.expected_bonus_cents)) THEN 'range'
 ELSE '' END AS issue
 FROM daily_checkins d LEFT JOIN daily_checkin_receipts a USING(user_id,checked_on)
 LEFT JOIN daily_checkins prev ON prev.user_id=d.user_id AND prev.checked_on=d.checked_on-1
 WHERE d.source<>'legacy' AND d.checked_on BETWEEN $1::date AND $2::date`

// One row per box, or one per qualification with no box. Include both the
// acquisition and opening days. Check the original source and independently
// recalculate entitlement, including a carried threshold and supply limits.
const boxRows = `SELECT e.period_id,e.user_id,e.source,(e.created_at AT TIME ZONE 'Asia/Shanghai')::date::text AS day,0 AS streak,
 e.id AS event_id,e.code_id,COALESCE(b.id,0) AS box_id,e.amount::text,COALESCE(e.prior::text,'') AS prior,
 COALESCE(e.remainder::text,'') AS remainder,COALESCE(e.first_step_cents,0) AS step,COALESCE(e.issued,0) AS issued,
 e.created_at,b.issued_at,b.opened_at,COALESCE(c.cents,0) AS cents,
 CASE WHEN e.processed_at IS NULL THEN 'pending' WHEN e.available=0 THEN 'capped'
 WHEN b.id IS NULL THEN 'progress' WHEN b.opened_at IS NULL THEN 'ready' ELSE 'opened' END AS state,
 CASE WHEN e.processed_at IS NULL THEN 'pending'
 WHEN r.id IS NULL THEN 'source_missing'
 WHEN r.used_by IS DISTINCT FROM e.user_id OR r.type<>e.source OR r.value<>e.amount OR r.status<>'used' THEN 'source'
 WHEN e.issued<>(SELECT count(*) FROM stardrop_boxes z WHERE z.event_id=e.id)
 OR b.ordinal>e.issued OR e.issued>e.user_limit OR e.issued>e.total_limit OR e.issued<>LEAST(e.available,
 CASE WHEN 100*(e.prior+e.amount)<e.first_step_cents THEN 0 ELSE 1+floor((100*(e.prior+e.amount)-e.first_step_cents)/e.threshold_cents) END) THEN 'quantity'
 WHEN e.prior<>COALESCE(p.remainder,0) OR e.first_step_cents<>CASE WHEN p.remainder>0 THEN p.next_step_cents ELSE e.threshold_cents END
 OR 100*e.remainder<>CASE WHEN e.issued=e.available THEN 0 WHEN e.issued=0 THEN 100*(e.prior+e.amount)
 ELSE 100*(e.prior+e.amount)-e.first_step_cents-(e.issued-1)*e.threshold_cents END THEN 'progress'
 WHEN (b.opened_at IS NULL)<>(c.box_id IS NULL) THEN 'credit'
 WHEN c.cents NOT BETWEEN e.min_cents AND e.max_cents THEN 'range' ELSE '' END AS issue
 FROM stardrop_events e JOIN stardrop_settings cfg ON cfg.id=e.period_id LEFT JOIN redeem_codes r ON r.id=e.code_id
 LEFT JOIN stardrop_boxes b ON b.event_id=e.id LEFT JOIN stardrop_credits c ON c.box_id=b.id
 LEFT JOIN LATERAL (SELECT remainder,next_step_cents FROM stardrop_events v WHERE v.user_id=e.user_id AND v.processed_at IS NOT NULL
   AND v.period_id>=cfg.progress_from AND (v.period_id,v.id)<(e.period_id,e.id) ORDER BY v.period_id DESC,v.id DESC LIMIT 1) p ON true
 WHERE (e.created_at >= ($1::date::timestamp AT TIME ZONE 'Asia/Shanghai') AND e.created_at < (($2::date+1)::timestamp AT TIME ZONE 'Asia/Shanghai'))
 OR (b.opened_at >= ($1::date::timestamp AT TIME ZONE 'Asia/Shanghai') AND b.opened_at < (($2::date+1)::timestamp AT TIME ZONE 'Asia/Shanghai'))
 OR (b.issued_at >= ($1::date::timestamp AT TIME ZONE 'Asia/Shanghai') AND b.issued_at < (($2::date+1)::timestamp AT TIME ZONE 'Asia/Shanghai'))`

const reportTail = `) SELECT q.*,COALESCE(u.email,''),COALESCE(u.username,''),count(*) OVER (),sum(q.cents) OVER (),
 count(*) FILTER(WHERE q.issue<>'') OVER (),count(*) FILTER(WHERE q.state='unverified') OVER ()
 FROM q LEFT JOIN users u ON q.user_id=u.id AND u.deleted_at IS NULL
 WHERE ($3='' OR q.user_id::text=$3 OR ($4<>'' AND (strpos(lower(u.email),lower($4))>0 OR strpos(lower(u.username),lower($4))>0)))
 AND ($10::bigint=0 OR q.period_id=$10)
 AND ($5='' OR q.source=$5) AND ($6='' OR q.state=$6) AND ($7::bigint=0 OR $7 IN (q.event_id,q.code_id,q.box_id)) AND (NOT $8::bool OR q.issue<>'')
 ORDER BY GREATEST(q.opened_at,q.issued_at,q.created_at) DESC,q.day DESC,q.event_id DESC,q.box_id DESC,q.user_id LIMIT 20 OFFSET $9`

func (s Store) Report(ctx context.Context, f Filter, now time.Time) (Report, error) {
	today := now.In(checkin.Beijing).Format(time.DateOnly)
	if f.Start == "" {
		f.Start = today
	}
	if f.End == "" {
		f.End = f.Start
	}
	start, e1 := time.Parse(time.DateOnly, f.Start)
	end, e2 := time.Parse(time.DateOnly, f.End)
	user := strings.TrimSpace(f.User)
	if e1 != nil || e2 != nil || start.Year() < 1 || end.Before(start) || end.Sub(start) > 30*24*time.Hour || f.End > today || f.Page < 1 || f.Page > 1_000_000 || f.ID < 0 || f.PeriodID < 0 || (f.Kind == "checkin" && f.PeriodID != 0) || !utf8.ValidString(user) || len(user) > 255 || strings.ContainsRune(user, 0) || len(f.State) > 20 || len(f.Source) > 20 {
		return Report{}, ErrInvalid
	}
	query := boxRows
	if f.Kind == "checkin" {
		query = checkinRows
	} else if f.Kind != "boxes" {
		return Report{}, ErrInvalid
	}
	term := user
	if strings.HasPrefix(user, "#") {
		user = strings.TrimPrefix(user, "#")
		if _, err := strconv.ParseUint(user, 10, 64); err != nil {
			return Report{}, ErrInvalid
		}
		term = ""
	} else if _, err := strconv.ParseUint(user, 10, 64); err == nil {
		term = ""
	}
	r := Report{Start: f.Start, End: f.End, Today: today, Rows: []Row{}, SpendMismatch: []string{}}
	tx, err := s.DB.BeginTx(ctx, &sql.TxOptions{ReadOnly: true, Isolation: sql.LevelRepeatableRead})
	if err != nil {
		return Report{}, err
	}
	defer func() { _ = tx.Rollback() }()
	if f.Kind == "checkin" {
		// Compare complete days even when the visible ledger is filtered by user.
		days, err := tx.QueryContext(ctx, `WITH sums AS (SELECT checked_on,sum(base_cents+bonus_cents) cents FROM daily_checkins WHERE checked_on BETWEEN $1 AND $2 AND source<>'legacy' GROUP BY checked_on)
   SELECT checked_on::text FROM sums FULL JOIN daily_checkin_spend s USING(checked_on) WHERE checked_on BETWEEN $1 AND $2 AND COALESCE(sums.cents,0)<>COALESCE(s.cents,0) ORDER BY 1`, f.Start, f.End)
		if err != nil {
			return Report{}, err
		}
		defer func() { _ = days.Close() }()
		for days.Next() {
			var d string
			if err = days.Scan(&d); err != nil {
				return Report{}, err
			}
			r.SpendMismatch = append(r.SpendMismatch, d)
		}
		if err = days.Err(); err != nil {
			return Report{}, err
		}
	} else {
		if err = r.periodTotals(ctx, tx, f.PeriodID); err != nil {
			return Report{}, err
		}
	}
	rows, err := tx.QueryContext(ctx, `WITH q AS (`+query+reportTail, f.Start, f.End, user, term, f.Source, f.State, f.ID, f.Issues, (f.Page-1)*20, f.PeriodID)
	if err != nil {
		return Report{}, err
	}
	defer func() { _ = rows.Close() }()
	for rows.Next() {
		var x Row
		if err = rows.Scan(&x.PeriodID, &x.UserID, &x.Source, &x.Date, &x.Streak, &x.EventID, &x.CodeID, &x.BoxID, &x.Amount, &x.Prior, &x.Remainder, &x.Step, &x.Count, &x.Created, &x.Issued, &x.Opened, &x.Cents, &x.State, &x.Issue, &x.Email, &x.Username, &r.Total, &r.Cents, &r.Issues, &r.Unverified); err != nil {
			return Report{}, err
		}
		r.Rows = append(r.Rows, x)
	}
	if err = rows.Err(); err != nil {
		return Report{}, err
	}
	return r, tx.Commit()
}

func (r *Report) periodTotals(ctx context.Context, tx *sql.Tx, selected int64) error {
	rows, err := tx.QueryContext(ctx, `WITH totals AS (
        SELECT e.period_id,count(*) actual,count(b.opened_at) opened,sum(c.cents) paid,
          sum(e.max_cents) FILTER(WHERE b.opened_at IS NULL) reserved
        FROM stardrop_boxes b JOIN stardrop_events e ON b.event_id=e.id LEFT JOIN stardrop_credits c ON c.box_id=b.id
        GROUP BY e.period_id
    ), unsettled AS (
        SELECT period_id,count(*) pending,(min(created_at) AT TIME ZONE 'Asia/Shanghai')::date::text first_pending
        FROM stardrop_events WHERE processed_at IS NULL GROUP BY period_id
    ) SELECT `+ruleColumns+`,s.issued,COALESCE(t.opened,0),COALESCE(t.paid,0),COALESCE(t.reserved,0),
        s.issued<>COALESCE(t.actual,0),COALESCE(u.pending,0),COALESCE(u.first_pending,'')
        FROM stardrop_settings JOIN stardrop_supply s USING(id)
        LEFT JOIN totals t ON t.period_id=stardrop_settings.id LEFT JOIN unsettled u ON u.period_id=stardrop_settings.id ORDER BY id DESC`)
	if err != nil {
		return err
	}
	defer func() { _ = rows.Close() }()
	for rows.Next() {
		var p Period
		fields := append(p.fields(), &p.Issued, &p.Opened, &p.Paid, &p.Reserved, &p.SupplyMismatch, &p.Pending, &p.FirstPending)
		if err = rows.Scan(fields...); err != nil {
			return err
		}
		if selected == p.PeriodID || (selected == 0 && len(r.Periods) == 0) {
			r.Issued, r.Reserved = p.Issued, p.Reserved
		}
		if selected == 0 || selected == p.PeriodID {
			r.SupplyMismatch = r.SupplyMismatch || p.SupplyMismatch
		}
		r.Periods = append(r.Periods, p)
	}
	return rows.Err()
}
