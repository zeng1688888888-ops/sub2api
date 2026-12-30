package service

import (
	"context"
	"slices"
	"strings"
	"unicode"
	"unicode/utf8"

	"github.com/Wei-Shaw/sub2api/internal/pkg/apicompat"
	"github.com/Wei-Shaw/sub2api/internal/pkg/logger"
	"go.uber.org/zap"
)

// Limit only the contiguous whitespace suffix of decoded assistant text. A byte
// limit is independent of the upstream tokenizer and requires no re-tokenization.
const (
	bufferedChatWhitespaceThreshold = 64 << 10
	bufferedChatTrimmedHeader       = "X-Gateway-Trimmed-Whitespace-Bytes"
)

type bufferedChatTextStats struct {
	bytes, trailing int
}

func (s *bufferedChatTextStats) appendText(text string) {
	s.bytes += len(text)
	if prefix := strings.TrimRightFunc(text, unicode.IsSpace); prefix != "" {
		s.trailing = len(text) - len(prefix)
	} else {
		s.trailing += len(text)
	}
}

func (s *bufferedChatTextStats) appendMessage(item *apicompat.ResponsesOutput) {
	if item == nil || item.Type != "message" {
		return
	}
	for _, part := range item.Content {
		if part.Type == "output_text" {
			s.appendText(part.Text)
		}
	}
}

// Each stage is independent. Deltas and item.done are observed in arrival order;
// only the assembled output in Chat rendering order determines what we trim.
type bufferedChatWhitespaceGuard struct {
	delta, itemDone, terminal, assembled bufferedChatTextStats
}

func (g *bufferedChatWhitespaceGuard) observe(event *apicompat.ResponsesStreamEvent) {
	switch strings.TrimSpace(event.Type) {
	case "response.output_text.delta":
		g.delta.appendText(event.Delta)
	case "response.output_item.done":
		g.itemDone.appendMessage(event.Item)
	default:
		if event.Response != nil && isOpenAICompatResponsesTerminalEvent(event.Type) {
			for i := range event.Response.Output {
				g.terminal.appendMessage(&event.Response.Output[i])
			}
		}
	}
}

// Trim before the Chat converter concatenates and JSON-escapes the text. The
// cutoff is on a rune boundary, even when the suffix spans messages and parts.
func (g *bufferedChatWhitespaceGuard) trim(output []apicompat.ResponsesOutput) bool {
	for i := range output {
		g.assembled.appendMessage(&output[i])
	}
	if g.assembled.trailing < bufferedChatWhitespaceThreshold {
		return false
	}
	keep := g.assembled.bytes - g.assembled.trailing
	for i := range output {
		if output[i].Type != "message" {
			continue
		}
		for j := range output[i].Content {
			part := &output[i].Content[j]
			if part.Type != "output_text" {
				continue
			}
			if keep == 0 {
				part.Text = ""
				part.Annotations = nil
				continue
			}
			if len(part.Text) <= keep {
				keep -= len(part.Text)
				continue
			}
			part.Text = part.Text[:keep]
			keep = 0
			if len(part.Annotations) > 0 {
				end := utf8.RuneCountInString(part.Text)
				part.Annotations = slices.DeleteFunc(part.Annotations, func(a apicompat.ResponsesAnnotation) bool {
					return a.StartIndex >= end || a.EndIndex > end
				})
			}
		}
	}
	return true
}

func (g *bufferedChatWhitespaceGuard) log(ctx context.Context, account *Account, requestID string, resp *apicompat.ChatCompletionsResponse, outputTokens int) {
	// The request logger already carries request_id and client_request_id. Never
	// attach the message, raw events, credentials or complete headers to this log.
	logger.FromContext(ctx).Warn("openai chat_completions: trimmed excessive trailing whitespace",
		zap.Int64("account_id", account.ID),
		zap.String("account_type", account.Type),
		zap.String("model", truncateString(resp.Model, 128)),
		zap.String("upstream_request_id", sanitizeHeaderOverrideRequestID(requestID)),
		zap.String("response_id", sanitizeHeaderOverrideRequestID(resp.ID)),
		zap.String("finish_reason", resp.Choices[0].FinishReason),
		zap.Int("output_tokens", outputTokens),
		zap.Int("delta_text_bytes", g.delta.bytes),
		zap.Int("delta_trailing_whitespace_bytes", g.delta.trailing),
		zap.Int("item_done_text_bytes", g.itemDone.bytes),
		zap.Int("item_done_trailing_whitespace_bytes", g.itemDone.trailing),
		zap.Int("terminal_text_bytes", g.terminal.bytes),
		zap.Int("terminal_trailing_whitespace_bytes", g.terminal.trailing),
		zap.Int("assembled_text_bytes", g.assembled.bytes),
		zap.Int("trimmed_whitespace_bytes", g.assembled.trailing),
		zap.Int("outbound_text_bytes", g.assembled.bytes-g.assembled.trailing),
		zap.Int("outbound_content_json_bytes", len(resp.Choices[0].Message.Content)),
	)
}
