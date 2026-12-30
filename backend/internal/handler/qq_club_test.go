package handler

import (
	"context"
	"crypto/hmac"
	"crypto/rand"
	"crypto/sha256"
	"database/sql"
	"encoding/hex"
	"fmt"
	"net/http"
	"net/http/httptest"
	"net/url"
	"os"
	"os/exec"
	"path/filepath"
	"runtime"
	"strconv"
	"strings"
	"sync"
	"testing"
	"time"

	"entgo.io/ent/dialect"
	"github.com/Wei-Shaw/sub2api/internal/config"
	"github.com/Wei-Shaw/sub2api/internal/qqclub"
	"github.com/Wei-Shaw/sub2api/internal/server/middleware"
	"github.com/Wei-Shaw/sub2api/internal/service"
	"github.com/Wei-Shaw/sub2api/internal/testutil"
	"github.com/alicebob/miniredis/v2"
	"github.com/gin-gonic/gin"
	"github.com/stretchr/testify/require"
	_ "modernc.org/sqlite"
)

type qqTestAffiliate struct{ enabled bool }

func (a qqTestAffiliate) IsEnabled(context.Context) bool { return a.enabled }
func (a qqTestAffiliate) EnsureUserAffiliate(_ context.Context, id int64) (*service.AffiliateSummary, error) {
	if id != 1 {
		return nil, fmt.Errorf("wrong account")
	}
	return &service.AffiliateSummary{AffCode: "VELORA_TEST", AffCount: 8, AffQuota: 3.25, AffHistoryQuota: 5.00}, nil
}

func qqFixture(t *testing.T) (*QQClubHandler, *gin.Engine, *miniredis.Miniredis) {
	t.Helper()
	db, err := sql.Open("sqlite", ":memory:")
	require.NoError(t, err)
	db.SetMaxOpenConns(1)
	t.Cleanup(func() { _ = db.Close() })
	schema, err := os.ReadFile("../../migrations/254_qq_club.sql")
	require.NoError(t, err)
	_, err = db.Exec(`CREATE TABLE users(id INTEGER PRIMARY KEY,balance NUMERIC,role TEXT,status TEXT,deleted_at TIMESTAMP,updated_at TIMESTAMP,username TEXT,email TEXT);
        CREATE TABLE redeem_codes(used_by INTEGER,type TEXT,value NUMERIC,status TEXT);
        INSERT INTO users(id,balance,role,status,deleted_at,username,email) VALUES (1,12.3456,'user','active',NULL,'Alice','alice@example.org'),(2,299,'user','active',NULL,'Bob','bob@example.org');` + string(schema))
	require.NoError(t, err)
	migration, err := os.ReadFile("../../migrations/255_qq_web_pairing.sql")
	require.NoError(t, err)
	// SQLite supports ADD COLUMN but not its PostgreSQL IF NOT EXISTS clause.
	_, err = db.Exec(strings.ReplaceAll(string(migration), "ADD COLUMN IF NOT EXISTS", "ADD COLUMN"))
	require.NoError(t, err)
	client, cache := testutil.NewRedisClient(t)
	cfg := &config.Config{QQClub: config.QQClubConfig{GroupID: "2200001", BotID: "1200001", BotSecret: rand.Text() + rand.Text()}}
	rewardMigration, err := os.ReadFile("../../migrations/256_daily_checkin.sql")
	require.NoError(t, err)
	_, err = db.Exec(string(rewardMigration) + `UPDATE daily_checkin_settings SET enabled=true,max_cents=1;`)
	require.NoError(t, err)
	threshold, err := os.ReadFile("../../migrations/257_daily_checkin_min_recharge.sql")
	require.NoError(t, err)
	_, err = db.Exec(strings.ReplaceAll(string(threshold), "ADD COLUMN IF NOT EXISTS", "ADD COLUMN"))
	require.NoError(t, err)
	receipts, err := os.ReadFile("../../migrations/259_checkin_receipts.sql")
	require.NoError(t, err)
	_, err = db.Exec(string(receipts))
	require.NoError(t, err)
	ch := NewCheckinHandler(db, nil, nil)
	ch.store.Dialect = dialect.SQLite
	h := NewQQClubHandler(qqclub.NewStore(db, client, cfg), nil, cfg, ch)
	h.affiliate = qqTestAffiliate{true}
	r := gin.New()
	for _, a := range []string{"challenge", "pair", "checkin", "balance", "affiliate", "status"} {
		r.POST("/api/v1/bot/"+a, h.Bot(a))
	}
	g := r.Group("/api/v1/user/qq-binding", func(c *gin.Context) {
		c.Set(string(middleware.ContextKeyUser), middleware.AuthSubject{UserID: 1})
		c.Set(string(middleware.ContextKeyUserRole), service.RoleUser)
	})
	g.GET("", h.Status)
	g.POST("/pairing", h.StartPairing)
	g.DELETE("/pairing", h.CancelPairing)
	g.POST("", h.Bind)
	g.DELETE("", h.Unbind)
	return h, r, cache
}

func TestQQClubMembership(t *testing.T) {
	h, _, cache := qqFixture(t)
	store := h.members
	ctx := t.Context()
	const qq = "3200001"
	code, err := store.Issue(ctx, qq)
	require.NoError(t, err)
	_, err = store.Issue(ctx, qq)
	require.ErrorIs(t, err, qqclub.ErrWait)
	require.ErrorIs(t, store.Bind(ctx, 1, "3200002", code), qqclub.ErrCode)
	cache.FastForward(6 * time.Minute)
	require.ErrorIs(t, store.Bind(ctx, 1, qq, code), qqclub.ErrCode)
	code, err = store.Issue(ctx, qq)
	require.NoError(t, err)
	require.NoError(t, store.Bind(ctx, 1, qq, code))
	require.ErrorIs(t, store.Bind(ctx, 2, qq, code), qqclub.ErrCode)
	_, err = store.Issue(ctx, qq)
	require.ErrorIs(t, err, qqclub.ErrBound)
	other, err := store.Issue(ctx, "3200002")
	require.NoError(t, err)
	require.ErrorIs(t, store.Bind(ctx, 1, "3200002", other), qqclub.ErrBound)
	beforeMidnight := time.Date(2026, 1, 1, 15, 59, 0, 0, time.UTC)
	var wg sync.WaitGroup
	results := make(chan bool, 6)
	for range 6 {
		wg.Go(func() {
			receipt, _, e := h.checkin.store.Claim(ctx, 0, qq, beforeMidnight)
			if e != nil {
				t.Error(e)
			}
			results <- receipt.Already
		})
	}
	wg.Wait()
	close(results)
	first := 0
	for already := range results {
		if !already {
			first++
		}
	}
	require.Equal(t, 1, first)
	nextDay := beforeMidnight.Add(time.Minute)
	receipt, _, err := h.checkin.store.Claim(ctx, 0, qq, nextDay)
	require.NoError(t, err)
	require.False(t, receipt.Already)
	require.Equal(t, 2, receipt.Streak)
	state, err := store.Status(ctx, 1, nextDay)
	require.NoError(t, err)
	require.Equal(t, "****0001", state.MaskedQQ)
	require.True(t, state.CheckedToday)
	require.Equal(t, 2, state.Streak)
	receipt, _, err = h.checkin.store.Claim(ctx, 0, qq, nextDay.Add(48*time.Hour))
	require.NoError(t, err)
	require.Equal(t, 1, receipt.Streak)
	balance, err := store.Balance(ctx, qq)
	require.NoError(t, err)
	require.InDelta(t, 12.3756, balance, 1e-8)
	// Unlinking revokes balance access; re-linking does not reset today's attendance.
	require.NoError(t, store.Unbind(ctx, 1))
	_, err = store.Balance(ctx, qq)
	require.ErrorIs(t, err, qqclub.ErrNotBound)
	cache.FastForward(time.Minute)
	code, err = store.Issue(ctx, qq)
	require.NoError(t, err)
	require.NoError(t, store.Bind(ctx, 1, qq, code))
	receipt, _, err = h.checkin.store.Claim(ctx, 0, qq, nextDay.Add(48*time.Hour))
	require.NoError(t, err)
	require.True(t, receipt.Already)
	for _, change := range []string{"status='disabled'", "status='active',role='admin'", "role='user',deleted_at=CURRENT_TIMESTAMP"} {
		_, err = store.DB.Exec("UPDATE users SET " + change + " WHERE id=1")
		require.NoError(t, err)
		_, err = store.Member(ctx, qq)
		require.ErrorIs(t, err, qqclub.ErrNotBound)
		_, err = store.Balance(ctx, qq)
		require.ErrorIs(t, err, qqclub.ErrNotBound)
	}
	require.NoError(t, store.Unbind(ctx, 1))
	state, err = store.Status(ctx, 1, nextDay)
	require.NoError(t, err)
	require.False(t, state.Bound)
}

func TestQQClubWebsiteAccess(t *testing.T) {
	h, r, _ := qqFixture(t)
	r.GET("/test-admin", func(c *gin.Context) {
		c.Set(string(middleware.ContextKeyUser), middleware.AuthSubject{UserID: 1})
		c.Set(string(middleware.ContextKeyUserRole), service.RoleAdmin)
		h.Status(c)
	})
	r.GET("/test-guest", h.Status)
	for _, path := range []string{"/test-admin", "/test-guest"} {
		w := httptest.NewRecorder()
		r.ServeHTTP(w, httptest.NewRequest(http.MethodGet, path, nil))
		require.Equal(t, http.StatusForbidden, w.Code)
		require.NotContains(t, w.Body.String(), "group_id")
	}
	w := httptest.NewRecorder()
	r.ServeHTTP(w, httptest.NewRequest(http.MethodGet, "/api/v1/user/qq-binding", nil))
	require.Equal(t, http.StatusOK, w.Code)
	require.Equal(t, "no-store", w.Header().Get("Cache-Control"))
	require.Contains(t, w.Body.String(), `"group_id":"2200001"`)
	require.NotContains(t, w.Body.String(), string(h.secret))
}

func TestQQClubSignedRequest(t *testing.T) {
	h, r, _ := qqFixture(t)
	require.Nil(t, NewQQClubHandler(qqclub.Store{}, nil, &config.Config{}, nil))
	send := func(group, nonce string, stamp int64, changed bool) int {
		const path = "/api/v1/bot/status"
		body := `{"group_id":"` + group + `","provider_subject":"3200001"}`
		ts := strconv.FormatInt(stamp, 10)
		mac := hmac.New(sha256.New, h.secret)
		_, _ = mac.Write([]byte(strings.Join([]string{ts, nonce, "POST", path, body}, "\n")))
		if changed {
			body += " "
		}
		req := httptest.NewRequest(http.MethodPost, path, strings.NewReader(body))
		req.RemoteAddr = "127.0.0.1:2034"
		req.Header.Set("X-Sub2-Provider-Subject", "3200001")
		req.Header.Set("X-Sub2-Group-Id", group)
		req.Header.Set("X-Sub2-Bot-Nonce", nonce)
		req.Header.Set("X-Sub2-Bot-Timestamp", ts)
		req.Header.Set("X-Sub2-Bot-Signature", hex.EncodeToString(mac.Sum(nil)))
		w := httptest.NewRecorder()
		r.ServeHTTP(w, req)
		return w.Code
	}
	now := time.Now().Unix()
	nonce := rand.Text()
	require.Equal(t, 200, send("2200001", nonce, now, false))
	require.Equal(t, 401, send("2200001", nonce, now, false))
	require.Equal(t, 401, send("2200001", rand.Text(), now-120, false))
	require.Equal(t, 401, send("2200002", rand.Text(), now, false))
	require.Equal(t, 401, send("2200001", rand.Text(), now, true))
}

func TestQQClubAstrBot(t *testing.T) {
	python := os.Getenv("QQ_CLUB_TEST_PYTHON")
	if python == "" {
		t.Skip("set QQ_CLUB_TEST_PYTHON to an isolated AstrBot venv for the OneBot smoke test")
	}
	h, r, _ := qqFixture(t)
	server := httptest.NewServer(r)
	defer server.Close()
	addr, err := url.Parse(server.URL)
	require.NoError(t, err)
	ctx, cancel := context.WithTimeout(t.Context(), 75*time.Second)
	defer cancel()
	script := filepath.Join("..", "..", "..", "deploy", "astrbot", "verify_club.py")
	// Only execute the project's isolated interpreter, not an arbitrary environment path.
	venv := filepath.Join("..", "..", "..", "output", "astrbot-local", "venv")
	interpreter := filepath.Join(venv, "bin", "python")
	if runtime.GOOS == "windows" {
		interpreter = filepath.Join(venv, "Scripts", "python.exe")
	}
	expected, err := filepath.Abs(interpreter)
	require.NoError(t, err)
	require.Equal(t, expected, filepath.Clean(python), "QQ_CLUB_TEST_PYTHON must point to the project AstrBot venv")
	cmd := exec.CommandContext(ctx, interpreter, "-X", "utf8", "-B", script)
	cmd.Env = append(os.Environ(), "QQ_CLUB_FIXTURE_PORT="+addr.Port(), "QQ_CLUB_FIXTURE_SECRET="+string(h.secret))
	output, err := cmd.CombinedOutput()
	require.NoError(t, err, "%s", output)
	require.Contains(t, string(output), "PASS")
}
