package admin

import (
	"context"
	"net/http"
	"net/http/httptest"
	"strings"
	"testing"

	"github.com/Wei-Shaw/sub2api/internal/pkg/adminaccess"
	"github.com/Wei-Shaw/sub2api/internal/server/middleware"
	"github.com/Wei-Shaw/sub2api/internal/service"
	"github.com/gin-gonic/gin"
	"github.com/stretchr/testify/require"
)

type totpExportHandlerRepo struct {
	service.OpenAIOAuthReauthRepository
}

func (totpExportHandlerRepo) GetConfig(context.Context, int64) (*service.OpenAIOAuthReauthStoredConfig, error) {
	return &service.OpenAIOAuthReauthStoredConfig{
		AccountID: 42, LoginEmail: "synthetic@example.test", CredentialMode: service.OpenAIOAuthReauthModePasswordTOTP,
		TOTPSecretCiphertext: "fixture:JBSWY3DPEHPK3PXP", PasswordCiphertext: "fixture:synthetic-password",
	}, nil
}

type totpExportHandlerAccounts struct{}

func (totpExportHandlerAccounts) GetAccount(context.Context, int64) (*service.Account, error) {
	return &service.Account{ID: 42, Platform: service.PlatformOpenAI, Type: service.AccountTypeOAuth,
		Credentials: map[string]any{"email": "synthetic@example.test"}}, nil
}
func (totpExportHandlerAccounts) GetProxy(context.Context, int64) (*service.Proxy, error) {
	panic("export must not request a proxy")
}

type totpExportHandlerEncryptor struct{}

func (totpExportHandlerEncryptor) Encrypt(string) (string, error) {
	panic("export must not write secrets")
}
func (totpExportHandlerEncryptor) Decrypt(s string) (string, error) {
	return strings.TrimPrefix(s, "fixture:"), nil
}

func TestExportTOTPRequiresAdministratorAndDisablesCaching(t *testing.T) {
	gin.SetMode(gin.TestMode)
	for _, tc := range []struct {
		name       string
		role       string
		restricted bool
		status     int
	}{
		{"anonymous", "", false, http.StatusUnauthorized},
		{"user", "user", false, http.StatusForbidden},
		{"restricted administrator", service.RoleAdmin, true, http.StatusForbidden},
	} {
		t.Run(tc.name, func(t *testing.T) {
			recorder := httptest.NewRecorder()
			c, _ := gin.CreateTestContext(recorder)
			c.Request = httptest.NewRequest(http.MethodPost, "/accounts/42/totp-export", strings.NewReader(`{"source":"current"}`))
			if tc.role != "" {
				c.Set(string(middleware.ContextKeyUser), middleware.AuthSubject{UserID: 1})
				c.Set(string(middleware.ContextKeyUserRole), tc.role)
			}
			if tc.restricted {
				c.Request = c.Request.WithContext(adminaccess.WithPrincipal(c.Request.Context(), &adminaccess.Principal{}))
			}
			(&OpenAIOAuthReauthHandler{}).ExportTOTP(c)
			require.Equal(t, tc.status, recorder.Code)
			require.Equal(t, "no-store", recorder.Header().Get("Cache-Control"))
			require.Equal(t, "no-cache", recorder.Header().Get("Pragma"))
		})
	}
}

func TestExportTOTPHandlerDefaultsToNoPasswordAndRejectsOtherSources(t *testing.T) {
	gin.SetMode(gin.TestMode)
	svc := service.NewOpenAIOAuthReauthService(totpExportHandlerRepo{}, totpExportHandlerAccounts{}, nil, nil, totpExportHandlerEncryptor{}, true, nil, nil)
	h := NewOpenAIOAuthReauthHandler(svc)
	for _, tc := range []struct {
		body     string
		status   int
		password bool
	}{
		{`{"source":"current"}`, http.StatusOK, false},
		{`{"source":"current","include_password":true}`, http.StatusOK, true},
		{`{"source":"candidate"}`, http.StatusBadRequest, false},
		{`{"source":"previous"}`, http.StatusBadRequest, false},
		{`{"source":"current","include_password":"synthetic-password"}`, http.StatusBadRequest, false},
		{`{"source":"current","extra":"` + strings.Repeat("x", 4096) + `"}`, http.StatusBadRequest, false},
	} {
		recorder := httptest.NewRecorder()
		c, _ := gin.CreateTestContext(recorder)
		c.Params = gin.Params{{Key: "id", Value: "42"}}
		c.Request = httptest.NewRequest(http.MethodPost, "/accounts/42/totp-export", strings.NewReader(tc.body))
		c.Set(string(middleware.ContextKeyUser), middleware.AuthSubject{UserID: 1})
		c.Set(string(middleware.ContextKeyUserRole), service.RoleAdmin)
		h.ExportTOTP(c)
		require.Equal(t, tc.status, recorder.Code)
		require.Equal(t, "no-store", recorder.Header().Get("Cache-Control"))
		if tc.password {
			require.Contains(t, recorder.Body.String(), "synthetic-password")
		} else {
			require.NotContains(t, recorder.Body.String(), "synthetic-password")
		}
		if tc.status != http.StatusOK {
			require.NotContains(t, recorder.Body.String(), "JBSWY3DPEHPK3PXP")
		}
	}
}
