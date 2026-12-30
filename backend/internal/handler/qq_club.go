package handler

import (
	"context"
	"crypto/hmac"
	"crypto/sha256"
	"encoding/hex"
	"encoding/json"
	"errors"
	"io"
	"net"
	"net/http"
	"regexp"
	"strconv"
	"strings"
	"time"

	"github.com/Wei-Shaw/sub2api/internal/config"
	"github.com/Wei-Shaw/sub2api/internal/pkg/response"
	"github.com/Wei-Shaw/sub2api/internal/qqclub"
	"github.com/Wei-Shaw/sub2api/internal/server/middleware"
	"github.com/Wei-Shaw/sub2api/internal/service"
	"github.com/gin-gonic/gin"
)

type qqAffiliate interface {
	IsEnabled(context.Context) bool
	EnsureUserAffiliate(context.Context, int64) (*service.AffiliateSummary, error)
}

type QQClubHandler struct {
	checkin   *CheckinHandler
	members   qqclub.Store
	affiliate qqAffiliate
	secret    []byte
}

func NewQQClubHandler(members qqclub.Store, aff *service.AffiliateService, cfg *config.Config, checkin *CheckinHandler) *QQClubHandler {
	if cfg == nil || !cfg.QQClub.Enabled() {
		return nil
	}
	return &QQClubHandler{checkin: checkin, members: members, affiliate: aff, secret: []byte(cfg.QQClub.BotSecret)}
}

var (
	qqNumber      = regexp.MustCompile(`^[1-9][0-9]{4,11}$`)
	qqBindingCode = regexp.MustCompile(`^[A-Z2-7]{12}$`)
	qqPairingCode = regexp.MustCompile(`^[A-Z2-7]{4}(-[A-Z2-7]{4}){3}$`)
	qqPairingID   = regexp.MustCompile(`^[A-Z2-7]{24}$`)
	qqNonce       = regexp.MustCompile(`^[A-Za-z0-9_-]{22,80}$`)
)

func qqWebUser(c *gin.Context) (int64, bool) {
	c.Header("Cache-Control", "no-store")
	subject, ok := middleware.GetAuthSubjectFromContext(c)
	role, _ := middleware.GetUserRoleFromContext(c)
	if !ok || subject.UserID <= 0 || role != service.RoleUser {
		response.Forbidden(c, "QQ club is available to regular users only")
		return 0, false
	}
	return subject.UserID, true
}

func (h *QQClubHandler) Status(c *gin.Context) {
	uid, ok := qqWebUser(c)
	if !ok {
		return
	}
	status, err := h.members.Status(c.Request.Context(), uid, time.Now())
	if err != nil {
		qqError(c, err)
		return
	}
	response.Success(c, status)
}

func (h *QQClubHandler) StartPairing(c *gin.Context) {
	uid, ok := qqWebUser(c)
	if !ok {
		return
	}
	var input struct {
		Replace bool `json:"replace"`
	}
	c.Request.Body = http.MaxBytesReader(c.Writer, c.Request.Body, 1024)
	if c.ShouldBindJSON(&input) != nil || h.members.BotID == "" {
		qqError(c, qqclub.ErrCode)
		return
	}
	p, err := h.members.StartPairing(c.Request.Context(), uid, input.Replace, time.Now())
	if err != nil {
		qqError(c, err)
		return
	}
	response.Success(c, p)
}

func (h *QQClubHandler) CancelPairing(c *gin.Context) {
	uid, ok := qqWebUser(c)
	if !ok {
		return
	}
	var input struct {
		ID string `json:"id"`
	}
	c.Request.Body = http.MaxBytesReader(c.Writer, c.Request.Body, 1024)
	if c.ShouldBindJSON(&input) != nil || !qqPairingID.MatchString(input.ID) {
		qqError(c, qqclub.ErrCode)
		return
	}
	if err := h.members.CancelPairing(c.Request.Context(), uid, input.ID); err != nil {
		qqError(c, err)
		return
	}
	response.Success(c, gin.H{"ok": true})
}

func (h *QQClubHandler) Bind(c *gin.Context) {
	uid, ok := qqWebUser(c)
	if !ok {
		return
	}
	var input struct {
		QQ      string `json:"qq"`
		Code    string `json:"code"`
		Replace bool   `json:"replace"`
	}
	c.Request.Body = http.MaxBytesReader(c.Writer, c.Request.Body, 1024)
	if c.ShouldBindJSON(&input) != nil || !qqNumber.MatchString(input.QQ) || !qqBindingCode.MatchString(input.Code) {
		qqError(c, qqclub.ErrCode)
		return
	}
	if err := h.members.BindVerified(c.Request.Context(), uid, input.QQ, input.Code, input.Replace); err != nil {
		qqError(c, err)
		return
	}
	response.Success(c, gin.H{"bound": true})
}

func (h *QQClubHandler) Unbind(c *gin.Context) {
	uid, ok := qqWebUser(c)
	if !ok {
		return
	}
	if err := h.members.Unbind(c.Request.Context(), uid); err != nil {
		qqError(c, err)
		return
	}
	response.Success(c, gin.H{"bound": false})
}

type qqBotRequest struct {
	Subject string `json:"provider_subject"`
	Group   string `json:"group_id"`
	Bot     string `json:"bot_id"`
	Code    string `json:"code"`
}

// Verify the Sub2 adapter's signed envelope before consulting any account. Only a
// direct local connection is accepted. Header identity must match the signed body.
func (h *QQClubHandler) sender(c *gin.Context) (*qqBotRequest, bool) {
	r := c.Request
	host, _, err := net.SplitHostPort(r.RemoteAddr)
	if err != nil || !net.ParseIP(host).IsLoopback() || r.URL.RawQuery != "" || r.URL.Path != c.FullPath() {
		return nil, false
	}
	ts := r.Header.Get("X-Sub2-Bot-Timestamp")
	nonce := r.Header.Get("X-Sub2-Bot-Nonce")
	stamp, err := strconv.ParseInt(ts, 10, 64)
	now := time.Now().Unix()
	if err != nil || stamp < now-60 || stamp > now+60 || !qqNonce.MatchString(nonce) {
		return nil, false
	}
	signature, err := hex.DecodeString(r.Header.Get("X-Sub2-Bot-Signature"))
	if err != nil || len(signature) != sha256.Size {
		return nil, false
	}
	raw, err := io.ReadAll(http.MaxBytesReader(c.Writer, r.Body, 1024))
	if err != nil {
		return nil, false
	}
	mac := hmac.New(sha256.New, h.secret)
	_, _ = mac.Write([]byte(strings.Join([]string{ts, nonce, r.Method, r.URL.Path, ""}, "\n")))
	_, _ = mac.Write(raw)
	if !hmac.Equal(mac.Sum(nil), signature) {
		return nil, false
	}
	var data qqBotRequest
	if json.Unmarshal(raw, &data) != nil || !qqNumber.MatchString(data.Subject) || data.Group != h.members.GroupID ||
		r.Header.Get("X-Sub2-Provider-Subject") != data.Subject || r.Header.Get("X-Sub2-Group-Id") != data.Group {
		return nil, false
	}
	admitted, err := h.members.Admit(r.Context(), nonce)
	return &data, err == nil && admitted
}

func (h *QQClubHandler) Bot(action string) gin.HandlerFunc {
	return func(c *gin.Context) {
		c.Header("Cache-Control", "no-store")
		request, ok := h.sender(c)
		if !ok {
			response.Unauthorized(c, "Invalid bot request")
			return
		}
		ctx := c.Request.Context()
		qq := request.Subject
		// The independent launcher verifies the private route and its own bot
		// identity before showing a QR. No account lookup or reward operation.
		if action == "status" && request.Bot != "" {
			if request.Bot != h.members.BotID || qq != request.Bot {
				response.Unauthorized(c, "Invalid bot request")
				return
			}
			response.Success(c, gin.H{"ready": true})
			return
		}
		if action == "pair" {
			if request.Bot == "" || request.Bot != h.members.BotID || !qqPairingCode.MatchString(request.Code) {
				qqError(c, qqclub.ErrCode)
				return
			}
			if err := h.members.CompletePairing(ctx, qq, request.Code, time.Now()); err != nil {
				qqError(c, err)
				return
			}
			response.Success(c, gin.H{"bound": true})
			return
		}
		if action == "challenge" {
			code, err := h.members.Issue(ctx, qq)
			if err != nil {
				qqError(c, err)
				return
			}
			response.Success(c, gin.H{"code": code})
			return
		}
		if action == "balance" {
			balance, err := h.members.Balance(ctx, qq)
			if err != nil {
				qqError(c, err)
				return
			}
			response.Success(c, gin.H{"balance": balance})
			return
		}
		if action == "checkin" {
			h.checkin.claim(c, 0, qq)
			return
		}
		uid, err := h.members.Member(ctx, qq)
		if action == "status" && (err == nil || errors.Is(err, qqclub.ErrNotBound)) {
			response.Success(c, gin.H{"bound": err == nil})
			return
		}
		if err != nil {
			qqError(c, err)
			return
		}
		switch action {
		case "affiliate":
			if !h.affiliate.IsEnabled(ctx) {
				response.ErrorWithDetails(c, 403, "Invitations disabled", "QQ_INVITES_DISABLED", nil)
				return
			}
			detail, err := h.affiliate.EnsureUserAffiliate(ctx, uid)
			if err != nil || detail == nil {
				response.Error(c, 503, "Invitation service unavailable")
				return
			}
			response.Success(c, gin.H{"invited_count": detail.AffCount, "aff_code": detail.AffCode, "available_quota": detail.AffQuota, "history_quota": detail.AffHistoryQuota})
		default:
			response.NotFound(c, "Unknown command")
		}
	}
}

func qqError(c *gin.Context, err error) {
	switch {
	case errors.Is(err, qqclub.ErrCode):
		response.ErrorWithDetails(c, 400, "Binding code invalid or expired", "QQ_CODE_INVALID", nil)
	case errors.Is(err, qqclub.ErrBound):
		response.ErrorWithDetails(c, 409, "Already linked", "QQ_ALREADY_BOUND", nil)
	case errors.Is(err, qqclub.ErrNotBound):
		response.ErrorWithDetails(c, 404, "No active binding", "QQ_NOT_BOUND", nil)
	case errors.Is(err, qqclub.ErrWait):
		response.ErrorWithDetails(c, 429, "Please wait before requesting a new code", "QQ_WAIT", nil)
	default:
		response.Error(c, 503, "QQ club unavailable")
	}
}
