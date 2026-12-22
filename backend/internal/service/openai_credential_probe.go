package service

import (
	"context"
	"errors"

	infraerrors "github.com/Wei-Shaw/sub2api/internal/pkg/errors"
)

type openAICredentialProbeContextKey struct{}

func isFreshOpenAICredentialProbe(ctx context.Context) bool {
	fresh, _ := ctx.Value(openAICredentialProbeContextKey{}).(bool)
	return fresh
}

// FetchOpenAIModelsListFresh verifies an OAuth parent account against the native
// Codex endpoint without reading or updating the shared model-catalog cache.
func (s *OpenAIGatewayService) FetchOpenAIModelsListFresh(ctx context.Context, account *Account) (*OpenAIModelsResponse, error) {
	if err := ctx.Err(); err != nil {
		return nil, err
	}
	if s == nil || account == nil || !account.IsOpenAIOAuth() || account.IsCredentialShadow() || account.IsOpenAIPersonalAccessToken() || account.IsOpenAIAgentIdentity() {
		return nil, infraerrors.BadRequest("OPENAI_CREDENTIAL_PROBE_ACCOUNT_INVALID", "credential inspection requires an OpenAI OAuth parent account")
	}
	clientVersion := CodexCanonicalClientVersion()
	if s.settingService != nil {
		clientVersion = s.settingService.GetOpenAICodexClientVersion(ctx)
	}
	probeCtx := context.WithValue(ctx, openAICredentialProbeContextKey{}, true)
	response, err := s.FetchCodexModelsManifest(probeCtx, account, clientVersion, "")
	if ctx.Err() != nil {
		return nil, ctx.Err()
	}
	if err != nil {
		return nil, err
	}
	if response == nil || response.NotModified {
		return nil, invalidOpenAIModelsList(errors.New("credential inspection requires a current model response"))
	}
	body, err := standardOpenAIModelsBody(response.Body, true)
	if err != nil {
		return nil, invalidOpenAIModelsList(err)
	}
	return &OpenAIModelsResponse{Body: body, ETag: codexModelsManifestBodyETag(body)}, nil
}
