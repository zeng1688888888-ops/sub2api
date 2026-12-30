package stardrop

import (
	"database/sql"
	"encoding/json"
	"fmt"
	"os"
	"strconv"
	"sync"
	"testing"
	"time"

	"entgo.io/ent/dialect"
	entsql "entgo.io/ent/dialect/sql"
	dbent "github.com/Wei-Shaw/sub2api/ent"
	"github.com/Wei-Shaw/sub2api/internal/checkin"
	"github.com/shopspring/decimal"
	"github.com/stretchr/testify/require"
)

func TestAdvance(t *testing.T) {
	for _, tc := range []struct {
		prior, amount                           string
		first, threshold, available, want, step int
		left                                    string
	}{
		{"0", "9.99999999", 1000, 1000, 10, 0, 1000, "9.99999999"},
		{"9.99999999", "0.00000001", 1000, 1000, 10, 1, 1000, "0"},
		{"6", "3", 1000, 500, 10, 0, 1000, "9"},
		{"6", "15", 1000, 500, 10, 3, 500, "1"},
		{"0", "999999999999.99", 1, 1, 10, 10, 1, "0"},
		{"2", "4", 1000, 1000, 0, 0, 1000, "0"},
	} {
		p := advance(decimal.RequireFromString(tc.prior), decimal.RequireFromString(tc.amount), tc.first, tc.threshold, tc.available)
		require.Equal(t, tc.want, p.issued)
		require.Equal(t, tc.left, p.remainder.String())
		require.Equal(t, tc.step, p.step)
	}
}

// Opt in only on a disposable local Postgres with a dedicated empty database.
// No application DSN, env files or existing data are used.
func testDB(t *testing.T, upgrade bool) *sql.DB {
	port, err := strconv.Atoi(os.Getenv("STARDROP_TEST_PORT"))
	if err != nil {
		t.Skip("set STARDROP_TEST_PORT for a disposable local PostgreSQL")
	}
	dsn := fmt.Sprintf("host=127.0.0.1 port=%d user=postgres dbname=stardrop_test sslmode=disable", port)
	if upgrade {
		dsn += " search_path=period_upgrade"
	}
	db, err := sql.Open("postgres", dsn)
	require.NoError(t, err)
	t.Cleanup(func() { _ = db.Close() })
	ctx := t.Context()
	exec := func(q string, args ...any) { _, err := db.ExecContext(ctx, q, args...); require.NoError(t, err) }
	if upgrade {
		exec("CREATE SCHEMA period_upgrade")
	}
	exec(`CREATE TABLE users(id bigint primary key,email text,username text,role text DEFAULT 'user',balance numeric(20,8) DEFAULT 0,total_recharged numeric DEFAULT 0,status text DEFAULT 'active',created_at timestamptz NOT NULL DEFAULT now(),updated_at timestamptz,deleted_at timestamptz);
 INSERT INTO users(id,email) SELECT n, 'test'||n||'@example.invalid' FROM generate_series(1,12) n;
 CREATE TABLE qq_club_members(user_id bigint,checked_on date,streak int,qq_id text);
 CREATE TABLE redeem_codes(id bigint primary key,type text,status text DEFAULT 'unused',value numeric(20,8),used_by bigint,used_at timestamptz);`)
	return db
}

func testCredit(t *testing.T, db *sql.DB) func(int64, int64, string, string) error {
	ctx := t.Context()
	ent := dbent.NewClient(dbent.Driver(entsql.OpenDB(dialect.Postgres, db)))
	return func(id, uid int64, source, amount string) error {
		tx, e := ent.Tx(ctx)
		if e != nil {
			return e
		}
		defer func() { _ = tx.Rollback() }()
		client := tx.Client()
		// Some fixtures create codes before the campaign starts.
		if _, e = client.ExecContext(ctx, `INSERT INTO redeem_codes(id,type,value) VALUES($1,$2,$3) ON CONFLICT(id) DO NOTHING`, id, source, amount); e != nil {
			return e
		}
		result, e := client.ExecContext(ctx, `UPDATE redeem_codes SET status='used',used_by=$1,used_at=now() WHERE id=$2 AND status='unused' AND type=$3 AND value=$4`, uid, id, source, amount)
		if e != nil {
			return e
		}
		if n, err := result.RowsAffected(); err != nil || n != 1 {
			return fmt.Errorf("expected one unused code: %d, %v", n, err)
		}
		if _, e = client.ExecContext(ctx, `UPDATE users SET balance=balance+$1 WHERE id=$2`, amount, uid); e != nil {
			return e
		}
		if e = Capture(ctx, client, uid, id, source); e != nil {
			return e
		}
		if e = Capture(ctx, client, uid, id, source); e != nil {
			return e
		}
		return tx.Commit()
	}
}

func TestPromotionPostgres(t *testing.T) {
	db := testDB(t, false)
	ctx := t.Context()
	s := Store{DB: db}
	exec := func(q string, args ...any) { _, err := db.ExecContext(ctx, q, args...); require.NoError(t, err) }
	for _, name := range []string{"256_daily_checkin", "257_daily_checkin_min_recharge", "259_checkin_receipts", "260_stardrop", "261_stardrop_periods"} {
		m, e := os.ReadFile("../../migrations/" + name + ".sql")
		require.NoError(t, e)
		exec(string(m))
		exec(string(m))
	}
	r, err := s.Settings(ctx)
	require.NoError(t, err)
	require.False(t, r.Enabled)
	// Both admin tabs must load before the first activity, even with users.created_at in the join.
	for _, kind := range []string{"boxes", "checkin"} {
		report, err := s.Report(ctx, Filter{Kind: kind, Page: 1}, time.Now())
		require.NoError(t, err, kind)
		require.Zero(t, report.Total, kind)
		require.Empty(t, report.Rows, kind)
	}
	save := func() { r, err = s.Save(ctx, r); require.NoError(t, err) }
	bad := r
	bad.Max = bad.Min - 1
	_, err = s.Save(ctx, bad)
	require.ErrorIs(t, err, ErrInvalid)
	credit := testCredit(t, db)
	wallet := func() Wallet { w, e := s.Wallet(ctx, 1); require.NoError(t, e); return w }
	// All three were created while disabled. Codes 1 and 2 have no legacy
	// enrollment; the historical flag on code 4 must not override a closed source.
	exec(`INSERT INTO redeem_codes(id,type,value) VALUES(1,'balance',40),(2,'balance',6),(4,'balance',100);
	      INSERT INTO stardrop_codes(code_id) VALUES(4)`)
	require.NoError(t, credit(1, 1, "balance", "40"))
	require.Empty(t, wallet().Boxes)
	r.Enabled = true
	r.Min = 25
	r.Max = 25
	save()
	require.NoError(t, credit(2, 1, "balance", "6"))
	require.Equal(t, "6", wallet().Progress.String())
	require.Empty(t, wallet().Boxes)
	r.Enabled = false
	save()
	require.NoError(t, credit(3, 1, "admin_balance", "100"))
	r.Enabled = true
	r.CodesEnabled = false
	r.Threshold = 500
	save()
	require.NoError(t, credit(4, 1, "balance", "100"))
	require.Equal(t, "6", wallet().Progress.String())
	require.Equal(t, 1000, wallet().Threshold)
	require.NoError(t, credit(5, 1, "admin_balance", "15"))
	w := wallet()
	require.Len(t, w.Boxes, 3)
	require.Equal(t, "1", w.Progress.String())
	require.Equal(t, 500, w.Threshold)
	raw, _ := json.Marshal(w)
	require.NotContains(t, string(raw), `"cents"`)
	require.NotContains(t, string(raw), "min_cents")
	r.Enabled = false
	r.Min = 5
	r.Max = 7
	save()
	id := w.Boxes[0].ID
	_, err = s.Open(ctx, 2, []int64{id})
	require.ErrorIs(t, err, ErrConflict)
	var wg sync.WaitGroup
	outcomes := make(chan error, 10)
	for range 10 {
		wg.Go(func() { _, e := s.Open(ctx, 1, []int64{id}); outcomes <- e })
	}
	wg.Wait()
	close(outcomes)
	success := 0
	for e := range outcomes {
		if e == nil {
			success++
		} else {
			require.ErrorIs(t, e, ErrConflict)
		}
	}
	require.Equal(t, 1, success)
	a, err := s.Open(ctx, 1, []int64{w.Boxes[1].ID, w.Boxes[2].ID})
	require.NoError(t, err)
	require.Equal(t, Award{2, 50}, a)
	var balance string
	var recharge int
	require.NoError(t, db.QueryRow(`SELECT balance::text,total_recharged FROM users WHERE id=1`).Scan(&balance, &recharge))
	require.Equal(t, "261.75000000", balance)
	require.Zero(t, recharge)
	now := time.Now()
	filter := Filter{Kind: "boxes", Page: 1, User: "test1@"}
	rep, err := s.Report(ctx, filter, now)
	require.NoError(t, err)
	require.Equal(t, 4, rep.Total)
	require.Zero(t, rep.Issues)
	require.EqualValues(t, 75, rep.Cents)
	r.Enabled = true
	r.CodesEnabled = true
	r.TotalLimit = 4
	save()
	ch := make(chan error, 10)
	for i := int64(2); i <= 11; i++ {
		wg.Go(func() { ch <- credit(100+i, i, "balance", "12") })
	}
	wg.Wait()
	close(ch)
	for e := range ch {
		require.NoError(t, e)
	}
	rep, err = s.Report(ctx, Filter{Kind: "boxes", Page: 1}, now)
	require.NoError(t, err)
	require.Equal(t, 4, rep.Issued)
	require.Zero(t, rep.Issues)
	require.False(t, rep.SupplyMismatch)
	// Source toggles are enforced by the server, not by the admin form.
	stale := r
	r.TotalLimit = 20
	r.CodesEnabled = false
	save()
	_, err = s.Save(ctx, stale)
	require.ErrorIs(t, err, ErrConflict)
	require.NoError(t, credit(200, 12, "balance", "25"))
	r.AdminEnabled = false
	r.CodesEnabled = true
	save()
	require.NoError(t, credit(201, 12, "admin_balance", "50"))
	var excluded int
	require.NoError(t, db.QueryRow(`SELECT count(*) FROM stardrop_events WHERE code_id IN (1,3,4,200,201)`).Scan(&excluded))
	require.Zero(t, excluded, "disabled sources must not accrue or leave pending receipts")
	w, err = s.Wallet(ctx, 12)
	require.NoError(t, err)
	require.Empty(t, w.Boxes)
	require.True(t, w.Progress.IsZero())
	// A retained qualification can be settled even after a pause; settings
	// changed later must not be substituted for its original thresholds.
	exec(`INSERT INTO redeem_codes(id,type,value,status,used_by,used_at) VALUES(202,'balance',10,'used',12,now())`)
	exec(`INSERT INTO stardrop_events(period_id,code_id,user_id,source,amount,version,threshold_cents,min_cents,max_cents,user_limit,total_limit)
      SELECT id,202,12,'balance',10,version,threshold_cents,min_cents,max_cents,user_limit,total_limit FROM stardrop_settings`)
	r.Enabled = false
	r.Threshold = 2000
	r.Min = 400
	r.Max = 800
	save()
	pending, err := s.Report(ctx, Filter{Kind: "boxes", Page: 1, User: "12", Issues: true, State: "pending"}, now)
	require.NoError(t, err)
	require.Len(t, pending.Rows, 1)
	event := pending.Rows[0].EventID
	require.NoError(t, s.Retry(ctx, event))
	require.ErrorIs(t, s.Retry(ctx, event), ErrConflict)
	w, err = s.Wallet(ctx, 12)
	require.NoError(t, err)
	require.Len(t, w.Boxes, 2)
	a, err = s.Open(ctx, 12, []int64{w.Boxes[0].ID, w.Boxes[1].ID})
	require.NoError(t, err)
	require.GreaterOrEqual(t, a.Cents, 10)
	require.LessOrEqual(t, a.Cents, 14)
	_, err = s.Report(ctx, Filter{Kind: "boxes", Page: 1, Start: "2025-01-01", End: "2025-02-01"}, now)
	require.ErrorIs(t, err, ErrInvalid)
	// Controlled reconciliation fixtures, not connected to any live service.
	exec(`UPDATE stardrop_credits SET cents=51 WHERE box_id=$1`, id)
	rep, err = s.Report(ctx, Filter{Kind: "boxes", Page: 1, Issues: true, ID: id}, now)
	require.NoError(t, err)
	require.Equal(t, 1, rep.Total)
	require.Equal(t, "range", rep.Rows[0].Issue)
	exec(`UPDATE daily_checkin_settings SET enabled=true,min_cents=3,max_cents=3`)
	c := checkin.Store{DB: db}
	_, _, err = c.Claim(ctx, 1, "", now)
	require.NoError(t, err)
	exec(`UPDATE daily_checkin_settings SET min_cents=1,max_cents=1`)
	filter = Filter{Kind: "checkin", Page: 1, User: "#1"}
	rep, err = s.Report(ctx, filter, now)
	require.NoError(t, err)
	require.Equal(t, 1, rep.Total)
	require.Zero(t, rep.Issues)
	require.Empty(t, rep.SpendMismatch)
	exec(`UPDATE daily_checkin_spend SET cents=4`)
	exec(`UPDATE daily_checkin_receipts SET credited_cents=2`)
	rep, err = s.Report(ctx, filter, now)
	require.NoError(t, err)
	require.Equal(t, 1, rep.Issues)
	require.Len(t, rep.SpendMismatch, 1)
}

// A separate schema simulates an upgrade from 260 with outstanding liabilities.
func TestPeriodsPostgres(t *testing.T) {
	db := testDB(t, true)
	ctx := t.Context()
	s := Store{DB: db}
	exec := func(q string) { _, err := db.ExecContext(ctx, q); require.NoError(t, err) }
	migrate := func(file string) {
		b, err := os.ReadFile("../../migrations/" + file + ".sql")
		require.NoError(t, err)
		exec(string(b))
	}
	migrate("260_stardrop")
	exec(`UPDATE stardrop_settings SET enabled=true, user_limit=2,total_limit=3,min_cents=25,max_cents=25;
    INSERT INTO redeem_codes(id,type,value,used_by,status,used_at) VALUES(10,'balance',16,1,'used',now()),(11,'balance',13,2,'used',now());
    INSERT INTO stardrop_events(code_id,user_id,source,amount,version,threshold_cents,min_cents,max_cents,user_limit,total_limit)
    SELECT id,used_by,type,value,1,1000,25,25,2,3 FROM redeem_codes ORDER BY id;
    UPDATE stardrop_events SET prior=0,first_step_cents=1000,remainder=6,next_step_cents=1000,available=2,issued=1,processed_at=now() WHERE id=1;
    INSERT INTO stardrop_boxes(event_id,user_id,ordinal) VALUES(1,1,1);
    UPDATE stardrop_supply SET issued=1;`)
	migrate("261_stardrop_periods")
	migrate("261_stardrop_periods")
	wallet := func(uid int64) Wallet { w, err := s.Wallet(ctx, uid); require.NoError(t, err); return w }
	report := func(period int64) Report {
		r, err := s.Report(ctx, Filter{Kind: "boxes", PeriodID: period, Page: 1}, time.Now())
		require.NoError(t, err)
		return r
	}
	credit := testCredit(t, db)
	r, err := s.Settings(ctx)
	require.NoError(t, err)
	require.EqualValues(t, 1, r.PeriodID)
	require.NotNil(t, r.Started)
	require.True(t, r.Enabled)
	require.Equal(t, "6", wallet(1).Progress.String())
	require.Len(t, wallet(1).Boxes, 1)
	save := func() { r, err = s.Save(ctx, r); require.NoError(t, err) }
	end := func() {
		r, err = s.End(ctx, r.PeriodID, r.Version)
		require.NoError(t, err)
		require.NotNil(t, r.Ended)
		require.False(t, r.Enabled)
	}
	next := func(inherit bool) {
		r, err = s.Next(ctx, r.PeriodID, r.Version, "", inherit)
		require.NoError(t, err)
		require.False(t, r.Enabled)
		require.Nil(t, r.Started)
		require.Equal(t, inherit, r.Inherit)
	}
	_, err = s.Next(ctx, 1, r.Version, "early", true)
	require.ErrorIs(t, err, ErrConflict)
	originalStart := r.Started
	r.Enabled = false
	save()
	require.NotNil(t, r.Paused)
	r.Enabled = true
	save()
	require.Nil(t, r.Paused)
	require.Equal(t, originalStart, r.Started)
	end()
	require.True(t, wallet(1).Ended)
	require.NoError(t, credit(12, 1, "balance", "100"))
	require.Equal(t, "6", wallet(1).Progress.String())
	_, err = s.Save(ctx, r)
	require.ErrorIs(t, err, ErrConflict)
	_, err = s.End(ctx, 1, r.Version)
	require.ErrorIs(t, err, ErrConflict)
	// Ended receipts remain settleable, but the boundary cannot move until
	// no more changes to the previous period's progress are possible.
	_, err = s.Next(ctx, 1, r.Version, "early", true)
	require.ErrorIs(t, err, ErrConflict)
	summary := report(1)
	require.Equal(t, 1, summary.Periods[0].Pending)
	require.Equal(t, summary.Today, summary.Periods[0].FirstPending)
	require.NoError(t, s.Retry(ctx, 2))
	require.False(t, wallet(2).Full)
	require.Equal(t, "3", wallet(2).Progress.String())

	var wg sync.WaitGroup
	results := make(chan error, 8)
	for range 8 {
		wg.Go(func() { _, e := s.Next(ctx, 1, r.Version, "  第二轮  ", true); results <- e })
	}
	wg.Wait()
	close(results)
	successes := 0
	for e := range results {
		if e == nil {
			successes++
		} else {
			require.ErrorIs(t, e, ErrConflict)
		}
	}
	require.Equal(t, 1, successes)
	r, err = s.Settings(ctx)
	require.NoError(t, err)
	require.EqualValues(t, 2, r.PeriodID)
	require.True(t, r.Inherit)
	require.Equal(t, "第二轮", r.Name)
	require.False(t, r.Enabled)
	require.Nil(t, r.Started)
	require.False(t, wallet(1).Full)
	require.NoError(t, credit(13, 1, "balance", "100"))
	require.Equal(t, "6", wallet(1).Progress.String())
	_, err = s.End(ctx, 2, r.Version)
	require.ErrorIs(t, err, ErrConflict)
	r.Threshold = 500
	r.TotalLimit = 2
	r.Min = 40
	r.Max = 40
	r.Enabled = true
	save()
	require.Equal(t, 1000, wallet(1).Threshold)
	require.Equal(t, 500, wallet(1).CurrentThreshold)
	require.NoError(t, credit(14, 1, "balance", "3"))
	require.Equal(t, "9", wallet(1).Progress.String())
	require.NoError(t, credit(15, 1, "admin_balance", "6"))
	w := wallet(1)
	require.Len(t, w.Boxes, 3)
	require.True(t, w.Full)
	require.True(t, w.Progress.IsZero())
	require.EqualValues(t, 1, w.Boxes[0].PeriodID)
	require.EqualValues(t, 2, w.Boxes[1].PeriodID)
	award, err := s.Open(ctx, 1, []int64{w.Boxes[0].ID, w.Boxes[1].ID})
	require.NoError(t, err)
	require.Equal(t, 65, award.Cents)
	summary = report(1)
	require.Equal(t, 2, summary.Total)
	require.Zero(t, summary.Issues)
	require.EqualValues(t, 25, summary.Cents)
	require.Len(t, summary.Periods, 2)
	require.EqualValues(t, 40, summary.Periods[0].Reserved)
	require.EqualValues(t, 40, summary.Periods[0].Paid)
	require.EqualValues(t, 25, summary.Periods[1].Reserved)
	require.EqualValues(t, 25, summary.Periods[1].Paid)
	require.Equal(t, 2, summary.Periods[1].Issued)
	require.False(t, summary.SupplyMismatch)
	summary = report(2)
	require.Equal(t, 3, summary.Total)
	require.Zero(t, summary.Issues)
	for _, row := range summary.Rows {
		require.EqualValues(t, 2, row.PeriodID)
	}
	// No activity in period 2 for user 2. A continuous chain may still read
	// period 1, while a later opt-out cuts off *all* earlier periods.
	end()
	next(true)
	require.Equal(t, "3", wallet(2).Progress.String())
	require.Equal(t, 1000, wallet(2).Threshold)
	r.Enabled = true
	save()
	require.NoError(t, credit(16, 2, "balance", "1"))
	require.Equal(t, "4", wallet(2).Progress.String())
	r.Enabled = false
	save()
	end()
	next(false)
	require.True(t, wallet(2).Progress.IsZero())
	require.Equal(t, 500, wallet(2).Threshold)
	r.Enabled = true
	save()
	end()
	next(true)
	require.True(t, wallet(2).Progress.IsZero())
	r.Enabled = true
	save()
	require.NoError(t, credit(17, 2, "balance", "1"))
	require.Equal(t, "1", wallet(2).Progress.String())
	require.Zero(t, report(0).Issues)
	require.Len(t, report(0).Periods, 5)
	require.ErrorIs(t, s.Retry(ctx, 2), ErrConflict)
	// Simultaneous closes and deposits must either commit against this
	// period, or not qualify at all. No double counting in the next one.
	gate := make(chan struct{})
	done := make(chan error, 10)
	for i := int64(3); i <= 12; i++ {
		wg.Go(func() { <-gate; done <- credit(100+i, i, "balance", "5") })
	}
	close(gate)
	end()
	wg.Wait()
	close(done)
	for e := range done {
		require.NoError(t, e)
	}
	require.False(t, report(5).SupplyMismatch)
	require.LessOrEqual(t, report(5).Issued, 2)
	next(true)
	require.Zero(t, report(6).Total)
	require.Zero(t, report(6).Issued)
}
