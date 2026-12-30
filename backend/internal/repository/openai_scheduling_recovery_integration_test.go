//go:build integration

package repository

import (
	"context"
	"strconv"
	"testing"
	"time"

	"github.com/Wei-Shaw/sub2api/internal/service"
	"github.com/stretchr/testify/require"
)

// Exercise the actual state transitions against a disposable database. No
// login provider, model, or external account is used by these tests.
func TestOpenAISchedulingRecovery(t *testing.T) {
	for _, scenario := range []string{
		"paid", "quota-auth-error", "manual-task", "ordinary-error", "manual-before", "manual-during",
		"bulk-off", "disabled", "guard-paused", "expired", "cooldown", "changed-version", "free",
		"unknown-plan", "degraded", "timeout", "stale-probe", "intelligence-pause", "newer-task",
		"manual-before-success", "plan-downgrade", "guard-off-on", "unchanged-edit",
	} {
		t.Run(scenario, func(t *testing.T) {
			ctx := context.Background()
			guard, tasks, id, rules := newBudgetFixture(t)
			repo := newAccountRepositoryWithSQL(testEntClient(t), integrationDB, nil)
			get := func() *service.Account {
				t.Helper()
				a, err := repo.GetByID(ctx, id)
				require.NoError(t, err)
				return a
			}
			if scenario == "manual-before" {
				require.NoError(t, repo.SetSchedulable(ctx, id, false))
			}
			if scenario == "intelligence-pause" {
				require.NoError(t, repo.UpdateExtra(ctx, id, map[string]any{service.IntelligenceAutoPauseEnabledExtraKey: true}))
				paused, err := repo.UpdateIntelligenceProbeSnapshot(ctx, id, &service.OpenAICodexStateProbeSnapshot{
					Method: "candy", Route: "codex", Verdict: service.OpenAICodexStateDegraded, ConsecutiveDegraded: 2,
				}, true)
				require.NoError(t, err)
				require.True(t, paused.Paused)
			}
			switch scenario {
			case "ordinary-error":
				require.NoError(t, repo.SetError(ctx, id, "unrelated error"))
			case "quota-auth-error":
				ok, err := repo.SetOpenAIOAuthErrorIfCredentialsUnchanged(ctx, id, get().Credentials, nil, "rejected")
				require.NoError(t, err)
				require.True(t, ok)
			default:
				require.NoError(t, repo.SetOpenAIAuthError(ctx, id, 0, "rejected"))
				require.NoError(t, repo.SetOpenAIAuthError(ctx, id, 0, "repeated"))
			}
			paused := get()
			require.False(t, paused.Schedulable)
			var task *service.OpenAIOAuthReauthTaskRecord
			var err error
			if scenario == "manual-task" {
				task, err = tasks.CreateTask(ctx, id, "synthetic")
			} else {
				task, err = guard.CreateAutomaticRelogin(ctx, id, "synthetic", "budget-owner", rules, time.Now())
			}
			require.NoError(t, err)
			_, err = integrationDB.ExecContext(ctx, `UPDATE openai_oauth_reauth_tasks SET status='callback_processing', worker_id='fixture' WHERE id=$1`, task.ID)
			require.NoError(t, err)
			if scenario == "manual-before-success" {
				require.NoError(t, repo.SetSchedulable(ctx, id, false))
			}
			extra := map[string]any{"unchanged": true}
			creds := map[string]any{"plan_type": "plus", "_token_version": 42}
			if scenario == "free" {
				creds["plan_type"] = "free"
			} else if scenario != "unknown-plan" { // unknown may retain a stale stored Plus plan
				extra[service.OpenAIAuthRecoveryExtraKey] = map[string]any{
					"task_id": strconv.FormatInt(task.ID, 10), "token_version": 42, "plan_type": "plus",
				}
			}
			applied, err := repo.ApplyOpenAIOAuthReauth(ctx, task.ID, "fixture", id, paused.Credentials, creds, extra)
			require.NoError(t, err)
			require.True(t, applied)
			current := get()
			require.Equal(t, service.StatusActive, current.Status)
			require.False(t, current.Schedulable, "successful authorization alone must not resume traffic")
			snapshot := &service.OpenAICodexStateProbeSnapshot{
				Method: "candy", Route: "codex", Verdict: service.OpenAICodexStateHealthy, LastProbeAt: time.Now(),
				SchedulingGeneration: current.IntelligenceSchedulingGeneration(),
			}
			off := false
			switch scenario {
			case "stale-probe":
				stale := *snapshot
				stale.SchedulingGeneration = paused.IntelligenceSchedulingGeneration()
				tr, err := repo.UpdateIntelligenceProbeSnapshot(ctx, id, &stale, false)
				require.NoError(t, err)
				require.False(t, tr.Resumed)
				require.False(t, get().Schedulable)
			case "manual-during":
				err = repo.SetSchedulable(ctx, id, false)
			case "bulk-off":
				_, err = repo.BulkUpdate(ctx, []int64{id}, service.AccountBulkUpdate{Schedulable: &off})
			case "guard-paused":
				err = guard.UpdateSwitches(ctx, id, &off, nil)
			case "guard-off-on":
				require.NoError(t, guard.UpdateSwitches(ctx, id, nil, &off))
				on := true
				err = guard.UpdateSwitches(ctx, id, nil, &on)
			case "unchanged-edit":
				current.Name = "updated during test"
				err = repo.Update(ctx, current)
			case "disabled":
				_, err = integrationDB.ExecContext(ctx, `UPDATE accounts SET status='disabled' WHERE id=$1`, id)
			case "expired":
				_, err = integrationDB.ExecContext(ctx, `UPDATE accounts SET expires_at=NOW()-INTERVAL '1 minute' WHERE id=$1`, id)
			case "cooldown":
				err = repo.SetTempUnschedulable(ctx, id, time.Now().Add(time.Hour), "test cooldown")
			case "changed-version":
				creds["_token_version"] = 43
				err = repo.UpdateCredentials(ctx, id, creds)
			case "plan-downgrade":
				creds["plan_type"] = "free"
				err = repo.UpdateCredentials(ctx, id, creds)
			case "newer-task":
				_, err = tasks.CreateTask(ctx, id, "synthetic")
			case "degraded":
				snapshot.Verdict = service.OpenAICodexStateDegraded
			case "timeout":
				snapshot.Verdict = service.OpenAICodexStateInconclusive
				snapshot.Failure = service.OpenAICodexStateFailureCancelled
			}
			require.NoError(t, err)
			tr, err := repo.UpdateIntelligenceProbeSnapshot(ctx, id, snapshot, false)
			require.NoError(t, err)
			want := scenario == "paid" || scenario == "quota-auth-error" || scenario == "stale-probe" || scenario == "unchanged-edit"
			require.Equal(t, want, tr.Resumed)
			after := get()
			require.Equal(t, want, after.Schedulable)
			require.Equal(t, true, after.Extra["unchanged"])
			require.NotContains(t, after.Extra, service.OpenAIAuthRecoveryExtraKey)
			if want {
				require.Contains(t, snapshot.Reason, service.IntelligenceRecoveryReason)
				require.NoError(t, repo.SetOpenAIAuthError(ctx, id, 0, "late rejection from the previous version"))
				require.Equal(t, service.StatusActive, get().Status)
			}
			snapshot.Verdict, snapshot.Failure = service.OpenAICodexStateHealthy, ""
			tr, err = repo.UpdateIntelligenceProbeSnapshot(ctx, id, snapshot, false)
			require.NoError(t, err)
			require.False(t, tr.Resumed, "a query result may consume the recovery only once")
			require.Equal(t, want, get().Schedulable)
		})
	}
}

func TestOpenAISchedulingRecoveryLeavesUnmanagedAccountsAlone(t *testing.T) {
	ctx := context.Background()
	tx := testEntTx(t)
	repo := newAccountRepositoryWithSQL(tx.Client(), tx, nil)
	a := mustCreateAccount(t, tx.Client(), &service.Account{
		Name: "unmanaged", Platform: service.PlatformOpenAI, Type: service.AccountTypeOAuth,
		Credentials: map[string]any{"plan_type": "plus"}, Extra: map[string]any{"keep": true},
	})
	healthy := &service.OpenAICodexStateProbeSnapshot{Method: "candy", Route: "codex", Verdict: service.OpenAICodexStateHealthy}
	tr, err := repo.UpdateIntelligenceProbeSnapshot(ctx, a.ID, healthy, false)
	require.NoError(t, err)
	require.Equal(t, service.IntelligenceSchedulingTransition{}, tr)
	active, err := repo.GetByID(ctx, a.ID)
	require.NoError(t, err)
	require.True(t, active.Schedulable)
	require.NoError(t, repo.SetOpenAIAuthError(ctx, a.ID, 0, "rejected"))
	stopped, err := repo.GetByID(ctx, a.ID)
	require.NoError(t, err)
	require.False(t, stopped.Schedulable)
	require.NotContains(t, stopped.Extra, service.OpenAIAuthRecoveryExtraKey)
	require.Equal(t, true, stopped.Extra["keep"])
}
