package checkin

import (
	"database/sql"
	"os"
	"strings"
	"sync"
	"testing"
	"time"

	"entgo.io/ent/dialect"
	"github.com/stretchr/testify/require"
	_ "modernc.org/sqlite"
)

func fixture(t *testing.T) Store {
	t.Helper()
	db, err := sql.Open("sqlite", ":memory:")
	require.NoError(t, err)
	db.SetMaxOpenConns(1)
	t.Cleanup(func() { _ = db.Close() })
	_, err = db.Exec(`CREATE TABLE users (id INTEGER PRIMARY KEY,balance NUMERIC,updated_at TIMESTAMP,role TEXT DEFAULT 'user',status TEXT DEFAULT 'active',deleted_at TIMESTAMP,total_recharged NUMERIC DEFAULT 0, username TEXT DEFAULT '',email TEXT DEFAULT '');
        INSERT INTO users(id,balance,username,email) VALUES (1,12.3456,'小明','Alice_1@example.org'),(2,0,'','bob@example.org'),(3,0,'','c@example.org');
        CREATE TABLE redeem_codes(used_by INTEGER,type TEXT,value NUMERIC,status TEXT DEFAULT 'used');
        CREATE TABLE qq_club_members(user_id INTEGER PRIMARY KEY,qq_id TEXT,checked_on DATE,streak INTEGER);
        INSERT INTO qq_club_members VALUES (1,'3200001',NULL,0),(3,NULL,'2026-01-01',2);`)
	require.NoError(t, err)
	migration, err := os.ReadFile("../../migrations/256_daily_checkin.sql")
	require.NoError(t, err)
	for range 2 {
		_, err = db.Exec(string(migration))
		require.NoError(t, err)
	}
	threshold, err := os.ReadFile("../../migrations/257_daily_checkin_min_recharge.sql")
	require.NoError(t, err)
	_, err = db.Exec(strings.ReplaceAll(string(threshold), "ADD COLUMN IF NOT EXISTS", "ADD COLUMN"))
	require.NoError(t, err)
	receipts, err := os.ReadFile("../../migrations/259_checkin_receipts.sql")
	require.NoError(t, err)
	_, err = db.Exec(string(receipts))
	require.NoError(t, err)
	return Store{DB: db, Dialect: dialect.SQLite}
}

var jan1 = time.Date(2026, 1, 1, 15, 59, 0, 0, time.UTC)

func TestCheckinStreakAndRewards(t *testing.T) {
	s, ctx := fixture(t), t.Context()
	rules, err := s.Settings(ctx)
	require.NoError(t, err)
	require.Equal(t, Settings{RewardRules: RewardRules{MinCents: 1, MaxCents: 5, Milestones: []Milestone{{3, 10}, {7, 30}, {15, 50}, {30, 300}}}}, rules)
	for _, qq := range []string{"3200001", "3200002"} {
		_, _, err = s.Claim(ctx, 0, qq, jan1)
		require.ErrorIs(t, err, ErrDisabled)
	}
	_, _, err = s.Claim(ctx, 1, "", jan1)
	require.ErrorIs(t, err, ErrDisabled)
	rules.Enabled = true
	require.NoError(t, s.Save(ctx, rules))
	var total int
	for day := 1; day <= 31; day++ {
		d := jan1.AddDate(0, 0, day-1)
		r, uid, err := s.Claim(ctx, 1, "", d)
		require.NoError(t, err)
		require.EqualValues(t, 1, uid)
		require.Equal(t, day, r.Streak)
		require.False(t, r.Already)
		require.GreaterOrEqual(t, r.Base, 1)
		require.LessOrEqual(t, r.Base, 5)
		require.Equal(t, map[int]int{3: 10, 7: 30, 15: 50, 30: 300}[day], r.Bonus)
		require.Equal(t, r.Base+r.Bonus, r.Total)
		total += r.Total
		again, _, err := s.Claim(ctx, 0, "3200001", d)
		require.NoError(t, err)
		require.True(t, again.Already)
		require.Zero(t, again.Total)
	}
	cal, err := s.Calendar(ctx, 1, "2026-01", jan1.AddDate(0, 0, 31))
	require.NoError(t, err)
	require.EqualValues(t, total, cal.TotalCents)
	require.Len(t, cal.Entries, 31)
	require.Equal(t, 31, cal.Streak)
	require.False(t, cal.CheckedToday)
	require.Equal(t, "2026-02-01", cal.Today)
	require.Equal(t, "2026-01-31", cal.Entries[0].Date)
	require.Zero(t, cal.Entries[0].UserID)
	var balance, recharged float64
	require.NoError(t, s.DB.QueryRow(`SELECT balance,total_recharged FROM users WHERE id=1`).Scan(&balance, &recharged))
	require.InDelta(t, 12.3456+float64(total)/100, balance, 1e-8)
	require.Zero(t, recharged)
	r, _, err := s.Claim(ctx, 1, "", jan1.AddDate(0, 0, 32))
	require.NoError(t, err)
	require.Equal(t, 1, r.Streak)
	// The old last-attendance date cannot be claimed again, even without a link.
	r, _, err = s.Claim(ctx, 3, "", jan1)
	require.NoError(t, err)
	require.True(t, r.Already)
	require.Zero(t, r.Total)
	r, _, err = s.Claim(ctx, 3, "", jan1.Add(time.Minute))
	require.NoError(t, err)
	require.Equal(t, 3, r.Streak)
	require.Equal(t, 10, r.Bonus)
}

func TestCheckinCapsAndConcurrency(t *testing.T) {
	s, ctx := fixture(t), t.Context()
	rules := Settings{RewardRules: RewardRules{Enabled: true, MinCents: 5, MaxCents: 5, Milestones: []Milestone{{2, 10}}, MonthlyCapCents: 13}, DailyBudgetCents: 8}
	require.NoError(t, s.Save(ctx, rules))
	var wg sync.WaitGroup
	receipts := make(chan Result, 16)
	for i := range 16 {
		wg.Go(func() {
			uid, qq := int64(1), ""
			if i%2 == 0 {
				uid, qq = 0, "3200001"
			}
			r, _, err := s.Claim(ctx, uid, qq, jan1)
			if err != nil {
				t.Error(err)
			}
			receipts <- r
		})
	}
	wg.Wait()
	close(receipts)
	var paid, count int
	for r := range receipts {
		paid += r.Total
		if !r.Already {
			count++
		}
	}
	require.Equal(t, 5, paid)
	require.Equal(t, 1, count)
	r, _, err := s.Claim(ctx, 2, "", jan1)
	require.NoError(t, err)
	require.Equal(t, 3, r.Total)
	require.True(t, r.Limited)
	report, err := s.Report(ctx, 1, ReportFilter{}, jan1)
	require.NoError(t, err)
	require.EqualValues(t, 8, report.Spent)
	require.Equal(t, 2, report.Count)
	require.EqualValues(t, 1, report.Entries[0].UserID)
	rules.DailyBudgetCents = 0
	require.NoError(t, s.Save(ctx, rules))
	r, _, err = s.Claim(ctx, 1, "", jan1.Add(time.Minute))
	require.NoError(t, err)
	require.Equal(t, 3, r.Bonus)
	require.True(t, r.Limited)
	r, _, err = s.Claim(ctx, 1, "", jan1.AddDate(0, 0, 2))
	require.NoError(t, err)
	require.Equal(t, 3, r.Streak)
	require.Zero(t, r.Total)
	require.True(t, r.Limited)
	r, _, err = s.Claim(ctx, 1, "", jan1.AddDate(0, 1, 0))
	require.NoError(t, err)
	require.Equal(t, 5, r.Total)
	rules.Enabled = false
	require.NoError(t, s.Save(ctx, rules))
	_, _, err = s.Claim(ctx, 0, "3200001", jan1)
	require.ErrorIs(t, err, ErrDisabled)
}

func TestCheckinRechargeRequirement(t *testing.T) {
	s, ctx := fixture(t), t.Context()
	rules, err := s.Settings(ctx)
	require.NoError(t, err)
	require.Zero(t, rules.MinRechargeCents)
	rules.Enabled = true
	for _, invalid := range []int{-1, 1_000_000_001} {
		rules.MinRechargeCents = invalid
		require.ErrorIs(t, s.Save(ctx, rules), ErrInvalid)
	}
	rules.MinRechargeCents = 500
	require.NoError(t, s.Save(ctx, rules))
	// Current balance, promotional credits, other users and unredeemed codes
	// must not unlock a claim. A fractional cent below the threshold is short.
	_, err = s.DB.Exec(`UPDATE users SET total_recharged=100 WHERE id=1;
        INSERT INTO redeem_codes(used_by,type,value,status) VALUES
        (1,'affiliate_balance',100,'used'),(1,'balance',90,'unused'),(2,'balance',90,'used'),
        (1,'balance',2.5,'used'),(1,'admin_balance',2.49999999,'used');`)
	require.NoError(t, err)
	cal, err := s.Calendar(ctx, 1, "", jan1)
	require.NoError(t, err)
	require.Equal(t, 500, cal.Rules.MinRechargeCents)
	require.Equal(t, 1, cal.RechargeShortfallCents)
	_, _, err = s.Claim(ctx, 1, "", jan1)
	require.ErrorIs(t, err, ErrRechargeRequired)
	_, _, err = s.Claim(ctx, 0, "3200001", jan1)
	require.ErrorIs(t, err, ErrRechargeRequired)
	_, _, err = s.Claim(ctx, 0, "3200999", jan1)
	require.ErrorIs(t, err, ErrIneligible)
	var rows int
	require.NoError(t, s.DB.QueryRow(`SELECT COUNT(*) FROM daily_checkin_spend`).Scan(&rows))
	require.Zero(t, rows)
	// Exactly the threshold, even after the user spends the entire balance.
	_, err = s.DB.Exec(`UPDATE users SET balance=0 WHERE id=1;
        UPDATE redeem_codes SET value=2.5 WHERE type='admin_balance'`)
	require.NoError(t, err)
	cal, err = s.Calendar(ctx, 1, "", jan1)
	require.NoError(t, err)
	require.Zero(t, cal.RechargeShortfallCents)
	require.False(t, cal.CheckedToday)
	require.Empty(t, cal.Entries)
	r, _, err := s.Claim(ctx, 0, "3200001", jan1)
	require.NoError(t, err)
	require.Positive(t, r.Total)
	require.Equal(t, 1, r.Streak)
	rules.MinRechargeCents = 501
	require.NoError(t, s.Save(ctx, rules))
	r, _, err = s.Claim(ctx, 1, "", jan1)
	require.NoError(t, err)
	require.True(t, r.Already)
	_, _, err = s.Claim(ctx, 1, "", jan1.Add(time.Minute))
	require.ErrorIs(t, err, ErrRechargeRequired)
	rules.MinRechargeCents = 0
	require.NoError(t, s.Save(ctx, rules))
	r, _, err = s.Claim(ctx, 1, "", jan1.Add(time.Minute))
	require.NoError(t, err)
	require.Equal(t, 2, r.Streak)
}

func TestCheckinReportFilters(t *testing.T) {
	s, ctx := fixture(t), t.Context()
	_, err := s.DB.Exec(`INSERT INTO daily_checkins(user_id,checked_on,source,streak,base_cents,bonus_cents) VALUES
        (1,'2026-01-01','web',3,3,10),(2,'2026-01-01','qq',1,1,0),(2,'2026-01-02','web',2,5,0)`)
	require.NoError(t, err)
	now := jan1.Add(time.Minute) // Beijing Jan 2 at midnight
	r, err := s.Report(ctx, 1, ReportFilter{}, now)
	require.NoError(t, err)
	require.Equal(t, "2026-01-02", r.Date)
	require.Equal(t, r.Today, r.Date)
	require.Equal(t, 1, r.Count)
	require.EqualValues(t, 5, r.Spent)
	require.Len(t, r.Entries, 1)
	require.Equal(t, "bob@example.org", r.Entries[0].Email)
	for _, tc := range []struct {
		user         string
		count, spent int
	}{{"", 2, 14}, {" 明 ", 1, 13}, {"ALICe", 1, 13}, {"_", 1, 13}, {"%", 0, 0}, {"1", 1, 13}, {"#1", 1, 13}, {"#2", 1, 1}, {"@example", 2, 14}, {"missing", 0, 0}} {
		r, err = s.Report(ctx, 1, ReportFilter{Date: "2026-01-01", User: tc.user}, now)
		require.NoError(t, err)
		require.Equal(t, "2026-01-01", r.Date)
		require.Equal(t, tc.count, r.Count, "search: %q", tc.user)
		require.EqualValues(t, tc.spent, r.Spent, "search: %q", tc.user)
		require.Len(t, r.Entries, tc.count, "search: %q", tc.user)
		if tc.spent == 13 {
			require.Equal(t, "小明", r.Entries[0].Username)
		}
	}
	for _, bad := range []ReportFilter{{Date: "2026-01-03"}, {Date: "2026-02-30"}, {Date: "2026-1-1"}, {User: strings.Repeat("a", 256)}} {
		_, err = s.Report(ctx, 1, bad, now)
		require.ErrorIs(t, err, ErrInvalid)
	}
	for id := 10; id <= 30; id++ {
		_, err = s.DB.Exec(`INSERT INTO users(id,username) VALUES ($1,'Team')`, id)
		require.NoError(t, err)
		_, err = s.DB.Exec(`INSERT INTO daily_checkins(user_id,checked_on,source,streak,base_cents,bonus_cents)
            VALUES ($1,'2026-01-01','web',1,2,0)`, id)
		require.NoError(t, err)
	}
	filter := ReportFilter{Date: "2026-01-01", User: "team"}
	r, err = s.Report(ctx, 1, filter, now)
	require.NoError(t, err)
	require.True(t, r.More)
	require.Len(t, r.Entries, 20)
	r, err = s.Report(ctx, 2, filter, now)
	require.NoError(t, err)
	require.False(t, r.More)
	require.Len(t, r.Entries, 1)
	require.EqualValues(t, 30, r.Entries[0].UserID)
	require.Equal(t, 21, r.Count)
	require.EqualValues(t, 42, r.Spent)
}

func TestCheckinInvalidAndRollback(t *testing.T) {
	s, ctx := fixture(t), t.Context()
	rules, err := s.Settings(ctx)
	require.NoError(t, err)
	rules.Enabled = true
	require.NoError(t, s.Save(ctx, rules))
	rules.Milestones = []Milestone{{3, 5}, {3, 2}}
	require.ErrorIs(t, s.Save(ctx, rules), ErrInvalid)
	rules.Milestones = []Milestone{}
	rules.MaxCents = 0
	require.ErrorIs(t, s.Save(ctx, rules), ErrInvalid)
	_, err = s.Calendar(ctx, 1, "2026-13", jan1)
	require.ErrorIs(t, err, ErrInvalid)
	_, _, err = s.Claim(ctx, 0, "3200002", jan1)
	require.ErrorIs(t, err, ErrIneligible)
	_, _, err = s.Claim(ctx, 1, "3200001", jan1)
	require.ErrorIs(t, err, ErrIneligible)
	_, err = s.DB.Exec(`UPDATE users SET role='admin' WHERE id=2; CREATE TRIGGER fail_credit BEFORE UPDATE ON users BEGIN SELECT RAISE(ABORT,'test'); END;`)
	require.NoError(t, err)
	_, _, err = s.Claim(ctx, 2, "", jan1)
	require.ErrorIs(t, err, ErrIneligible)
	_, _, err = s.Claim(ctx, 1, "", jan1)
	require.Error(t, err)
	cal, err := s.Calendar(ctx, 1, "", jan1)
	require.NoError(t, err)
	require.Empty(t, cal.Entries)
	require.False(t, cal.CheckedToday)
	_, err = s.DB.Exec(`DROP TRIGGER fail_credit`)
	require.NoError(t, err)
	r, _, err := s.Claim(ctx, 1, "", jan1)
	require.NoError(t, err)
	require.False(t, r.Already)
}
