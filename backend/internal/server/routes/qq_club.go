package routes

import (
	"context"
	"net"
	"net/http"
	"time"

	"github.com/Wei-Shaw/sub2api/internal/handler"
	"github.com/Wei-Shaw/sub2api/internal/pkg/response"
	"github.com/Wei-Shaw/sub2api/internal/server/middleware"
	"github.com/Wei-Shaw/sub2api/internal/service"
	"github.com/gin-gonic/gin"
	"golang.org/x/time/rate"
)

// Register separately from RegisterUserRoutes: these endpoints must not appear in MCP.
func RegisterQQClubRoutes(v1 *gin.RouterGroup, h *handler.QQClubHandler, jwt middleware.JWTAuthMiddleware,
	audit middleware.AuditLogMiddleware, stepUp middleware.StepUpAuthMiddleware, settings *service.SettingService,
	limit *middleware.PanelRateLimiter) {
	if h == nil {
		return
	}
	web := v1.Group("/user/qq-binding", gin.HandlerFunc(jwt), middleware.BackendModeUserGuard(settings), limit.Global(), gin.HandlerFunc(audit))
	web.GET("", h.Status)
	web.POST("/pairing", limit.Heavy(), gin.HandlerFunc(stepUp), h.StartPairing)
	web.DELETE("/pairing", limit.Heavy(), gin.HandlerFunc(stepUp), h.CancelPairing)
	web.POST("", limit.Heavy(), gin.HandlerFunc(stepUp), h.Bind)
	web.DELETE("", limit.Heavy(), gin.HandlerFunc(stepUp), h.Unbind)
	bot := v1.Group("/bot", qqBotBudget(), middleware.BackendModeUserGuard(settings))
	for _, action := range []string{"challenge", "pair", "checkin", "balance", "affiliate", "status"} {
		bot.POST("/"+action, h.Bot(action))
	}
}

// One local budget per gateway process across ALL bot commands. Never queue
// callers or consult a shared store just to decide whether to admit them.
func qqBotBudget() gin.HandlerFunc {
	slots := make(chan struct{}, 2)
	limiter := rate.NewLimiter(5, 10)
	return func(c *gin.Context) {
		c.Header("Cache-Control", "no-store")
		r := c.Request
		host, _, err := net.SplitHostPort(r.RemoteAddr)
		if err != nil || !net.ParseIP(host).IsLoopback() || r.Header.Get("Forwarded") != "" ||
			r.Header.Get("X-Forwarded-For") != "" || r.Header.Get("X-Real-IP") != "" || r.Header.Get("X-Forwarded-Proto") != "" {
			response.Unauthorized(c, "Invalid bot request")
			c.Abort()
			return
		}
		if limiter.Allow() {
			select {
			case slots <- struct{}{}:
				defer func() { <-slots }()
				ctx, cancel := context.WithTimeout(r.Context(), 3*time.Second)
				defer cancel()
				c.Request = r.WithContext(ctx)
				c.Next()
				return
			default:
			}
		}
		c.Header("Retry-After", "1")
		response.ErrorWithDetails(c, http.StatusTooManyRequests, "QQ service busy", "QQ_BUSY", nil)
		c.Abort()
	}
}
