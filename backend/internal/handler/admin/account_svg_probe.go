package admin

import (
	"context"
	"fmt"
	"net/http"
	"strconv"
	"time"

	"github.com/Wei-Shaw/sub2api/internal/pkg/response"
	"github.com/Wei-Shaw/sub2api/internal/service"
	"github.com/gin-gonic/gin"
)

func (h *AccountHandler) GetSVGProbeSettings(c *gin.Context) {
	v, err := h.accountTestService.GetAccountSVGProbeSettings(c.Request.Context())
	if err != nil {
		response.ErrorFrom(c, err)
		return
	}
	response.Success(c, v)
}

func (h *AccountHandler) GetSVGProbeReasoningEfforts(c *gin.Context) {
	levels, err := service.AccountSVGProbeReasoningEfforts(c.Query("model"))
	if err != nil {
		response.ErrorFrom(c, err)
		return
	}
	response.Success(c, levels)
}

func (h *AccountHandler) SaveSVGProbeSettings(c *gin.Context) {
	c.Request.Body = http.MaxBytesReader(c.Writer, c.Request.Body, 512<<10)
	var v service.AccountSVGProbeSettings
	if err := c.ShouldBindJSON(&v); err != nil {
		response.BadRequest(c, "Invalid SVG probe settings")
		return
	}
	if err := h.accountTestService.SaveAccountSVGProbeSettings(c.Request.Context(), &v); err != nil {
		response.ErrorFrom(c, err)
		return
	}
	response.Success(c, v)
}
func (h *AccountHandler) SVGProbe(c *gin.Context) {
	id, err := strconv.ParseInt(c.Param("id"), 10, 64)
	if err != nil || id <= 0 {
		response.BadRequest(c, "Invalid account ID")
		return
	}
	ctx := c.Request.Context()
	var result *service.AccountSVGProbeResult
	if c.Query("keepalive") == "1" {
		result, err = runSVGProbeWithKeepalive(ctx, c.Writer, id, h.accountTestService.ProbeAccountSVG)
	} else {
		result, err = h.accountTestService.ProbeAccountSVG(ctx, id)
	}
	if err != nil {
		response.ErrorFrom(c, err)
		return
	}
	response.Success(c, result)
}

// A long manual probe would otherwise send no bytes until the entire animation
// was saved. JSON allows whitespace before the final response envelope.
func runSVGProbeWithKeepalive(ctx context.Context, w gin.ResponseWriter, id int64, probe func(context.Context, int64) (*service.AccountSVGProbeResult, error)) (*service.AccountSVGProbeResult, error) {
	ctx, cancel := context.WithCancel(ctx)
	w.Header().Set("Content-Type", "application/json; charset=utf-8")
	w.Header().Set("Cache-Control", "no-store, no-transform")
	w.Header().Set("X-Accel-Buffering", "no")
	done := make(chan struct{})
	go func() {
		defer close(done)
		ticker := time.NewTicker(10 * time.Second)
		defer ticker.Stop()
		for {
			select {
			case <-ctx.Done():
				return
			case <-ticker.C:
				if _, err := w.WriteString("\n"); err != nil {
					cancel()
					return
				}
				w.Flush()
			}
		}
	}()
	defer func() {
		cancel()
		<-done // Stop writing heartbeats before the handler writes the final envelope.
	}()
	return probe(ctx, id)
}

func (h *AccountHandler) SVGProbeImage(c *gin.Context) {
	id, err := strconv.ParseInt(c.Param("id"), 10, 64)
	if err != nil || id <= 0 {
		response.BadRequest(c, "Invalid account ID")
		return
	}
	data, mime, err := h.accountTestService.ReadAccountSVGProbe(c.Request.Context(), id, c.Param("result_id"))
	if err != nil {
		response.ErrorFrom(c, err)
		return
	}
	c.Header("Cache-Control", "private, no-store")
	c.Header("X-Content-Type-Options", "nosniff")
	c.Header("Content-Security-Policy", service.AccountProbeDocumentCSP+"; sandbox")
	extension := "svg"
	if mime == "text/html" {
		extension = "html"
	}
	c.Header("Content-Disposition", fmt.Sprintf("attachment; filename=account-%d-pelican-test.%s", id, extension))
	c.Data(http.StatusOK, mime, data)
}
