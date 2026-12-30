package service

import (
	"context"
	"testing"

	"github.com/stretchr/testify/require"
)

func TestOpenAIAuthRecoveryNeedsFreshPaidPlan(t *testing.T) {
	a := &Account{Platform: PlatformOpenAI, Type: AccountTypeOAuth, Status: StatusError,
		Credentials: map[string]any{"plan_type": "plus"}, Extra: map[string]any{OpenAIAuthRecoveryExtraKey: "paused"}}
	for _, plan := range []string{"", " Free ", "FREE_WORKSPACE", "unknown", "abnormal", "unrecognized", "plus_trial"} {
		extra := map[string]any{OpenAIAuthRecoveryExtraKey: "untrusted", "keep": true}
		prepareOpenAIAuthRecovery(a, extra, plan, 7, 42)
		require.Equal(t, map[string]any{"keep": true}, extra, "must not fall back to stored Plus: %q", plan)
	}
	for _, plan := range []string{"go", " Plus ", "Pro", "Pro_Max", "team", "business", "enterprise", "edu_plus", "self_serve_business_prolite"} {
		extra := map[string]any{}
		prepareOpenAIAuthRecovery(a, extra, plan, 7, 42)
		require.Equal(t, map[string]any{"task_id": "7", "token_version": int64(42), "plan_type": plan}, extra[OpenAIAuthRecoveryExtraKey])
		require.False(t, a.Schedulable)
	}
	for _, status := range []string{StatusActive, "disabled"} {
		a.Status = status
		extra := map[string]any{}
		prepareOpenAIAuthRecovery(a, extra, "plus", 7, 42)
		require.Empty(t, extra)
	}
	a.Status = StatusError
	a.Extra = nil
	extra := map[string]any{}
	prepareOpenAIAuthRecovery(a, extra, "plus", 7, 42)
	require.Empty(t, extra, "historical or manually paused accounts have no recovery marker")
}

type authRecoveryRepo struct {
	AccountRepository
	ordinary, auth int
}

func (r *authRecoveryRepo) SetError(context.Context, int64, string) error {
	r.ordinary++
	return nil
}

func (r *authRecoveryRepo) SetOpenAIAuthError(context.Context, int64, int64, string) error {
	r.auth++
	return nil
}

func TestOpenAIAuthRecoveryScope(t *testing.T) {
	parent := int64(1)
	for name, account := range map[string]*Account{
		"oauth":       {Platform: PlatformOpenAI, Type: AccountTypeOAuth},
		"other":       {Platform: PlatformAnthropic, Type: AccountTypeOAuth},
		"grok":        {Platform: PlatformGrok, Type: AccountTypeOAuth},
		"key":         {Platform: PlatformOpenAI, Type: AccountTypeAPIKey},
		"setup-token": {Platform: PlatformOpenAI, Type: AccountTypeSetupToken},
		"shadow":      {Platform: PlatformOpenAI, Type: AccountTypeOAuth, ParentAccountID: &parent},
		"synthetic":   {Platform: PlatformOpenAI, Type: AccountTypeOAuth, Extra: map[string]any{"synthetic_ui_test": true}},
		"agent":       {Platform: PlatformOpenAI, Type: AccountTypeOAuth, Credentials: map[string]any{"auth_mode": OpenAIAuthModeAgentIdentity}},
		"personal":    {Platform: PlatformOpenAI, Type: AccountTypeOAuth, Credentials: map[string]any{"openai_auth_mode": "personal_access_token"}},
	} {
		t.Run(name, func(t *testing.T) {
			repo := &authRecoveryRepo{}
			require.NoError(t, setAccountCredentialError(context.Background(), repo, account, "ordinary", false))
			require.Equal(t, 1, repo.ordinary)
			require.NoError(t, setAccountCredentialError(context.Background(), repo, account, "rejected", true))
			require.Equal(t, name == "oauth", repo.auth == 1)
			require.Equal(t, 2, repo.auth+repo.ordinary)
		})
	}
}
