package middleware

import (
	"bytes"
	"encoding/json"
	"net/http"
	"net/http/httptest"
	"testing"

	"github.com/Wei-Shaw/sub2api/internal/service"
	"github.com/gin-gonic/gin"
	"github.com/stretchr/testify/require"
)

func TestOpenAITOTPExportAuditOmitsRequestAndResponseCredentials(t *testing.T) {
	gin.SetMode(gin.TestMode)
	for _, outcome := range []struct {
		name   string
		status int
		result string
	}{
		{name: "success", status: http.StatusOK, result: "success"},
		{name: "failure", status: http.StatusBadRequest, result: "failed"},
	} {
		t.Run(outcome.name, func(t *testing.T) {
			repository := &auditCaptureRepository{}
			auditService := service.NewAuditLogService(repository, nil)
			auditService.Start()
			t.Cleanup(auditService.Stop)

			router := gin.New()
			router.Use(func(c *gin.Context) {
				c.Set(string(ContextKeyUser), AuthSubject{UserID: 77})
				c.Set(string(ContextKeyUserRole), service.RoleAdmin)
				c.Next()
			})
			router.Use(gin.HandlerFunc(NewAuditLogMiddleware(auditService)))
			router.POST("/api/v1/admin/accounts/:id/totp-export", func(c *gin.Context) {
				var payload map[string]any
				require.NoError(t, c.ShouldBindJSON(&payload))
				require.Equal(t, "current", payload["source"])
				require.Equal(t, "audit-canary-request-secret", payload["secret"])
				require.Equal(t, "audit-canary-unknown-field", payload["unknown_field"])
				SetAuditExtra(c, map[string]any{
					"result": outcome.result, "http_status": outcome.status,
					"secret": "audit-canary-extra-secret", "password": "audit-canary-extra-password",
					"unknown_field": "audit-canary-extra-unknown", "nested": payload,
				})
				c.JSON(outcome.status, gin.H{
					"secret": "audit-canary-response-secret", "password": "audit-canary-response-password",
					"otpauth_uri": "otpauth://totp/example?secret=audit-canary-response-uri",
					"error":       "audit-canary-response-error",
				})
			})

			request := httptest.NewRequest(http.MethodPost, "/api/v1/admin/accounts/42/totp-export",
				bytes.NewBufferString(`{"source":"current","include_password":true,"secret":"audit-canary-request-secret","password":"audit-canary-request-password","unknown_field":"audit-canary-unknown-field","unknown_nested":{"value":"audit-canary-nested-field"}}`))
			request.Header.Set("Content-Type", "application/json")
			recorder := httptest.NewRecorder()
			router.ServeHTTP(recorder, request)
			require.Equal(t, outcome.status, recorder.Code)
			require.Contains(t, recorder.Body.String(), "audit-canary-response-secret", "the response must reach the caller")
			auditService.Stop()

			repository.mu.Lock()
			logs := append([]*service.AuditLog(nil), repository.logs...)
			repository.mu.Unlock()
			require.Len(t, logs, 1)
			entry := logs[0]
			require.Equal(t, "admin.accounts.totp.export", entry.Action)
			require.Equal(t, http.MethodPost, entry.Method)
			require.Equal(t, "/api/v1/admin/accounts/:id/totp-export", entry.Path)
			require.Equal(t, outcome.status, entry.StatusCode)
			require.NotNil(t, entry.ActorUserID)
			require.EqualValues(t, 77, *entry.ActorUserID)
			require.Equal(t, service.RoleAdmin, entry.ActorRole)
			require.Equal(t, "<credential-bearing body omitted>", entry.RequestBody)
			require.Equal(t, map[string]any{
				"result": outcome.result, "http_status": outcome.status,
				"params": map[string]string{"id": "42"},
			}, entry.Extra, "only safe operation metadata may be retained")
			serialized, err := json.Marshal(entry)
			require.NoError(t, err)
			require.NotContains(t, string(serialized), "audit-canary", "neither request, response nor unapproved metadata may enter the audit record")
		})
	}
}
