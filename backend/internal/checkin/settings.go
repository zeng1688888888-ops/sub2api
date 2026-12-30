// Package checkin maintains a single Beijing-day reward ledger for the website and QQ.
package checkin

import (
	"context"
	"database/sql"
	"encoding/json"
	"errors"
	"sort"
	"time"

	"entgo.io/ent/dialect"
)

var (
	ErrDisabled         = errors.New("check-in disabled")
	ErrIneligible       = errors.New("no eligible check-in account")
	ErrRechargeRequired = errors.New("minimum cumulative recharge not met")
	ErrInvalid          = errors.New("invalid check-in settings")
	Beijing             = time.FixedZone("UTC+8", 8*60*60)
)

type Store struct {
	DB      *sql.DB
	Dialect string
}

type Milestone struct {
	Days  int `json:"days"`
	Cents int `json:"cents"`
}

type RewardRules struct {
	Enabled          bool        `json:"enabled"`
	MinCents         int         `json:"min_cents"`
	MaxCents         int         `json:"max_cents"`
	Milestones       []Milestone `json:"milestones"`
	MonthlyCapCents  int         `json:"monthly_cap_cents"`
	MinRechargeCents int         `json:"min_recharge_cents"`
}

// The site-wide budget is private to administrators.
type Settings struct {
	RewardRules
	DailyBudgetCents int `json:"daily_budget_cents"`
}

func (r Settings) validate() error {
	if r.MinCents < 1 || r.MaxCents < r.MinCents || r.MaxCents > 1_000_000 ||
		r.MinRechargeCents < 0 || r.MinRechargeCents > 1_000_000_000 ||
		r.MonthlyCapCents < 0 || r.MonthlyCapCents > 1_000_000_000 ||
		r.DailyBudgetCents < 0 || r.DailyBudgetCents > 1_000_000_000 ||
		r.Milestones == nil || len(r.Milestones) > 30 {
		return ErrInvalid
	}
	sort.Slice(r.Milestones, func(i, j int) bool { return r.Milestones[i].Days < r.Milestones[j].Days })
	for i, m := range r.Milestones {
		if m.Days < 2 || m.Days > 3650 || m.Cents < 1 || m.Cents > 1_000_000 ||
			(i > 0 && m.Days == r.Milestones[i-1].Days) {
			return ErrInvalid
		}
	}
	return nil
}

const readSettings = `SELECT enabled,min_cents,max_cents,milestones,monthly_cap_cents,daily_budget_cents,min_recharge_cents
    FROM daily_checkin_settings WHERE id=1`

func settings(row *sql.Row) (Settings, error) {
	var r Settings
	var raw string
	if err := row.Scan(&r.Enabled, &r.MinCents, &r.MaxCents, &raw, &r.MonthlyCapCents, &r.DailyBudgetCents, &r.MinRechargeCents); err != nil {
		return Settings{}, err
	}
	if json.Unmarshal([]byte(raw), &r.Milestones) != nil || r.validate() != nil {
		return Settings{}, ErrInvalid
	}
	return r, nil
}

func (s Store) Settings(ctx context.Context) (Settings, error) {
	return settings(s.DB.QueryRowContext(ctx, readSettings))
}

func (s Store) Save(ctx context.Context, r Settings) error {
	if err := r.validate(); err != nil {
		return err
	}
	raw, err := json.Marshal(r.Milestones)
	if err != nil {
		return err
	}
	var id int
	return s.DB.QueryRowContext(ctx, `UPDATE daily_checkin_settings SET enabled=$1,min_cents=$2,max_cents=$3,
		milestones=$4,monthly_cap_cents=$5,daily_budget_cents=$6,min_recharge_cents=$7 WHERE id=1 RETURNING id`,
		r.Enabled, r.MinCents, r.MaxCents, string(raw), r.MonthlyCapCents, r.DailyBudgetCents, r.MinRechargeCents).Scan(&id)
}

// PostgreSQL row locks order rule changes and claims across all server instances.
// The single-connection SQLite fixture serializes transactions itself.
func (s Store) lock(clause string) string {
	if s.Dialect == dialect.SQLite {
		return ""
	}
	return clause
}
