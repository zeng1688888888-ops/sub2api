package service

import (
	"context"
	"encoding/json"
	infraerrors "github.com/Wei-Shaw/sub2api/internal/pkg/errors"
	"github.com/stretchr/testify/require"
	"net/http"
	"testing"
)

func TestOpenAIOAuthReauthAdminStatusRedactsPasswordSecretsButWorkerClaimReceivesThem(t *testing.T) {
	svc, _, _, _, _, _ := newReauthTestService("acct-1")
	ctx := context.Background()
	_, err := svc.SaveCredentialConfig(ctx, 42, OpenAIOAuthReauthConfigInput{
		LoginEmail: "user@example.com", CredentialMode: OpenAIOAuthReauthModePasswordTOTP,
		Password: " password-secret ", TOTPSecret: "totp-secret",
	})
	require.NoError(t, err)

	status, err := svc.GetStatus(ctx, 42)
	require.NoError(t, err)
	encoded, err := json.Marshal(status)
	require.NoError(t, err)
	require.NotContains(t, string(encoded), "password-secret")
	require.NotContains(t, string(encoded), "totp-secret")
	require.True(t, status.Config.PasswordConfigured)
	require.True(t, status.Config.TOTPConfigured)

	_, err = svc.CreateTask(ctx, 42)
	require.NoError(t, err)
	claim, err := svc.ClaimTask(ctx, "worker-a")
	require.NoError(t, err)
	require.Equal(t, " password-secret ", claim.Password)
	require.Equal(t, "totp-secret", claim.TOTPSecret)
	require.Empty(t, claim.OTPURL)
	require.Empty(t, claim.AuthURL)
}

func TestOpenAIOAuthReauthDirectCredentialsApplyWithIdentityAndCASChecks(t *testing.T) {
	t.Run("success", func(t *testing.T) {
		svc, _, repo, updater, _, runtimeBlocker := newReauthTestService("acct-1")
		ctx := context.Background()
		savePasswordReauthConfig(t, svc)
		_, err := svc.CreateTask(ctx, 42)
		require.NoError(t, err)
		claim, err := svc.ClaimTask(ctx, "worker-a")
		require.NoError(t, err)

		task, err := svc.SubmitCredentials(ctx, claim.TaskID, "worker-a", directReauthCredentials("acct-1", "user-1", "user@example.com"), nil)
		require.NoError(t, err)
		require.Equal(t, OpenAIOAuthReauthStatusSucceeded, task.Status)
		require.True(t, updater.applied)
		require.Equal(t, "new-access", updater.credentials["access_token"])
		require.Equal(t, 0, repo.markSucceeded)
		require.Equal(t, int64(42), runtimeBlocker.clearedAccountID)
	})

	t.Run("credential snapshot changed", func(t *testing.T) {
		svc, reader, repo, updater, _, _ := newReauthTestService("acct-1")
		ctx := context.Background()
		savePasswordReauthConfig(t, svc)
		_, err := svc.CreateTask(ctx, 42)
		require.NoError(t, err)
		claim, err := svc.ClaimTask(ctx, "worker-a")
		require.NoError(t, err)
		reader.account.Credentials["access_token"] = "concurrent-update"

		_, err = svc.SubmitCredentials(ctx, claim.TaskID, "worker-a", directReauthCredentials("acct-1", "user-1", "user@example.com"), nil)
		require.Error(t, err)
		require.Equal(t, OpenAIOAuthReauthStatusFailed, repo.task.Status)
		require.False(t, updater.applied)
	})

	t.Run("identity mismatch", func(t *testing.T) {
		svc, _, repo, updater, _, _ := newReauthTestService("acct-1")
		ctx := context.Background()
		savePasswordReauthConfig(t, svc)
		_, err := svc.CreateTask(ctx, 42)
		require.NoError(t, err)
		claim, err := svc.ClaimTask(ctx, "worker-a")
		require.NoError(t, err)

		_, err = svc.SubmitCredentials(ctx, claim.TaskID, "worker-a", directReauthCredentials("other-account", "user-1", "user@example.com"), nil)
		require.Error(t, err)
		require.Equal(t, http.StatusConflict, infraerrors.Code(err))
		require.Equal(t, OpenAIOAuthReauthStatusFailed, repo.task.Status)
		require.False(t, updater.applied)
	})

	t.Run("email mode rejects direct credentials", func(t *testing.T) {
		svc, _, repo, updater, _, _ := newReauthTestService("acct-1")
		ctx := context.Background()
		config := reauthEmailConfig(42, "user@example.com", "encrypted:https://mail.example.com/code")
		config.CredentialMode = OpenAIOAuthReauthModeEmailOTPURL
		config.PasswordCiphertext = ""
		config.TOTPSecretCiphertext = ""
		require.NoError(t, repo.UpsertConfig(ctx, config))
		_, err := svc.CreateTask(ctx, 42)
		require.Error(t, err)
		require.Equal(t, "OPENAI_REAUTH_MODE_UNAVAILABLE", infraerrors.Reason(err))
		require.Nil(t, repo.task)
		require.False(t, updater.applied)
	})
}

func TestOpenAIOAuthReauthWorkerCannotSetBackendOwnedStage(t *testing.T) {
	svc, _, repo, _, _, _ := newReauthTestService("acct-1")
	ctx := context.Background()
	require.NoError(t, repo.UpsertConfig(ctx, reauthEmailConfig(42, "user@example.com", "encrypted:https://mail.example.com/code")))
	_, err := svc.CreateTask(ctx, 42)
	require.NoError(t, err)
	_, err = svc.ClaimTask(ctx, "worker-a")
	require.NoError(t, err)

	err = svc.UpdateStage(ctx, repo.task.ID, "worker-a", OpenAIOAuthReauthStageSucceeded)
	require.Error(t, err)
	require.Equal(t, http.StatusBadRequest, infraerrors.Code(err))
	require.Equal(t, OpenAIOAuthReauthStageStarting, repo.task.Stage)
}

func TestOpenAIOAuthReauthRequiresFixedEncryptionKey(t *testing.T) {
	svc, _, repo, _, _, _ := newReauthTestService("acct-1")
	svc.encryptionKeyConfigured = false
	ctx := context.Background()

	_, err := svc.SaveConfig(ctx, 42, "user@example.com", "https://mail.example.com/code")
	require.Error(t, err)
	require.Equal(t, "OPENAI_REAUTH_ENCRYPTION_KEY_REQUIRED", infraerrors.Reason(err))

	require.NoError(t, repo.UpsertConfig(ctx, reauthEmailConfig(42, "user@example.com", "encrypted:https://mail.example.com/code")))
	_, err = svc.CreateTask(ctx, 42)
	require.Error(t, err)
	require.Equal(t, "OPENAI_REAUTH_ENCRYPTION_KEY_REQUIRED", infraerrors.Reason(err))
}

func TestOpenAIOAuthReauthRejectsOAuthModesWithoutRefreshTokens(t *testing.T) {
	for _, tt := range []struct {
		name     string
		authMode string
	}{
		{name: "personal access token", authMode: OpenAIAuthModePersonalAccessToken},
		{name: "agent identity", authMode: OpenAIAuthModeAgentIdentity},
	} {
		t.Run(tt.name, func(t *testing.T) {
			svc, reader, repo, _, _, _ := newReauthTestService("acct-1")
			reader.account.Credentials[openAIAuthModeCredentialKey] = tt.authMode

			_, err := svc.SaveConfig(context.Background(), 42, "user@example.com", "https://mail.example.com/code")
			require.Error(t, err)
			require.Equal(t, "OPENAI_REAUTH_ACCOUNT_INVALID", infraerrors.Reason(err))
			require.Nil(t, repo.config)

			_, err = svc.CreateTask(context.Background(), 42)
			require.Error(t, err)
			require.Equal(t, "OPENAI_REAUTH_ACCOUNT_INVALID", infraerrors.Reason(err))
			require.Nil(t, repo.task)
		})
	}
}
