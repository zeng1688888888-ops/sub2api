import { importCodexSession } from '@/api/admin/accounts'
import { createTokenGuardV2Account } from '@/api/admin/accountTokenGuardV2'
import type { OpenAIReloginCredentials } from '@/api/admin/openaiRelogin'
import type { CodexSessionImportRequest } from '@/types'

// Import the Session identity first so enrollment can safely retry after a partial failure.
export async function importOpenAITwoFA(
  credential: Record<string, unknown>,
  email: string,
  login: OpenAIReloginCredentials,
  options: Partial<Omit<CodexSessionImportRequest, 'content' | 'update_existing' | 'skip_existing'>> = {},
  signal?: AbortSignal
): Promise<'created' | 'skipped'> {
  signal?.throwIfAborted()
  const namePrefix = options.name?.trim()
  const result = await importCodexSession({
    notes: null,
    proxy_id: null,
    concurrency: 10,
    priority: 1,
    rate_multiplier: 1,
    group_ids: [],
    expires_at: null,
    auto_pause_on_expired: true,
    credential_extras: {},
    extra: {
      openai_oauth_responses_websockets_v2_mode: 'off',
      openai_oauth_responses_websockets_v2_enabled: false
    },
    ...options,
    content: JSON.stringify(credential),
    name: namePrefix ? `${namePrefix} (${email})` : email,
    update_existing: false,
    skip_existing: true
  }, signal ? { signal } : undefined)
  signal?.throwIfAborted()
  if (result.failed > 0) throw new Error('import_failed')

  const accountIds = [...new Set((result.items ?? [])
    .filter(item => item.action === 'created' || item.action === 'skipped')
    .map(item => item.account_id)
    .filter((id): id is number => typeof id === 'number' && id > 0))]
  if (!accountIds.length) throw new Error('import_missing_account_id')

  for (const accountId of accountIds) {
    signal?.throwIfAborted()
    const enrollment = {
      account_id: accountId,
      login_email: login.email,
      credential_mode: 'password_totp' as const,
      proxy_source: 'account' as const,
      engine: 'session_studio' as const,
      password: login.password,
      totp_secret: login.mfa_secret,
      enabled: true,
      auto_relogin_enabled: true
    }
    if (signal) await createTokenGuardV2Account(enrollment, { signal })
    else await createTokenGuardV2Account(enrollment)
  }
  signal?.throwIfAborted()
  if (result.created > 0) return 'created'
  if (result.skipped > 0) return 'skipped'
  throw new Error('import_failed')
}
