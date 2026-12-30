package checkin

import (
	"context"
	"crypto/rand"
	"database/sql"
	"errors"
	"math/big"
	"time"

	"github.com/shopspring/decimal"
)

type Entry struct {
	Date    string `json:"date"`
	Source  string `json:"source"`
	Streak  int    `json:"streak"`
	Base    int    `json:"base_cents"`
	Bonus   int    `json:"bonus_cents"`
	Limited bool   `json:"limited"`
	// Only populated by the admin ledger, never by a claim or calendar.
	UserID   int64  `json:"user_id,omitempty"`
	Username string `json:"username,omitempty"`
	Email    string `json:"email,omitempty"`
}

type Result struct {
	Entry
	Already bool `json:"already_checked_in"`
	Total   int  `json:"total_reward_cents"`
}

// Use the same positive balance credits as User Management's total recharge.
// users.total_recharged also grows on promo and affiliate transfers, and the
// current balance changes with usage. Neither measures qualifying top-ups.
func rechargeShortfall(ctx context.Context, db interface {
	QueryRowContext(context.Context, string, ...any) *sql.Row
}, uid int64, minCents int) (int, error) {
	if minCents == 0 {
		return 0, nil
	}
	var total decimal.Decimal
	err := db.QueryRowContext(ctx, `SELECT COALESCE(SUM(value),0) FROM redeem_codes
        WHERE used_by=$1 AND status='used' AND type IN ('balance','admin_balance') AND value>0`, uid).Scan(&total)
	if err != nil {
		return 0, err
	}
	// Credits can have sub-cent precision; don't round an insufficient sum up.
	gap := decimal.New(int64(minCents), -2).Sub(total)
	if !gap.IsPositive() {
		return 0, nil
	}
	return int(gap.Shift(2).Ceil().IntPart()), nil
}

// Claim accepts exactly one identity from trusted middleware or the signed bot.
// Clients never supply a date, reward, streak or target account. Lock order:
// rules -> active user (and current QQ link) -> daily spend. Changes to rules
// wait for earlier claims to finish and take effect immediately after commit.
func (s Store) Claim(ctx context.Context, uid int64, qq string, now time.Time) (Result, int64, error) {
	if uid < 0 || (uid == 0 && qq == "") || (uid > 0 && qq != "") {
		return Result{}, 0, ErrIneligible
	}
	tx, err := s.DB.BeginTx(ctx, nil)
	if err != nil {
		return Result{}, 0, err
	}
	defer func() { _ = tx.Rollback() }()
	rules, err := settings(tx.QueryRowContext(ctx, readSettings+s.lock(" FOR SHARE")))
	if err != nil {
		return Result{}, 0, err
	}
	if !rules.Enabled {
		return Result{}, 0, ErrDisabled
	}

	day := now.In(Beijing)
	result := Result{Entry: Entry{Date: day.Format(time.DateOnly), Source: "web", Streak: 1}}
	const eligible = ` AND u.deleted_at IS NULL AND u.status='active' AND u.role='user'`
	var before decimal.Decimal
	if qq != "" {
		result.Source = "qq"
		err = tx.QueryRowContext(ctx, `SELECT u.id,u.balance FROM users u JOIN qq_club_members m ON m.user_id=u.id
            WHERE m.qq_id=$1`+eligible+s.lock(" FOR UPDATE OF u,m"), qq).Scan(&uid, &before)
	} else {
		err = tx.QueryRowContext(ctx, `SELECT u.id,u.balance FROM users u WHERE u.id=$1`+eligible+s.lock(" FOR UPDATE"), uid).Scan(&uid, &before)
	}
	if errors.Is(err, sql.ErrNoRows) {
		return Result{}, 0, ErrIneligible
	}
	if err != nil {
		return Result{}, 0, err
	}

	// Same user lock serializes both entry points. A retry returns zero new
	// credit, not another draw. The primary key is a second line of defense.
	var previous string
	var streak int
	err = tx.QueryRowContext(ctx, `SELECT CAST(checked_on AS TEXT),streak FROM daily_checkins
        WHERE user_id=$1 AND checked_on >= $2 ORDER BY checked_on DESC LIMIT 1`,
		uid, day.AddDate(0, 0, -1).Format(time.DateOnly)).Scan(&previous, &streak)
	if err == nil {
		if previous >= result.Date {
			result.Streak, result.Already = streak, true
			return result, uid, nil
		}
		result.Streak = streak + 1
	} else if !errors.Is(err, sql.ErrNoRows) {
		return Result{}, 0, err
	}

	// Recheck inside the transaction for both web and QQ. A refusal must not
	// consume today's attempt, change the streak, or reserve any budget.
	shortfall, err := rechargeShortfall(ctx, tx, uid, rules.MinRechargeCents)
	if err != nil {
		return Result{}, 0, err
	}
	if shortfall > 0 {
		return Result{}, 0, ErrRechargeRequired
	}

	draw, err := rand.Int(rand.Reader, big.NewInt(int64(rules.MaxCents-rules.MinCents+1)))
	if err != nil {
		return Result{}, 0, err
	}
	result.Base = rules.MinCents + int(draw.Int64())
	for _, m := range rules.Milestones {
		if m.Days == result.Streak {
			result.Bonus = m.Cents
			break
		}
	}
	expectedBonus := result.Bonus
	amount := result.Base + result.Bonus
	if rules.MonthlyCapCents > 0 {
		var used int
		err = tx.QueryRowContext(ctx, `SELECT COALESCE(SUM(base_cents+bonus_cents),0) FROM daily_checkins
            WHERE user_id=$1 AND checked_on >= $2 AND checked_on <= $3`, uid, day.Format("2006-01")+"-01", result.Date).Scan(&used)
		if err != nil {
			return Result{}, 0, err
		}
		amount = min(amount, max(0, rules.MonthlyCapCents-used))
	}
	if rules.DailyBudgetCents > 0 && amount > 0 {
		// Acquire the day lock even when the first two claims arrive together.
		var used int64
		err = tx.QueryRowContext(ctx, `INSERT INTO daily_checkin_spend(checked_on,cents) VALUES ($1,0)
            ON CONFLICT(checked_on) DO UPDATE SET cents=daily_checkin_spend.cents RETURNING cents`, result.Date).Scan(&used)
		if err != nil {
			return Result{}, 0, err
		}
		amount = min(amount, int(max(0, int64(rules.DailyBudgetCents)-used)))
	}
	// Exhausted budgets still preserve attendance. Count only actual credits.
	result.Limited = amount < result.Base+result.Bonus
	result.Base = min(result.Base, amount)
	result.Bonus = amount - result.Base
	result.Total = amount
	_, err = tx.ExecContext(ctx, `INSERT INTO daily_checkins(user_id,checked_on,source,streak,base_cents,bonus_cents,limited)
        VALUES ($1,$2,$3,$4,$5,$6,$7)`, uid, result.Date, result.Source, result.Streak, result.Base, result.Bonus, result.Limited)
	if err != nil {
		return Result{}, 0, err
	}
	after := before
	if amount > 0 {
		// Promotional credit only: do not count as a recharge, issue a redeem
		// code or trigger another user's affiliate rebate.
		err = tx.QueryRowContext(ctx, `UPDATE users SET balance=balance+CAST($1 AS NUMERIC)/100.0,
            updated_at=CURRENT_TIMESTAMP WHERE id=$2 RETURNING balance`, amount, uid).Scan(&after)
		if err != nil {
			return Result{}, 0, err
		}
		_, err = tx.ExecContext(ctx, `INSERT INTO daily_checkin_spend(checked_on,cents) VALUES ($1,$2)
            ON CONFLICT(checked_on) DO UPDATE SET cents=daily_checkin_spend.cents+excluded.cents`, result.Date, amount)
		if err != nil {
			return Result{}, 0, err
		}
	}
	// Store the actual balance movement with the contemporaneous rule, even
	// for zero-credit attendance. A later settings change cannot change it.
	credited := after.Sub(before).Shift(2).Round(0).IntPart()
	if credited != int64(amount) {
		return Result{}, 0, errors.New("check-in credit mismatch")
	}
	if _, err = tx.ExecContext(ctx, `INSERT INTO daily_checkin_receipts
        (user_id,checked_on,min_cents,max_cents,expected_bonus_cents,credited_cents)
        VALUES($1,$2,$3,$4,$5,$6)`, uid, result.Date, rules.MinCents, rules.MaxCents, expectedBonus, credited); err != nil {
		return Result{}, 0, err
	}
	if err = tx.Commit(); err != nil {
		return Result{}, 0, err
	}
	return result, uid, nil
}
