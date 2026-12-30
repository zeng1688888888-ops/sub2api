package handler

import (
	"context"
	"net/http"
	"net/http/httptest"
	"strings"
	"testing"

	"github.com/Wei-Shaw/sub2api/internal/server/middleware"
	"github.com/Wei-Shaw/sub2api/internal/service"
	"github.com/gin-gonic/gin"
	"github.com/stretchr/testify/require"
	"github.com/tidwall/gjson"
)

type checkinAuthCache struct {
	service.APIKeyAuthCacheInvalidator
	users []int64
}

func (c *checkinAuthCache) InvalidateAuthCacheByUserID(_ context.Context, id int64) {
	c.users = append(c.users, id)
}

func TestCheckinHandlers(t *testing.T) {
	qq, r, _ := qqFixture(t)
	h := qq.checkin
	cache := &checkinAuthCache{}
	h.auth = cache
	auth := func(role string) gin.HandlerFunc {
		return func(c *gin.Context) {
			c.Set(string(middleware.ContextKeyUser), middleware.AuthSubject{UserID: 1})
			c.Set(string(middleware.ContextKeyUserRole), role)
		}
	}
	r.GET("/calendar", auth(service.RoleUser), h.Calendar)
	r.POST("/claim", auth(service.RoleUser), h.Claim)
	r.POST("/guest", h.Claim)
	r.POST("/staff", auth(service.RoleAdmin), h.Claim)
	r.PUT("/settings", auth(service.RoleAdmin), h.AdminSave)
	r.GET("/settings", auth(service.RoleAdmin), h.AdminReport)
	run := func(method, path, body string, status int) string {
		t.Helper()
		w := httptest.NewRecorder()
		req := httptest.NewRequest(method, path, strings.NewReader(body))
		req.Header.Set("Content-Type", "application/json")
		r.ServeHTTP(w, req)
		require.Equal(t, status, w.Code, w.Body.String())
		require.Equal(t, "no-store", w.Header().Get("Cache-Control"))
		return w.Body.String()
	}
	for _, path := range []string{"/guest", "/staff"} {
		run("POST", path, "", http.StatusForbidden)
	}
	run("PUT", "/settings", `{"enabled":true}`, 400)
	const off = `{"enabled":false,"min_cents":5,"max_cents":5,"milestones":[],"monthly_cap_cents":0,"daily_budget_cents":1000,"min_recharge_cents":0}`
	run("PUT", "/settings", off, 200)
	require.Contains(t, run("POST", "/claim", "", 403), "签到功能暂未开启。")
	require.Contains(t, run("GET", "/calendar", "", 200), `"enabled":false`)
	require.Empty(t, cache.users)
	on := strings.Replace(off, "false", "true", 1)
	run("PUT", "/settings", strings.Replace(on, `"min_recharge_cents":0`, `"min_recharge_cents":500`, 1), 200)
	run("PUT", "/settings", strings.Replace(on, `,"min_recharge_cents":0`, "", 1), 400)
	require.Contains(t, run("GET", "/calendar", "", 200), `"recharge_shortfall_cents":500`)
	blocked := run("POST", "/claim", `{"min_recharge_cents":0}`, 403)
	require.Contains(t, blocked, "CHECKIN_RECHARGE_REQUIRED")
	require.NotContains(t, blocked, "shortfall")
	require.Empty(t, cache.users)
	run("PUT", "/settings", on, 200)
	receipt := run("POST", "/claim", `{"user_id":2,"total_reward_cents":33333}`, 200)
	require.Contains(t, receipt, `"total_reward_cents":5`)
	require.NotContains(t, receipt, "balance")
	require.Contains(t, run("POST", "/claim", "", 200), `"already_checked_in":true`)
	require.Equal(t, []int64{1}, cache.users)
	calendar := run("GET", "/calendar", "", 200)
	require.Contains(t, calendar, `"checked_today":true`)
	require.NotContains(t, calendar, "daily_budget_cents")
	require.NotContains(t, calendar, "user_id")
	require.NotContains(t, calendar, "username")
	require.NotContains(t, calendar, "email")
	require.NotContains(t, receipt, "alice@example.org")
	report := run("GET", "/settings", "", 200)
	// The admin page disables editing and filtering if either field is absent.
	data := gjson.Get(report, "data")
	require.NotEmpty(t, data.Get("today").String())
	require.Equal(t, data.Get("today").String(), data.Get("date").String())
	require.Equal(t, "0", data.Get("rules.min_recharge_cents").Raw)
	require.Contains(t, report, `"user_id":1`)
	require.Contains(t, report, `"username":"Alice"`)
	require.Contains(t, report, `"email":"alice@example.org"`)
	require.Contains(t, report, `"spent_cents":5`)
	require.Contains(t, run("GET", "/settings?user=BOB", "", 200), `"count":0`)
	require.Contains(t, run("GET", "/settings?user=alice%40", "", 200), `"count":1`)
	require.Contains(t, run("GET", "/settings?date=2020-01-01", "", 200), `"spent_cents":0`)
	run("GET", "/settings?date=not-a-day", "", 400)
	run("GET", "/settings?page=-1", "", 400)
	run("GET", "/calendar?month=invalid", "", 400)
	run("PUT", "/settings", off, 200)
	require.Contains(t, run("POST", "/claim", "", 403), "CHECKIN_DISABLED")
}
