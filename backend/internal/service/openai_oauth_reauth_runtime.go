package service

import (
	"crypto/subtle"
	"encoding/json"
	"github.com/Wei-Shaw/sub2api/internal/config"
	infraerrors "github.com/Wei-Shaw/sub2api/internal/pkg/errors"
	"os"
	"strings"
	"time"
)

type OpenAIReauthWorkerStatus struct {
	Mode   string `json:"mode"`
	State  string `json:"state"`
	Reason string `json:"reason,omitempty"`
}

func (s *OpenAIOAuthReauthService) configureWorker(_ *config.Config, _ BuildInfo) {
	s.workerToken = strings.TrimSpace(os.Getenv("OPENAI_REAUTH_WORKER_TOKEN"))
}
func (s *OpenAIOAuthReauthService) WorkerAuthentication(provided string) (configured, valid bool) {
	token := strings.TrimSpace(os.Getenv("OPENAI_REAUTH_WORKER_TOKEN"))
	if s != nil && s.workerToken != "" {
		token = s.workerToken
	}
	configured = len(token) >= 32
	return configured, configured && provided != "" && subtle.ConstantTimeCompare([]byte(provided), []byte(token)) == 1
}
func (s *OpenAIOAuthReauthService) WorkerStatus() OpenAIReauthWorkerStatus {
	configured, _ := s.WorkerAuthentication("")
	if !configured {
		return OpenAIReauthWorkerStatus{"external", "unavailable", "external_not_configured"}
	}
	if s == nil || s.workerLastSeen.Load() == 0 || time.Since(time.Unix(0, s.workerLastSeen.Load())) > 2*time.Minute {
		return OpenAIReauthWorkerStatus{"external", "unavailable", "external_offline"}
	}
	return OpenAIReauthWorkerStatus{"external", "running", ""}
}
func (s *OpenAIOAuthReauthService) EnsureWorker() {}
func (s *OpenAIOAuthReauthService) MarkWorkerSeen() {
	if s != nil {
		s.workerLastSeen.Store(time.Now().UnixNano())
	}
}
func (s *OpenAIOAuthReauthService) stopWorker() {}
func (s *OpenAIOAuthReauthService) checkWorkerMode(mode string) error {
	if mode != OpenAIOAuthReauthModePasswordTOTP {
		return infraerrors.BadRequest("OPENAI_REAUTH_MODE_UNAVAILABLE", "Only password/TOTP login is supported")
	}
	configured, _ := s.WorkerAuthentication("")
	if !configured {
		return infraerrors.ServiceUnavailable("OPENAI_REAUTH_WORKER_UNAVAILABLE", "Configure the credential worker before creating a re-login task")
	}
	return nil
}

type openAITOTPBinding struct {
	Version             int    `json:"v"`
	Secret              string `json:"secret"`
	FactorID            string `json:"factor_id,omitempty"`
	EnrollmentSessionID string `json:"enrollment_session_id,omitempty"`
	RecoveryTaskID      int64  `json:"recovery_task_id,omitempty"`
}

func validTOTPFactorID(id string) bool {
	if len(id) < 1 || len(id) > 256 {
		return false
	}
	for _, c := range id {
		if (c >= 'a' && c <= 'z') || (c >= 'A' && c <= 'Z') || (c >= '0' && c <= '9') || c == '_' || c == '-' {
			continue
		}
		return false
	}
	return true
}

func (s *OpenAIOAuthReauthService) decryptTOTP(ciphertext string) (openAITOTPBinding, error) {
	raw, err := s.decryptReauthSecret(ciphertext, "TOTP secret cannot be decrypted")
	if err != nil {
		return openAITOTPBinding{}, err
	}
	binding := openAITOTPBinding{Secret: raw}
	if strings.HasPrefix(strings.TrimSpace(raw), "{") {
		if json.Unmarshal([]byte(raw), &binding) != nil || binding.Version != 1 || binding.Secret == "" || (binding.FactorID != "" && !validTOTPFactorID(binding.FactorID)) {
			return openAITOTPBinding{}, infraerrors.BadRequest("TOTP_BINDING_INVALID", "Invalid saved TOTP binding")
		}
	}
	return binding, nil
}
func reauthTaskProfile(task *OpenAIOAuthReauthTaskRecord) string {
	if task.OAuthProfile == "" {
		return "codex"
	}
	return task.OAuthProfile
}
