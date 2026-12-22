package admin

import (
	"net/http"

	"github.com/Wei-Shaw/sub2api/internal/pkg/adminaccess"
	"github.com/Wei-Shaw/sub2api/internal/pkg/response"
	"github.com/Wei-Shaw/sub2api/internal/server/middleware"
	"github.com/Wei-Shaw/sub2api/internal/service"
	"github.com/gin-gonic/gin"
)

func (h *OpenAIOAuthReauthHandler) ExportTOTP(c *gin.Context) {
	c.Header("Cache-Control", "no-store")
	c.Header("Pragma", "no-cache")
	if _, authenticated := middleware.GetAuthSubjectFromContext(c); !authenticated {
		response.Unauthorized(c, "Administrator authentication required")
		return
	}
	if c.GetString(string(middleware.ContextKeyUserRole)) != service.RoleAdmin || adminaccess.RestrictedFromContext(c.Request.Context()) != nil {
		response.Forbidden(c, "Administrator access required")
		return
	}
	id, ok := parseReauthAccountID(c)
	if !ok {
		return
	}
	var req struct {
		Source          string `json:"source"`
		IncludePassword bool   `json:"include_password"`
	}
	c.Request.Body = http.MaxBytesReader(c.Writer, c.Request.Body, 4096)
	if err := c.ShouldBindJSON(&req); err != nil {
		response.BadRequest(c, "Invalid export request")
		return
	}
	result, err := h.service.ExportTOTP(c.Request.Context(), id, req.Source, req.IncludePassword)
	if err != nil {
		response.ErrorFrom(c, err)
		return
	}
	response.Success(c, result)
}
