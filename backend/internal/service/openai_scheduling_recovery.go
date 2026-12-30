package service

import (
	"context"
	"strconv"
)

// The repository owns this marker. Only an actual transition from scheduled
// to stopped due to an authentication failure can start a recovery.
const OpenAIAuthRecoveryExtraKey = "openai_auth_recovery"
const IntelligenceRecoveryReason = " 自动重登后已确认付费套餐，智力测试通过，已恢复调度。"

type openAIAuthPauseWriter interface {
	SetOpenAIAuthError(ctx context.Context, id, expectedVersion int64, message string) error
}

func (a *Account) supportsAuthRecovery() bool {
	return a.SupportsIntelligenceScheduling() && a.IsOpenAIOAuth() && !a.IsOpenAIPersonalAccessToken()
}

func setAccountCredentialError(ctx context.Context, repo AccountRepository, account *Account, message string, requiresRelogin bool) error {
	if requiresRelogin && account.supportsAuthRecovery() {
		if writer, ok := repo.(openAIAuthPauseWriter); ok {
			return writer.SetOpenAIAuthError(ctx, account.ID, account.GetCredentialAsInt64("_token_version"), message)
		}
	}
	return repo.SetError(ctx, account.ID, message)
}

// Use only the plan returned by this authorization. Old account data and
// worker-supplied metadata must never be able to request a recovery.
func prepareOpenAIAuthRecovery(account *Account, extra map[string]any, plan string, taskID, version int64) {
	delete(extra, OpenAIAuthRecoveryExtraKey)
	if !account.supportsAuthRecovery() || account.Status != StatusError || account.Schedulable ||
		account.Extra[OpenAIAuthRecoveryExtraKey] != "paused" || taskID <= 0 || version <= 0 {
		return
	}
	// Known paid SKUs only. In particular, unknown and free_workspace are not paid.
	switch normalizeOpenAIOAuthPlanType(plan) {
	case "go", "plus", "pro", "prolite", "promax", "chatgptplus", "chatgptpro",
		"team", "business", "selfservebusinessprolite", "selfservebusinessusagebased",
		"enterprise", "ent26", "enterprisecbpusagebased", "enterprisecbpautomation",
		"edu", "eduplus", "edupro", "education":
		extra[OpenAIAuthRecoveryExtraKey] = map[string]any{
			"task_id":       strconv.FormatInt(taskID, 10),
			"token_version": version,
			"plan_type":     plan,
		}
	}
}
