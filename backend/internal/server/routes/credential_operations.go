package routes

import (
	"github.com/Wei-Shaw/sub2api/internal/handler"
	"github.com/gin-gonic/gin"
)

func registerCredentialOperationsRoutes(admin *gin.RouterGroup, h *handler.Handlers) {
	if h != nil && h.Admin != nil && h.Admin.OpenAIOAuthReauth != nil {
		admin.POST("/accounts/:id/totp-export", h.Admin.OpenAIOAuthReauth.ExportTOTP)
	}
	if h == nil || h.Admin == nil || h.Admin.OpenAIRelogin == nil || h.Admin.AccountTokenGuardV2 == nil {
		return
	}
	admin.GET("/account-ops/relogin/config", h.Admin.OpenAIRelogin.Config)
	admin.PUT("/account-ops/relogin/config", h.Admin.OpenAIRelogin.SaveConfig)
	admin.POST("/account-ops/relogin/two-fa-login", h.Admin.OpenAIRelogin.StartTwoFALogin)
	admin.GET("/account-ops/relogin/two-fa-login/:id", h.Admin.OpenAIRelogin.TwoFALogin)
	admin.DELETE("/account-ops/relogin/two-fa-login/:id", h.Admin.OpenAIRelogin.DeleteTwoFALogin)
	admin.GET("/account-ops/token-guard-v2/encryption", h.Admin.OpenAIRelogin.CredentialEncryption)
	admin.POST("/account-ops/token-guard-v2/encryption/initialize", h.Admin.OpenAIRelogin.InitializeCredentialEncryption)
	admin.GET("/account-ops/token-guard-v2/accounts", h.Admin.AccountTokenGuardV2.List)
	admin.PUT("/account-ops/token-guard-v2/rules", h.Admin.AccountTokenGuardV2.SaveRules)
	admin.PUT("/account-ops/token-guard-v2/runtime", h.Admin.AccountTokenGuardV2.SaveRuntime)
	admin.PATCH("/account-ops/token-guard-v2/accounts/:id/switches", h.Admin.AccountTokenGuardV2.UpdateSwitches)
	admin.POST("/account-ops/token-guard-v2/accounts", h.Admin.AccountTokenGuardV2.Create)
	admin.PUT("/account-ops/token-guard-v2/accounts/:id", h.Admin.AccountTokenGuardV2.Update)
	admin.DELETE("/account-ops/token-guard-v2/accounts/:id", h.Admin.AccountTokenGuardV2.Delete)
	admin.POST("/account-ops/token-guard-v2/accounts/:id/probe", h.Admin.AccountTokenGuardV2.Probe)
	admin.POST("/account-ops/token-guard-v2/accounts/:id/relogin", h.Admin.AccountTokenGuardV2.Relogin)
	admin.POST("/account-ops/token-guard-v2/accounts/:id/resume-relogin-budget", h.Admin.AccountTokenGuardV2.ResumeReloginBudget)

}
func registerOpenAIOAuthReauthWorkerRoutes(v1 *gin.RouterGroup, h *handler.Handlers) {
	if h == nil || h.Admin == nil || h.Admin.OpenAIOAuthReauth == nil {
		return
	}
	worker := v1.Group("/internal/openai-reauth")
	worker.Use(func(c *gin.Context) { c.Header("Cache-Control", "no-store"); c.Next() })
	worker.POST("/claim", h.Admin.OpenAIOAuthReauth.Claim)
	worker.POST("/runtime-settings", h.Admin.OpenAIOAuthReauth.RuntimeSettings)
	worker.POST("/:task_id/progress", h.Admin.OpenAIOAuthReauth.Progress)
	worker.POST("/:task_id/credentials", h.Admin.OpenAIOAuthReauth.Credentials)
	worker.POST("/:task_id/fail", h.Admin.OpenAIOAuthReauth.Fail)
}
