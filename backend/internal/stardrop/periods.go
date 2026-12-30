package stardrop

import (
	"context"
	"database/sql"
	"errors"
	"strings"
	"time"
	"unicode/utf8"
)

// PeriodID and Version together identify an editable revision. A new period
// starts at version 1, so a stale form must compare both fields.
type Rules struct {
	PeriodID     int64      `json:"period_id"`
	Name         string     `json:"name"`
	Started      *time.Time `json:"started_at,omitempty"`
	Paused       *time.Time `json:"paused_at,omitempty"`
	Ended        *time.Time `json:"ended_at,omitempty"`
	Inherit      bool       `json:"inherit"`
	Version      int64      `json:"version"`
	Enabled      bool       `json:"enabled"`
	CodesEnabled bool       `json:"codes_enabled"`
	AdminEnabled bool       `json:"admin_enabled"`
	Threshold    int        `json:"threshold_cents"`
	Min          int        `json:"min_cents"`
	Max          int        `json:"max_cents"`
	UserLimit    int        `json:"user_limit"`
	TotalLimit   int        `json:"total_limit"`
}

const ruleColumns = `id,name,started_at,paused_at,ended_at,progress_from<id,version,enabled,codes_enabled,admin_enabled,threshold_cents,min_cents,max_cents,user_limit,total_limit`

func (r *Rules) fields() []any {
	return []any{&r.PeriodID, &r.Name, &r.Started, &r.Paused, &r.Ended, &r.Inherit, &r.Version, &r.Enabled, &r.CodesEnabled, &r.AdminEnabled, &r.Threshold, &r.Min, &r.Max, &r.UserLimit, &r.TotalLimit}
}

func readRules(row *sql.Row) (Rules, error) {
	var r Rules
	err := row.Scan(r.fields()...)
	if errors.Is(err, sql.ErrNoRows) {
		return Rules{}, ErrConflict
	}
	return r, err
}

func (s Store) Settings(ctx context.Context) (Rules, error) {
	return readRules(s.DB.QueryRowContext(ctx, `SELECT `+ruleColumns+` FROM stardrop_settings ORDER BY id DESC LIMIT 1`))
}

func validPeriodName(name string) bool {
	return utf8.ValidString(name) && utf8.RuneCountInString(name) <= 40 && !strings.ContainsAny(name, "\x00\r\n")
}

func (s Store) Save(ctx context.Context, r Rules) (Rules, error) {
	r.Name = strings.TrimSpace(r.Name)
	if r.PeriodID < 1 || !validPeriodName(r.Name) || r.Version < 1 ||
		r.Threshold < 1 || r.Threshold > 1_000_000_000 || r.Min < 1 || r.Max < r.Min || r.Max > 1_000_000 ||
		r.UserLimit < 1 || r.UserLimit > 100 || r.TotalLimit < 1 || r.TotalLimit > 1_000_000 ||
		(r.Enabled && !r.CodesEnabled && !r.AdminEnabled) {
		return Rules{}, ErrInvalid
	}
	return readRules(s.DB.QueryRowContext(ctx, `UPDATE stardrop_settings SET version=version+1,
        started_at=CASE WHEN $1 THEN COALESCE(started_at,clock_timestamp()) ELSE started_at END,
        paused_at=CASE WHEN $1 THEN NULL WHEN enabled THEN clock_timestamp() ELSE paused_at END,
        enabled=$1,codes_enabled=$2,admin_enabled=$3,threshold_cents=$4,min_cents=$5,max_cents=$6,user_limit=$7,total_limit=$8,name=$9
        WHERE id=$10 AND version=$11 AND ended_at IS NULL RETURNING `+ruleColumns,
		r.Enabled, r.CodesEnabled, r.AdminEnabled, r.Threshold, r.Min, r.Max, r.UserLimit, r.TotalLimit, r.Name, r.PeriodID, r.Version))
}

// Capture holds a share lock on this row through the original credit commit.
// Closing waits for all prior receipts, but never blocks opening an old box.
func (s Store) End(ctx context.Context, id, version int64) (Rules, error) {
	if id < 1 || version < 1 {
		return Rules{}, ErrInvalid
	}
	return readRules(s.DB.QueryRowContext(ctx, `UPDATE stardrop_settings SET enabled=false,ended_at=clock_timestamp(),version=version+1
        WHERE id=$1 AND version=$2 AND started_at IS NOT NULL AND ended_at IS NULL RETURNING `+ruleColumns, id, version))
}

// Create only the immediate successor, always as an inactive draft. Wait for
// pending receipts before fixing the inheritance boundary. The primary key
// and single-current index reject double submissions even across instances.
func (s Store) Next(ctx context.Context, id, version int64, name string, inherit bool) (Rules, error) {
	name = strings.TrimSpace(name)
	if id < 1 || version < 1 || !validPeriodName(name) {
		return Rules{}, ErrInvalid
	}
	return readRules(s.DB.QueryRowContext(ctx, `WITH draft AS (
        INSERT INTO stardrop_settings(id,name,progress_from,codes_enabled,admin_enabled,threshold_cents,min_cents,max_cents,user_limit,total_limit)
        SELECT id+1,$3,CASE WHEN $4 THEN progress_from ELSE id+1 END,codes_enabled,admin_enabled,threshold_cents,min_cents,max_cents,user_limit,total_limit
        FROM stardrop_settings WHERE id=$1 AND version=$2 AND ended_at IS NOT NULL
        AND NOT EXISTS(SELECT 1 FROM stardrop_events WHERE processed_at IS NULL)
        ON CONFLICT DO NOTHING RETURNING *
    ), stock AS (INSERT INTO stardrop_supply(id) SELECT id FROM draft RETURNING id)
    SELECT `+ruleColumns+` FROM draft JOIN stock USING(id)`, id, version, name, inherit))
}
