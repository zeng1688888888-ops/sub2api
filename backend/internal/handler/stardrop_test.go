package handler

import (
	"net/http"
	"net/http/httptest"
	"strings"
	"testing"

	"github.com/Wei-Shaw/sub2api/internal/server/middleware"
	"github.com/Wei-Shaw/sub2api/internal/service"
	"github.com/gin-gonic/gin"
	"github.com/stretchr/testify/require"
)

func TestStardropInputBoundary(t *testing.T) {
	h := NewStardropHandler(nil, nil, nil)
	for _, tc := range []struct {
		name, role, body string
		handler          gin.HandlerFunc
		status           int
	}{
		{"browser user required", "", "", h.Wallet, 403},
		{"admins do not draw", service.RoleAdmin, `{"ids":[1]}`, h.Open, 403},
		{"no empty draws", service.RoleUser, `{"ids":[]}`, h.Open, 400},
		{"one entry per box", service.RoleUser, `{"ids":[2,2]}`, h.Open, 400},
		{"settings are a complete replacement", service.RoleAdmin, `{"enabled":true}`, h.Save, 400},
		{"end requires period revision", service.RoleAdmin, `{"period_id":1}`, h.End, 400},
		{"inheritance must be explicit", service.RoleAdmin, `{"period_id":1,"version":3}`, h.Next, 400},
		{"period name length", service.RoleAdmin, `{"period_id":1,"version":3,"inherit":true,"name":"` + strings.Repeat("长", 41) + `"}`, h.Next, 400},
		{"both source switches required", service.RoleAdmin, `{"period_id":1,"version":1,"enabled":true,"codes_enabled":true,"threshold_cents":1000,"min_cents":10,"max_cents":40,"user_limit":10,"total_limit":500}`, h.Save, 400},
	} {
		t.Run(tc.name, func(t *testing.T) {
			recorder := httptest.NewRecorder()
			c, _ := gin.CreateTestContext(recorder)
			c.Request = httptest.NewRequest(http.MethodPost, "/", strings.NewReader(tc.body))
			c.Request.Header.Set("Content-Type", "application/json")
			if tc.role != "" {
				c.Set(string(middleware.ContextKeyUser), middleware.AuthSubject{UserID: 1})
				c.Set(string(middleware.ContextKeyUserRole), tc.role)
			}
			tc.handler(c)
			require.Equal(t, tc.status, recorder.Code)
			require.Equal(t, "no-store", recorder.Header().Get("Cache-Control"))
		})
	}
}
