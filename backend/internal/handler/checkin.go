package handler

import (
	"context"
	"database/sql"
	"errors"
	"net/http"
	"strconv"
	"time"

	"github.com/Wei-Shaw/sub2api/internal/checkin"
	"github.com/Wei-Shaw/sub2api/internal/pkg/response"
	"github.com/Wei-Shaw/sub2api/internal/qqclub"
	"github.com/Wei-Shaw/sub2api/internal/server/middleware"
	"github.com/Wei-Shaw/sub2api/internal/service"
	"github.com/gin-gonic/gin"
)

type CheckinHandler struct {
	store   checkin.Store
	auth    service.APIKeyAuthCacheInvalidator
	billing *service.BillingCacheService
}

func NewCheckinHandler(db *sql.DB, auth service.APIKeyAuthCacheInvalidator, billing *service.BillingCacheService) *CheckinHandler {
	return &CheckinHandler{store: checkin.Store{DB: db}, auth: auth, billing: billing}
}

func rewardUser(c *gin.Context) (int64, bool) {
	c.Header("Cache-Control", "no-store")
	user, ok := middleware.GetAuthSubjectFromContext(c)
	role, _ := middleware.GetUserRoleFromContext(c)
	if !ok || user.UserID <= 0 || role != service.RoleUser {
		response.Forbidden(c, "Rewards are available to regular users only")
		return 0, false
	}
	return user.UserID, true
}

func checkinError(c *gin.Context, err error) {
	switch {
	case errors.Is(err, checkin.ErrDisabled):
		response.ErrorWithDetails(c, http.StatusForbidden, "签到功能暂未开启。", "CHECKIN_DISABLED", nil)
	case errors.Is(err, checkin.ErrRechargeRequired):
		response.ErrorWithDetails(c, http.StatusForbidden, "累计充值未达到签到门槛，请在每日签到页查看。", "CHECKIN_RECHARGE_REQUIRED", nil)
	case errors.Is(err, checkin.ErrInvalid):
		response.BadRequest(c, "Invalid check-in parameters")
	case errors.Is(err, checkin.ErrIneligible):
		response.Forbidden(c, "Account not eligible for check-in")
	default:
		response.Error(c, http.StatusServiceUnavailable, "Check-in unavailable")
	}
}

func (h *CheckinHandler) Calendar(c *gin.Context) {
	uid, ok := rewardUser(c)
	if !ok {
		return
	}
	result, err := h.store.Calendar(c.Request.Context(), uid, c.Query("month"), time.Now())
	if err != nil {
		checkinError(c, err)
		return
	}
	response.Success(c, result)
}

func (h *CheckinHandler) Claim(c *gin.Context) {
	uid, ok := rewardUser(c)
	if ok {
		h.claim(c, uid, "")
	}
}

func (h *CheckinHandler) claim(c *gin.Context, uid int64, qq string) {
	result, userID, err := h.store.Claim(c.Request.Context(), uid, qq, time.Now())
	if err != nil {
		if qq != "" && errors.Is(err, checkin.ErrIneligible) {
			qqError(c, qqclub.ErrNotBound)
			return
		}
		checkinError(c, err)
		return
	}
	if result.Total > 0 {
		// A disconnected browser/bot must not leave stale billing data behind.
		ctx, cancel := context.WithTimeout(context.WithoutCancel(c.Request.Context()), 5*time.Second)
		defer cancel()
		if h.billing != nil {
			_ = h.billing.InvalidateUserBalance(ctx, userID)
		}
		if h.auth != nil {
			h.auth.InvalidateAuthCacheByUserID(ctx, userID)
		}
	}
	response.Success(c, result)
}

func (h *CheckinHandler) AdminReport(c *gin.Context) {
	c.Header("Cache-Control", "no-store")
	page, err := strconv.Atoi(c.DefaultQuery("page", "1"))
	if err != nil {
		checkinError(c, checkin.ErrInvalid)
		return
	}
	filter := checkin.ReportFilter{Date: c.Query("date"), User: c.Query("user")}
	result, err := h.store.Report(c.Request.Context(), page, filter, time.Now())
	if err != nil {
		checkinError(c, err)
		return
	}
	response.Success(c, result)
}

func (h *CheckinHandler) AdminSave(c *gin.Context) {
	c.Header("Cache-Control", "no-store")
	c.Request.Body = http.MaxBytesReader(c.Writer, c.Request.Body, 8192)
	// Require the complete rule set; a partial write must not erase budget limits.
	var input struct {
		Enabled    *bool               `json:"enabled" binding:"required"`
		Min        int                 `json:"min_cents" binding:"required"`
		Max        int                 `json:"max_cents" binding:"required"`
		Milestones []checkin.Milestone `json:"milestones" binding:"required"`
		Monthly    *int                `json:"monthly_cap_cents" binding:"required"`
		Daily      *int                `json:"daily_budget_cents" binding:"required"`
		Recharge   *int                `json:"min_recharge_cents" binding:"required"`
	}
	if c.ShouldBindJSON(&input) != nil {
		checkinError(c, checkin.ErrInvalid)
		return
	}
	settings := checkin.Settings{
		RewardRules: checkin.RewardRules{
			Enabled:          *input.Enabled,
			MinCents:         input.Min,
			MaxCents:         input.Max,
			Milestones:       input.Milestones,
			MonthlyCapCents:  *input.Monthly,
			MinRechargeCents: *input.Recharge,
		},
		DailyBudgetCents: *input.Daily,
	}
	if err := h.store.Save(c.Request.Context(), settings); err != nil {
		checkinError(c, err)
		return
	}
	response.Success(c, settings)
}
