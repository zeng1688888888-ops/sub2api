package service

import (
	"context"
	"encoding/json"
	"errors"
	"net/url"
	"testing"

	"github.com/stretchr/testify/require"
)

func savedTOTPExportFixture() (*OpenAIOAuthReauthService, *reauthTestAccountReader, *reauthTestRepo) {
	svc, reader, repo, _, _, _ := newReauthTestService("acct-1")
	repo.config = &OpenAIOAuthReauthStoredConfig{
		AccountID: 42, LoginEmail: "user@example.com", CredentialMode: OpenAIOAuthReauthModePasswordTOTP,
		PasswordCiphertext: "encrypted:synthetic-password", TOTPSecretCiphertext: "encrypted:JBSWY3DPEHPK3PXP",
	}
	return svc, reader, repo
}

func TestExportTOTPCurrentDoesNotRequireWorkerOrWriteCredentials(t *testing.T) {
	svc, _, repo := savedTOTPExportFixture()
	svc.workerToken, svc.oauth, svc.credentialUpdater = "", nil, nil
	before := *repo.config
	out, err := svc.ExportTOTP(context.Background(), 42, "current", false)
	require.NoError(t, err)
	require.Equal(t, "JBSWY3DPEHPK3PXP", out.Secret)
	require.Equal(t, "user@example.com", out.Email)
	require.Equal(t, "saved", out.State)
	require.Equal(t, "current", out.Source)
	encoded, err := json.Marshal(out)
	require.NoError(t, err)
	require.NotContains(t, string(encoded), "password")
	uri, err := url.Parse(out.OTPAuthURI)
	require.NoError(t, err)
	require.Equal(t, "otpauth", uri.Scheme)
	require.Equal(t, "totp", uri.Host)
	require.Equal(t, out.Secret, uri.Query().Get("secret"))
	require.Equal(t, "6", uri.Query().Get("digits"))
	require.Equal(t, "30", uri.Query().Get("period"))
	require.Equal(t, before, *repo.config)
	require.Zero(t, repo.createCalls)
	require.Nil(t, repo.task)
}

func TestExportTOTPSavedBindingAndOptionalPassword(t *testing.T) {
	svc, _, repo := savedTOTPExportFixture()
	repo.config.TOTPSecretCiphertext = `encrypted:{"v":1,"secret":"jbsw y3dp ehpk 3pxp","factor_id":"synthetic_factor"}`
	out, err := svc.ExportTOTP(context.Background(), 42, "current", true)
	require.NoError(t, err)
	require.Equal(t, "JBSWY3DPEHPK3PXP", out.Secret)
	require.Equal(t, "synthetic-password", out.Password)
	repo.config.PasswordCiphertext = "invalid-password-ciphertext"
	_, err = svc.ExportTOTP(context.Background(), 42, "current", false)
	require.NoError(t, err, "unrequested passwords must not be decrypted")
	out, err = svc.ExportTOTP(context.Background(), 42, "current", true)
	require.Error(t, err)
	require.Nil(t, out, "errors must not return a partial secret export")
	require.NotContains(t, err.Error(), "invalid-password-ciphertext")
}

func TestExportTOTPRejectsUnavailableOrMismatchedSecrets(t *testing.T) {
	for _, tc := range []struct {
		name   string
		change func(*OpenAIOAuthReauthService, *reauthTestAccountReader, *reauthTestRepo)
	}{
		{"missing config", func(_ *OpenAIOAuthReauthService, _ *reauthTestAccountReader, r *reauthTestRepo) { r.config = nil }},
		{"identity mismatch", func(_ *OpenAIOAuthReauthService, a *reauthTestAccountReader, _ *reauthTestRepo) {
			a.account.Credentials["email"] = "other@example.test"
		}},
		{"invalid secret", func(_ *OpenAIOAuthReauthService, _ *reauthTestAccountReader, r *reauthTestRepo) {
			r.config.TOTPSecretCiphertext = "encrypted:synthetic!invalid"
		}},
		{"invalid binding", func(_ *OpenAIOAuthReauthService, _ *reauthTestAccountReader, r *reauthTestRepo) {
			r.config.TOTPSecretCiphertext = `encrypted:{"v":99,"secret":"JBSWY3DPEHPK3PXP"}`
		}},
		{"missing key", func(s *OpenAIOAuthReauthService, _ *reauthTestAccountReader, _ *reauthTestRepo) {
			s.encryptionKeyConfigured = false
		}},
		{"missing account", func(_ *OpenAIOAuthReauthService, a *reauthTestAccountReader, _ *reauthTestRepo) { a.account = nil }},
		{"other platform", func(_ *OpenAIOAuthReauthService, a *reauthTestAccountReader, _ *reauthTestRepo) {
			a.account.Platform = PlatformAnthropic
		}},
	} {
		t.Run(tc.name, func(t *testing.T) {
			svc, account, repo := savedTOTPExportFixture()
			tc.change(svc, account, repo)
			out, err := svc.ExportTOTP(context.Background(), 42, "current", false)
			require.Error(t, err)
			require.Nil(t, out)
			require.NotContains(t, err.Error(), "JBSWY3DPEHPK3PXP")
			require.NotContains(t, err.Error(), "synthetic-password")
		})
	}
	for _, source := range []string{"", "candidate", "previous", "unexpected"} {
		svc, _, _ := savedTOTPExportFixture()
		out, err := svc.ExportTOTP(context.Background(), 42, source, false)
		require.Error(t, err)
		require.Nil(t, out)
	}
}

type failingTOTPExportRepository struct{ *reauthTestRepo }

func (failingTOTPExportRepository) GetConfig(context.Context, int64) (*OpenAIOAuthReauthStoredConfig, error) {
	return nil, errors.New("synthetic-sensitive-database-detail")
}

func TestExportTOTPStorageErrorsAreSafe(t *testing.T) {
	svc, _, repo := savedTOTPExportFixture()
	svc.repo = failingTOTPExportRepository{repo}
	out, err := svc.ExportTOTP(context.Background(), 42, "current", false)
	require.Error(t, err)
	require.Nil(t, out)
	require.NotContains(t, err.Error(), "synthetic-sensitive-database-detail")
}
