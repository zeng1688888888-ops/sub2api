package service

import (
	"bytes"
	"encoding/json"
	"fmt"
	"io"
	"net/http"
	"net/http/httptest"
	"strconv"
	"strings"
	"testing"

	"github.com/Wei-Shaw/sub2api/internal/pkg/apicompat"
	"github.com/Wei-Shaw/sub2api/internal/pkg/logger"
	"github.com/gin-gonic/gin"
	"github.com/stretchr/testify/require"
	"github.com/tidwall/gjson"
	"go.uber.org/zap"
	"go.uber.org/zap/zaptest/observer"
)

func TestForwardAsChatCompletions_BufferedWhitespaceGuard(t *testing.T) {
	gin.SetMode(gin.TestMode)
	// Synthetic, matching the reported character counts (not the original order).
	prefix := strings.Repeat("正", 1273)
	mixed := strings.Repeat(" ", 3_800_482) + strings.Repeat("\n", 1452) + strings.Repeat("\t", 6)
	limit := strings.Repeat(" ", bufferedChatWhitespaceThreshold)
	short := "正文\r\n\t  "
	for _, tc := range []struct {
		name, delta, item, terminal, want string
		trimmed                           int
	}{
		{"reported counts", prefix + mixed, prefix + mixed, prefix + mixed, prefix, 3_801_940},
		{"only deltas", "delta" + limit, "", "", "delta", len(limit)},
		{"item replaces deltas", short, "item" + limit, "", "item", len(limit)},
		{"terminal replaces item", short, short, "final" + limit, "final", len(limit)},
		{"clean terminal wins", prefix + limit, prefix + limit, short, short, 0},
		{"all whitespace", "", "", limit, "", len(limit)},
		{"short suffix", short, short, short, short, 0},
	} {
		t.Run(tc.name, func(t *testing.T) {
			var sse bytes.Buffer
			message := func(text string) string {
				return fmt.Sprintf(`{"type":"message","role":"assistant","id":"msg_test","content":[{"type":"output_text","text":%q}]}`, text)
			}
			if tc.delta != "" {
				// All delta fixtures end in ASCII whitespace. Split the suffix across events.
				for _, d := range []string{tc.delta[:len(tc.delta)-1], tc.delta[len(tc.delta)-1:]} {
					fmt.Fprintf(&sse, `data: {"type":"response.output_text.delta","output_index":0,"item_id":"msg_test","delta":%q}`+"\n\n", d)
				}
			}
			if tc.item != "" {
				fmt.Fprintf(&sse, `data: {"type":"response.output_item.done","output_index":0,"item":%s}`+"\n\n", message(tc.item))
			}
			output := "[]"
			if tc.terminal != "" {
				output = "[" + message(tc.terminal) + "]"
			}
			fmt.Fprintf(&sse, `data: {"type":"response.incomplete","response":{"id":"resp_fixture","model":"gpt-6.3-astra","status":"incomplete","incomplete_details":{"reason":"max_output_tokens"},"output":%s,"usage":{"input_tokens":38112,"input_tokens_details":{"cached_tokens":36941},"output_tokens":32768,"output_tokens_details":{"reasoning_tokens":64},"total_tokens":70880}}}`, output)
			if tc.item != "" { // Exercise both frame completion and EOF without a blank line.
				_, _ = sse.WriteString("\n\n")
			}
			upstream := &httpUpstreamRecorder{resp: &http.Response{
				StatusCode: http.StatusOK,
				Header:     http.Header{"Content-Type": {"text/event-stream"}, "X-Request-Id": {"upstream-123"}},
				Body:       io.NopCloser(&sse),
			}}
			svc := &OpenAIGatewayService{httpUpstream: upstream}
			account := &Account{
				ID: 5, Platform: PlatformOpenAI, Type: AccountTypeOAuth, Concurrency: 1,
				Credentials: map[string]any{"access_token": "mock-secret", "chatgpt_account_id": "mock"},
			}
			body := []byte(`{"model":"gpt-6.3-astra","messages":[{"role":"user","content":"private-prompt"}],"stream":false,"max_tokens":32768}`)
			rec := httptest.NewRecorder()
			c, _ := gin.CreateTestContext(rec)
			core, logs := observer.New(zap.WarnLevel)
			ctx := logger.IntoContext(t.Context(), zap.New(core).With(zap.String("request_id", "entry-123"), zap.String("client_request_id", "client-123")))
			c.Request = httptest.NewRequestWithContext(ctx, http.MethodPost, "/v1/chat/completions", bytes.NewReader(body))
			c.Request.Header.Set("Content-Type", "application/json")
			result, err := svc.ForwardAsChatCompletions(ctx, c, account, body, "", "")
			require.NoError(t, err)
			require.NotNil(t, result)
			require.Len(t, upstream.requests, 1)
			require.True(t, gjson.GetBytes(upstream.lastBody, "stream").Bool())
			require.Equal(t, http.StatusOK, rec.Code)
			require.False(t, result.Stream)
			require.Equal(t, "upstream-123", result.RequestID)
			usage := result.Usage.billingUsageTokens()
			require.Equal(t, 1171, usage.InputTokens)
			require.Equal(t, 36941, usage.CacheReadTokens)
			require.Equal(t, 32768, usage.OutputTokens)
			require.True(t, json.Valid(rec.Body.Bytes()))
			reply := gjson.ParseBytes(rec.Body.Bytes())
			require.Equal(t, "resp_fixture", reply.Get("id").String())
			require.Equal(t, "length", reply.Get("choices.0.finish_reason").String())
			require.Equal(t, int64(70880), reply.Get("usage.total_tokens").Int())
			require.Equal(t, int64(32768), reply.Get("usage.completion_tokens").Int())
			require.Equal(t, int64(64), reply.Get("usage.completion_tokens_details.reasoning_tokens").Int())
			content := reply.Get("choices.0.message.content")
			require.Equal(t, gjson.String, content.Type)
			require.Equal(t, len(tc.want), len(content.String()))
			require.Equal(t, tc.want, content.String())
			if tc.trimmed == 0 {
				require.Empty(t, rec.Header().Get(bufferedChatTrimmedHeader))
				require.Zero(t, logs.Len())
				return
			}
			require.Equal(t, strconv.Itoa(tc.trimmed), rec.Header().Get(bufferedChatTrimmedHeader))
			require.Equal(t, 1, logs.Len())
			fields := logs.All()[0].ContextMap()
			for k, want := range map[string]string{
				"request_id": "entry-123", "client_request_id": "client-123",
				"upstream_request_id": "upstream-123", "response_id": "resp_fixture", "finish_reason": "length",
			} {
				require.Equal(t, want, fields[k], k)
			}
			for k, want := range map[string]int{
				"delta_text_bytes": len(tc.delta), "item_done_text_bytes": len(tc.item), "terminal_text_bytes": len(tc.terminal),
				"assembled_text_bytes": len(tc.want) + tc.trimmed, "trimmed_whitespace_bytes": tc.trimmed,
				"outbound_text_bytes": len(tc.want), "outbound_content_json_bytes": len(content.Raw),
			} {
				require.EqualValues(t, want, fields[k], k)
			}
			if tc.trimmed == len(mixed) {
				for _, stage := range []string{"delta", "item_done", "terminal"} {
					require.EqualValues(t, tc.trimmed, fields[stage+"_trailing_whitespace_bytes"])
				}
			}
			for _, private := range []string{"private-prompt", "mock-secret", "正正"} {
				require.NotContains(t, fmt.Sprint(fields), private)
			}
		})
	}
}

func TestBufferedChatWhitespaceGuard_OnlyContiguousSuffix(t *testing.T) {
	limit := bufferedChatWhitespaceThreshold
	for _, text := range []string{
		" \t\r\n", "abc" + strings.Repeat(" ", limit-1), strings.Repeat(" ", limit+1) + "正文",
		"before" + strings.Repeat(" ", limit) + "after\n", strings.Repeat("文", limit),
	} {
		output := []apicompat.ResponsesOutput{{Type: "message", Content: []apicompat.ResponsesContentPart{{Type: "output_text", Text: text}}}}
		var guard bufferedChatWhitespaceGuard
		require.False(t, guard.trim(output))
		require.Equal(t, text, output[0].Content[0].Text)
	}
}

func TestBufferedChatWhitespaceGuard_MultipartAndNonTextFields(t *testing.T) {
	half := strings.Repeat(" ", bufferedChatWhitespaceThreshold/2)
	arguments := `{"text":"` + half + half + `"}`
	output := []apicompat.ResponsesOutput{
		{Type: "message", Content: []apicompat.ResponsesContentPart{
			{Type: "output_text", Text: "  原" + half + half},
			{Type: "output_text", Text: "文🙂" + half, Annotations: []apicompat.ResponsesAnnotation{
				{Type: "url_citation", URL: "https://example.org/1", StartIndex: 1, EndIndex: 2},
				{Type: "url_citation", URL: "https://example.org/2", StartIndex: 2, EndIndex: 3},
			}},
			{Type: "refusal", Refusal: "unchanged" + half + half},
		}},
		{Type: "function_call", Name: "example", CallID: "call_1", Arguments: arguments},
		{Type: "reasoning", Summary: []apicompat.ResponsesSummary{{Type: "summary_text", Text: "why" + half + half}}},
		{Type: "message", Content: []apicompat.ResponsesContentPart{
			{Type: "output_text", Text: half[5:]}, {Type: "output_text", Text: "\r\t\u3000"},
		}},
	}
	var guard bufferedChatWhitespaceGuard
	require.True(t, guard.trim(output))
	require.Equal(t, bufferedChatWhitespaceThreshold, guard.assembled.trailing)
	reply := apicompat.ResponsesToChatCompletions(&apicompat.ResponsesResponse{Status: "completed", Output: output}, "test")
	choice := reply.Choices[0]
	require.Equal(t, "tool_calls", choice.FinishReason)
	var text string
	require.NoError(t, json.Unmarshal(choice.Message.Content, &text))
	require.Equal(t, "  原"+half+half+"文🙂", text)
	require.Len(t, choice.Message.Annotations, 1)
	require.Equal(t, bufferedChatWhitespaceThreshold+5, choice.Message.Annotations[0].URLCitation.EndIndex)
	require.Equal(t, "unchanged"+half+half, choice.Message.Refusal)
	require.Equal(t, "why"+half+half, choice.Message.ReasoningContent)
	require.Len(t, choice.Message.ToolCalls, 1)
	require.Equal(t, arguments, choice.Message.ToolCalls[0].Function.Arguments)
}
