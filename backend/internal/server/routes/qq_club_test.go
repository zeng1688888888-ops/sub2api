package routes

import (
	"net/http"
	"net/http/httptest"
	"testing"
	"time"

	"github.com/Wei-Shaw/sub2api/internal/handler"
	"github.com/gin-gonic/gin"
	"github.com/stretchr/testify/require"
)

func TestQQClubBotBudgetIsSharedAndDoesNotBlockWebsite(t *testing.T) {
	r := gin.New()
	post := func(path string) *httptest.ResponseRecorder {
		req := httptest.NewRequest(http.MethodPost, path, nil)
		req.RemoteAddr = "127.0.0.1:1234"
		w := httptest.NewRecorder()
		r.ServeHTTP(w, req)
		return w
	}
	ok := func(c *gin.Context) {
		_, bounded := c.Request.Context().Deadline()
		require.False(t, bounded)
		c.Status(http.StatusNoContent)
	}
	r.POST("/v1/messages", ok)
	r.POST("/api/v1/user/checkin", ok)
	bot := r.Group("/api/v1/bot", qqBotBudget())
	bot.POST("/balance", func(c *gin.Context) {
		deadline, bounded := c.Request.Context().Deadline()
		require.True(t, bounded)
		require.LessOrEqual(t, time.Until(deadline), 3*time.Second)
		if v := c.Query("hold"); v == "1" {
			require.Equal(t, http.StatusNoContent, post("/api/v1/bot/checkin").Code)
		}
		c.Status(http.StatusNoContent)
	})
	bot.POST("/checkin", func(c *gin.Context) {
		// Both slots are now held by different commands. A third cannot queue.
		busy := post("/api/v1/bot/balance")
		require.Equal(t, http.StatusTooManyRequests, busy.Code)
		require.Contains(t, busy.Body.String(), "QQ_BUSY")
		require.Equal(t, "1", busy.Header().Get("Retry-After"))
		require.Equal(t, http.StatusNoContent, post("/v1/messages").Code)
		require.Equal(t, http.StatusNoContent, post("/api/v1/user/checkin").Code)
		c.Status(http.StatusNoContent)
	})
	require.Equal(t, http.StatusNoContent, post("/api/v1/bot/balance?hold=1").Code)
	require.Equal(t, http.StatusNoContent, post("/api/v1/bot/balance").Code)
	for range 20 {
		post("/api/v1/bot/balance")
	}
	require.Equal(t, http.StatusTooManyRequests, post("/api/v1/bot/balance").Code)
	require.Equal(t, http.StatusNoContent, post("/v1/messages").Code)
}

func TestQQClubRefusesPublicProxyBeforeCallingServices(t *testing.T) {
	r := gin.New()
	r.POST("/bot", qqBotBudget(), func(c *gin.Context) { t.Fatal("proxied request entered the bot service") })
	for _, name := range []string{"Forwarded", "X-Forwarded-For", "X-Real-IP", "X-Forwarded-Proto"} {
		req := httptest.NewRequest(http.MethodPost, "/bot", nil)
		req.RemoteAddr = "127.0.0.1:8888"
		req.Header.Set(name, "proxy")
		w := httptest.NewRecorder()
		r.ServeHTTP(w, req)
		require.Equal(t, http.StatusUnauthorized, w.Code)
	}
}

func TestQQClubRoutes(t *testing.T) {
	const path = "/api/v1/user/qq-binding"
	r := gin.New()
	v1 := r.Group("/api/v1")
	RegisterQQClubRoutes(v1, nil, nil, nil, nil, nil, nil)
	require.Empty(t, r.Routes())

	var calls []string
	RegisterQQClubRoutes(v1, &handler.QQClubHandler{}, func(c *gin.Context) {
		calls = append(calls, "jwt")
		c.Next()
	}, func(c *gin.Context) {
		calls = append(calls, "audit")
		c.Next()
	}, func(c *gin.Context) {
		calls = append(calls, "step-up")
		c.AbortWithStatus(http.StatusForbidden)
	}, nil, nil)
	for _, method := range []string{http.MethodGet, http.MethodPost, http.MethodDelete} {
		calls = nil
		w := httptest.NewRecorder()
		r.ServeHTTP(w, httptest.NewRequest(method, path, nil))
		require.Equal(t, http.StatusForbidden, w.Code)
		want := []string{"jwt", "audit"}
		if method != http.MethodGet {
			want = append(want, "step-up")
		}
		require.Equal(t, want, calls)
	}
	for _, method := range []string{http.MethodPost, http.MethodDelete} {
		calls = nil
		w := httptest.NewRecorder()
		r.ServeHTTP(w, httptest.NewRequest(method, path+"/pairing", nil))
		require.Equal(t, http.StatusForbidden, w.Code)
		require.Equal(t, []string{"jwt", "audit", "step-up"}, calls)
	}
	for _, action := range []string{"challenge", "pair", "balance", "checkin", "affiliate", "status"} {
		calls = nil
		w := httptest.NewRecorder()
		r.ServeHTTP(w, httptest.NewRequest(http.MethodPost, "/api/v1/bot/"+action, nil))
		require.Equal(t, http.StatusUnauthorized, w.Code)
		require.Empty(t, calls)
	}
}
