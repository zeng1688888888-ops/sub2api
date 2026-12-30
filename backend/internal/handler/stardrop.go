package handler

import (
	"context"
	"database/sql"
	"errors"
	"net/http"
	"time"

	"github.com/Wei-Shaw/sub2api/internal/pkg/response"
	"github.com/Wei-Shaw/sub2api/internal/server/middleware"
	"github.com/Wei-Shaw/sub2api/internal/service"
	"github.com/Wei-Shaw/sub2api/internal/stardrop"
	"github.com/gin-gonic/gin"
)

type StardropHandler struct {
	store   stardrop.Store
	auth    service.APIKeyAuthCacheInvalidator
	billing *service.BillingCacheService
}

func NewStardropHandler(db *sql.DB, auth service.APIKeyAuthCacheInvalidator, billing *service.BillingCacheService) *StardropHandler {
	return &StardropHandler{store: stardrop.Store{DB: db}, auth: auth, billing: billing}
}

func starReply(c *gin.Context, data any, err error) {
	c.Header("Cache-Control", "no-store")
	switch {
	case err == nil:
		response.Success(c, data)
	case errors.Is(err, stardrop.ErrInvalid):
		response.BadRequest(c, "Invalid promotion parameters")
	case errors.Is(err, stardrop.ErrConflict):
		response.Error(c, http.StatusConflict, "State changed; refresh and retry")
	default:
		response.Error(c, http.StatusServiceUnavailable, "Promotion unavailable")
	}
}

func starBody(c *gin.Context, body any) bool {
	c.Request.Body = http.MaxBytesReader(c.Writer, c.Request.Body, 24576)
	if c.ShouldBindJSON(body) != nil {
		starReply(c, nil, stardrop.ErrInvalid)
		return false
	}
	return true
}

func (h *StardropHandler) Wallet(c *gin.Context) {
	uid, ok := rewardUser(c)
	if !ok {
		return
	}
	w, err := h.store.Wallet(c.Request.Context(), uid)
	starReply(c, w, err)
}

func (h *StardropHandler) Open(c *gin.Context) {
	uid, ok := rewardUser(c)
	if !ok {
		return
	}
	var body struct {
		IDs []int64 `json:"ids" binding:"required,min=1,max=100,unique,dive,gt=0"`
	}
	if !starBody(c, &body) {
		return
	}
	award, err := h.store.Open(c.Request.Context(), uid, body.IDs)
	if err == nil {
		ctx, cancel := context.WithTimeout(context.WithoutCancel(c.Request.Context()), 5*time.Second)
		defer cancel()
		if h.billing != nil {
			_ = h.billing.InvalidateUserBalance(ctx, uid)
		}
		if h.auth != nil {
			h.auth.InvalidateAuthCacheByUserID(ctx, uid)
		}
		middleware.SetAuditExtra(c, map[string]any{"boxes": award.Count, "reward_cents": award.Cents})
	}
	starReply(c, award, err)
}

func (h *StardropHandler) Settings(c *gin.Context) {
	r, err := h.store.Settings(c.Request.Context())
	starReply(c, r, err)
}

func (h *StardropHandler) Save(c *gin.Context) {
	var body struct {
		PeriodID   int64  `json:"period_id" binding:"required,gt=0"`
		Name       string `json:"name" binding:"max=40"`
		Version    int64  `json:"version" binding:"required,gt=0"`
		Enabled    *bool  `json:"enabled" binding:"required"`
		Codes      *bool  `json:"codes_enabled" binding:"required"`
		Admin      *bool  `json:"admin_enabled" binding:"required"`
		Threshold  int    `json:"threshold_cents" binding:"required"`
		Min        int    `json:"min_cents" binding:"required"`
		Max        int    `json:"max_cents" binding:"required"`
		UserLimit  int    `json:"user_limit" binding:"required"`
		TotalLimit int    `json:"total_limit" binding:"required"`
	}
	if !starBody(c, &body) {
		return
	}
	r, err := h.store.Save(c.Request.Context(), stardrop.Rules{
		PeriodID: body.PeriodID, Name: body.Name, Version: body.Version,
		Enabled: *body.Enabled, CodesEnabled: *body.Codes, AdminEnabled: *body.Admin,
		Threshold: body.Threshold, Min: body.Min, Max: body.Max,
		UserLimit: body.UserLimit, TotalLimit: body.TotalLimit,
	})
	if err == nil {
		middleware.SetAuditExtra(c, map[string]any{
			"period_id": r.PeriodID, "enabled": r.Enabled, "config_version": r.Version,
			"codes_enabled": r.CodesEnabled, "admin_enabled": r.AdminEnabled,
		})
	}
	starReply(c, r, err)
}

func (h *StardropHandler) End(c *gin.Context) {
	var body struct {
		PeriodID int64 `json:"period_id" binding:"required,gt=0"`
		Version  int64 `json:"version" binding:"required,gt=0"`
	}
	if !starBody(c, &body) {
		return
	}
	r, err := h.store.End(c.Request.Context(), body.PeriodID, body.Version)
	if err == nil {
		middleware.SetAuditExtra(c, map[string]any{"period_id": r.PeriodID})
	}
	starReply(c, r, err)
}

func (h *StardropHandler) Next(c *gin.Context) {
	var body struct {
		PeriodID int64  `json:"period_id" binding:"required,gt=0"`
		Version  int64  `json:"version" binding:"required,gt=0"`
		Name     string `json:"name" binding:"max=40"`
		Inherit  *bool  `json:"inherit" binding:"required"`
	}
	if !starBody(c, &body) {
		return
	}
	r, err := h.store.Next(c.Request.Context(), body.PeriodID, body.Version, body.Name, *body.Inherit)
	if err == nil {
		middleware.SetAuditExtra(c, map[string]any{"period_id": r.PeriodID, "inherit": r.Inherit})
	}
	starReply(c, r, err)
}

func (h *StardropHandler) Report(c *gin.Context) {
	var filter stardrop.Filter
	if c.ShouldBindQuery(&filter) != nil {
		starReply(c, nil, stardrop.ErrInvalid)
		return
	}
	ctx, cancel := context.WithTimeout(c.Request.Context(), 8*time.Second)
	defer cancel()
	r, err := h.store.Report(ctx, filter, time.Now())
	starReply(c, r, err)
}

func (h *StardropHandler) Retry(c *gin.Context) {
	var body struct {
		ID int64 `json:"event_id" binding:"required,gt=0"`
	}
	if !starBody(c, &body) {
		return
	}
	starReply(c, gin.H{"event_id": body.ID}, h.store.Retry(c.Request.Context(), body.ID))
}
