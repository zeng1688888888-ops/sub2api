package routes

import (
	"net/http"
	"net/http/httptest"
	"strings"
	"testing"

	"github.com/Wei-Shaw/sub2api/internal/handler"
	adminhandler "github.com/Wei-Shaw/sub2api/internal/handler/admin"
	"github.com/gin-gonic/gin"
	"github.com/stretchr/testify/require"
)

func TestExportTOTPRouteRegistersWithoutCredentialWorker(t *testing.T) {
	gin.SetMode(gin.TestMode)
	router := gin.New()
	h := &handler.Handlers{Admin: &handler.AdminHandlers{OpenAIOAuthReauth: adminhandler.NewOpenAIOAuthReauthHandler(nil)}}
	registerCredentialOperationsRoutes(router.Group("/api/v1/admin"), h)
	request := httptest.NewRequest(http.MethodPost, "/api/v1/admin/accounts/42/totp-export", strings.NewReader(`{"source":"current"}`))
	response := httptest.NewRecorder()
	router.ServeHTTP(response, request)
	require.Equal(t, http.StatusUnauthorized, response.Code, "the export handler must be registered and reject anonymous requests")
	require.Equal(t, "no-store", response.Header().Get("Cache-Control"))
}
