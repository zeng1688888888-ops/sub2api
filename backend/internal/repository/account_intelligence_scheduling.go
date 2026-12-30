package repository

import (
	"context"

	"github.com/Wei-Shaw/sub2api/internal/pkg/logger"
	"github.com/Wei-Shaw/sub2api/internal/service"
	"github.com/google/uuid"
)

const intelligenceSchedulingEligibleSQL = `(platform='openai' AND type IN ('oauth','setup-token')
 AND parent_account_id IS NULL
 AND COALESCE(extra->>'synthetic_ui_test','false') <> 'true'
 AND (type <> 'oauth' OR lower(btrim(COALESCE(credentials->>'auth_mode',''))) <> 'agentidentity'))`

const openAIRecoveryEligibleSQL = `(` + intelligenceSchedulingEligibleSQL + ` AND type='oauth'
 AND lower(btrim(COALESCE(credentials->>'auth_mode',''))) NOT IN ('personalaccesstoken','personal_access_token')
 AND lower(btrim(COALESCE(credentials->>'openai_auth_mode',''))) NOT IN ('personalaccesstoken','personal_access_token')
 AND COALESCE(extra->>'intelligence_auto_paused','false') = 'false')`

// Evaluate the old switch in the same UPDATE that turns it off. A second
// rejection cannot convert an existing manual or intelligence pause into one
// owned by the guard. A generation change fences probes already in flight.
const openAIAuthPauseExtraSQL = `CASE
 WHEN a.status='active' AND a.schedulable AND ` + openAIRecoveryEligibleSQL + `
  AND EXISTS (SELECT 1 FROM account_token_guard_v2_accounts g
              WHERE g.account_id=a.id AND g.enabled AND g.auto_relogin_enabled)
 THEN COALESCE(a.extra,'{}'::jsonb) || jsonb_build_object(
  'openai_auth_recovery','paused','intelligence_scheduling_generation',gen_random_uuid()::text)
 WHEN a.status='error' AND NOT a.schedulable AND a.extra->>'openai_auth_recovery'='paused' THEN a.extra
 ELSE a.extra - 'openai_auth_recovery' END`

// This is checked again on the locked account, not just before the test. The
// normal (unmarked) probe path never needs to look up a guard or task.
const openAIRecoveryReadySQL = `CASE WHEN jsonb_typeof(a.extra->'openai_auth_recovery')='object' THEN
 ` + openAIRecoveryEligibleSQL + ` AND NOT a.schedulable AND a.status='active'
 AND (a.expires_at IS NULL OR a.expires_at > NOW())
 AND (a.rate_limit_reset_at IS NULL OR a.rate_limit_reset_at <= NOW())
 AND (a.overload_until IS NULL OR a.overload_until <= NOW())
 AND (a.temp_unschedulable_until IS NULL OR a.temp_unschedulable_until <= NOW())
 AND a.credentials->>'plan_type' = a.extra #>> '{openai_auth_recovery,plan_type}'
 AND a.credentials->>'_token_version' = a.extra #>> '{openai_auth_recovery,token_version}'
 AND EXISTS (
  SELECT 1 FROM account_token_guard_v2_accounts g
  JOIN openai_oauth_reauth_tasks t ON t.id=g.last_automatic_task_id AND t.account_id=g.account_id
  WHERE g.account_id=a.id AND g.enabled AND g.auto_relogin_enabled
   AND t.id::text=a.extra #>> '{openai_auth_recovery,task_id}'
   AND t.status='succeeded' AND t.oauth_profile='codex'
   AND NOT EXISTS (SELECT 1 FROM openai_oauth_reauth_tasks newer WHERE newer.account_id=a.id AND newer.id>t.id)
 ) ELSE FALSE END`

// Manual scheduling resets streaks and invalidates in-flight probes. It never
// changes the opt-in setting saved in the add/edit account form.
func intelligenceManualSchedulingExtraSQL(extra, generation string) string {
	base := "(" + extra + ") - 'intelligence_auto_paused'"
	return "CASE WHEN " + intelligenceSchedulingEligibleSQL + " THEN (" + base + " - 'openai_auth_recovery')" +
		" || jsonb_build_object('intelligence_scheduling_generation'," + generation + "::text)" +
		" || CASE WHEN jsonb_typeof((" + extra + ")->'openai_codex_state_probe')='object'" +
		" THEN jsonb_build_object('openai_codex_state_probe',(" + extra + ")->'openai_codex_state_probe'" +
		" || jsonb_build_object('consecutive_healthy',0,'consecutive_degraded',0,'scheduling_generation'," + generation + "::text))" +
		" ELSE '{}'::jsonb END ELSE " + base + " END"
}

func (r *accountRepository) setManualSchedulable(ctx context.Context, id int64, schedulable bool) error {
	if scoped := r.accountTransactionScope(ctx); scoped != r {
		return scoped.setManualSchedulable(ctx, id, schedulable)
	}
	client := clientFromContext(ctx, r.client)
	extra := intelligenceManualSchedulingExtraSQL("COALESCE(extra,'{}'::jsonb)", "$3")
	result, err := client.ExecContext(ctx, "UPDATE accounts SET schedulable=$1, extra="+extra+
		`, updated_at=NOW() WHERE id=$2 AND deleted_at IS NULL`, schedulable, id, uuid.NewString())
	if err != nil {
		return err
	}
	count, err := result.RowsAffected()
	if err != nil {
		return err
	}
	if count == 0 {
		return service.ErrAccountNotFound
	}
	if err := enqueueSchedulerOutbox(ctx, client, service.SchedulerOutboxEventAccountChanged, &id, nil, nil); err != nil {
		logger.LegacyPrintf("repository.account", "enqueue schedulable change failed: account=%d err=%v", id, err)
	}
	r.syncSchedulerAccountSnapshot(ctx, id)
	return nil
}
