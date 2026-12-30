package routes

import (
	"github.com/Wei-Shaw/sub2api/internal/handler"
	"github.com/Wei-Shaw/sub2api/internal/server/middleware"
	"github.com/Wei-Shaw/sub2api/internal/service"
	"github.com/gin-gonic/gin"
)

// Browser-only account action: independent of the optional QQ deployment and
// deliberately not included in the MCP user route set.
func RegisterCheckinRoutes(v1 *gin.RouterGroup, h *handler.CheckinHandler, jwt middleware.JWTAuthMiddleware,
	audit middleware.AuditLogMiddleware, settings *service.SettingService, limit *middleware.PanelRateLimiter) {
	if h == nil {
		return
	}
	web := v1.Group("/user/checkin", gin.HandlerFunc(jwt), middleware.BackendModeUserGuard(settings), limit.Global(), gin.HandlerFunc(audit))
	web.GET("", h.Calendar)
	web.POST("", limit.Heavy(), h.Claim)
}
