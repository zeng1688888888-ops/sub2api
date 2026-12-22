package service

import (
	"context"
	"encoding/base32"
	"net/url"
	"strings"

	infraerrors "github.com/Wei-Shaw/sub2api/internal/pkg/errors"
)

// OpenAITOTPExport is returned only by the administrator's explicit secret export.
// State describes local storage; exporting does not verify or change an upstream factor.
type OpenAITOTPExport struct {
	Email      string `json:"email"`
	Password   string `json:"password,omitempty"`
	Secret     string `json:"secret"`
	OTPAuthURI string `json:"otpauth_uri"`
	State      string `json:"state"`
	Source     string `json:"source"`
}

func (s *OpenAIOAuthReauthService) ExportTOTP(ctx context.Context, id int64, source string, includePassword bool) (*OpenAITOTPExport, error) {
	if source != "current" {
		return nil, infraerrors.BadRequest("TOTP_EXPORT_INVALID", "Only the currently saved TOTP can be exported")
	}
	if s == nil || s.repo == nil || s.accounts == nil || s.encryptor == nil {
		return nil, infraerrors.ServiceUnavailable("TOTP_EXPORT_UNAVAILABLE", "Saved TOTP export is unavailable")
	}
	if err := s.ensureDurableEncryption(); err != nil {
		return nil, err
	}
	account, err := s.accountFor(ctx, id)
	if err != nil {
		return nil, err
	}
	cfg, err := s.repo.GetConfig(ctx, id)
	if err != nil {
		return nil, infraerrors.InternalServer("TOTP_CONFIG_READ_FAILED", "Could not read saved login configuration")
	}
	if cfg == nil || cfg.CredentialMode != OpenAIOAuthReauthModePasswordTOTP || cfg.TOTPSecretCiphertext == "" {
		return nil, infraerrors.BadRequest("TOTP_CONFIG_REQUIRED", "Save the account TOTP secret before exporting it")
	}
	email := strings.TrimSpace(account.GetCredential("email"))
	if email == "" {
		email, _ = account.Extra["email"].(string)
	}
	if email == "" {
		email, _ = account.Extra["email_address"].(string)
	}
	if strings.TrimSpace(email) == "" || !strings.EqualFold(strings.TrimSpace(email), strings.TrimSpace(cfg.LoginEmail)) {
		return nil, infraerrors.BadRequest("TOTP_IDENTITY_MISMATCH", "Saved login email must match the account email")
	}
	binding, err := s.decryptTOTP(cfg.TOTPSecretCiphertext)
	if err != nil {
		return nil, err
	}
	secret := strings.TrimRight(strings.ToUpper(strings.Join(strings.Fields(binding.Secret), "")), "=")
	if len(secret) < 16 || len(secret) > 128 {
		return nil, infraerrors.BadRequest("TOTP_SECRET_INVALID", "Saved TOTP secret is invalid")
	}
	if _, err := base32.StdEncoding.WithPadding(base32.NoPadding).DecodeString(secret); err != nil {
		return nil, infraerrors.BadRequest("TOTP_SECRET_INVALID", "Saved TOTP secret is invalid")
	}
	result := &OpenAITOTPExport{Email: strings.TrimSpace(cfg.LoginEmail), Secret: secret, State: "saved", Source: "current"}
	query := url.Values{"secret": {secret}, "issuer": {"OpenAI"}, "algorithm": {"SHA1"}, "digits": {"6"}, "period": {"30"}}
	result.OTPAuthURI = "otpauth://totp/" + url.PathEscape("OpenAI:"+result.Email) + "?" + query.Encode()
	if includePassword {
		result.Password, err = s.decryptReauthSecret(cfg.PasswordCiphertext, "Saved account password cannot be decrypted")
		if err != nil {
			return nil, err
		}
		if result.Password == "" {
			return nil, infraerrors.BadRequest("TOTP_PASSWORD_REQUIRED", "No saved account password is available for export")
		}
	}
	return result, nil
}
