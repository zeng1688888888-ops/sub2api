import { beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises } from '@vue/test-utils'
import { importCodexSession } from '@/api/admin/accounts'
import { createTokenGuardV2Account } from '@/api/admin/accountTokenGuardV2'
import type { CodexSessionImportResult } from '@/types'
import { importOpenAITwoFA } from '../importOpenAITwoFA'

vi.mock('@/api/admin/accounts', () => ({ importCodexSession: vi.fn() }))
vi.mock('@/api/admin/accountTokenGuardV2', () => ({ createTokenGuardV2Account: vi.fn() }))

const importMock = vi.mocked(importCodexSession)
const enrollmentMock = vi.mocked(createTokenGuardV2Account)
const credential = { access_token: 'test-access', refresh_token: 'test-refresh', account_id: 'test-workspace' }
const login = { email: 'user@example.test', password: 'test-password', mfa_secret: 'test-secret' }

function importResult(accountId = 42, action: 'created' | 'skipped' = 'created'): CodexSessionImportResult {
  return {
    total: 1,
    created: action === 'created' ? 1 : 0,
    updated: 0,
    skipped: action === 'skipped' ? 1 : 0,
    failed: 0,
    items: [{ index: 0, action, account_id: accountId }]
  }
}

function deferred<T>() {
  let resolve!: (value: T) => void
  const promise = new Promise<T>(yes => { resolve = yes })
  return { promise, resolve }
}

describe('importOpenAITwoFA', () => {
  beforeEach(() => {
    importMock.mockReset().mockResolvedValue(importResult())
    enrollmentMock.mockReset().mockResolvedValue({ account_id: 42 } as never)
  })

  it('imports with the original account defaults and enrolls automatic relogin', async () => {
    await expect(importOpenAITwoFA(credential, login.email, login)).resolves.toBe('created')
    expect(importMock).toHaveBeenCalledWith(expect.objectContaining({
      content: JSON.stringify(credential), name: login.email,
      update_existing: false, skip_existing: true,
      concurrency: 10, priority: 1, rate_multiplier: 1,
      group_ids: [], proxy_id: null, auto_pause_on_expired: true
    }), undefined)
    expect(enrollmentMock).toHaveBeenCalledWith({
      account_id: 42, login_email: login.email, password: login.password, totp_secret: login.mfa_secret,
      credential_mode: 'password_totp', proxy_source: 'account', engine: 'session_studio',
      enabled: true, auto_relogin_enabled: true
    })
  })

  it('passes account settings and uses a nonempty name as the email prefix', async () => {
    const options = {
      name: '  Operations  ', notes: 'Team account', concurrency: 5, priority: 50,
      proxy_id: 7, group_ids: [2, 3], rate_multiplier: 0.5, auto_pause_on_expired: false,
      load_factor: 2, expires_at: 12345,
      credential_extras: { model_mapping: { custom: 'model' } },
      extra: { openai_compact_mode: 'disabled' }
    }
    await importOpenAITwoFA(credential, login.email, login, options)
    expect(importMock).toHaveBeenCalledWith(expect.objectContaining({
      ...options, name: `Operations (${login.email})`,
      content: JSON.stringify(credential), update_existing: false, skip_existing: true
    }), undefined)
    expect(options.name).toBe('  Operations  ')
  })

  it('retries enrollment for an already imported identity without reporting premature success', async () => {
    enrollmentMock.mockRejectedValueOnce(new Error('encryption unavailable'))
    await expect(importOpenAITwoFA(credential, login.email, login)).rejects.toThrow('encryption unavailable')
    importMock.mockResolvedValue(importResult(42, 'skipped'))
    await expect(importOpenAITwoFA(credential, login.email, login)).resolves.toBe('skipped')
    expect(enrollmentMock).toHaveBeenCalledTimes(2)
    expect(enrollmentMock.mock.calls[1]?.[0]).toMatchObject({
      account_id: 42, password: login.password, totp_secret: login.mfa_secret,
      enabled: true, auto_relogin_enabled: true
    })
  })

  it('keeps parallel import identities isolated until each enrollment completes', async () => {
    const imports = [deferred<CodexSessionImportResult>(), deferred<CodexSessionImportResult>()]
    const enrollments = [deferred<void>(), deferred<void>()]
    importMock.mockImplementationOnce(() => imports[0]!.promise).mockImplementationOnce(() => imports[1]!.promise)
    enrollmentMock.mockImplementation(entry => enrollments[entry.account_id! - 41]!.promise as never)
    const logins = [41, 42].map(id => ({
      email: `fixture-${id}@example.test`, password: `synthetic-${id}`, mfa_secret: `synthetic-secret-${id}`
    }))
    const controller = new AbortController()
    const completed: number[] = []
    const tasks = logins.map((entry, i) => importOpenAITwoFA(
      { synthetic_account: i + 41 }, entry.email, entry, {}, controller.signal
    ).then(() => completed.push(i)))
    expect(importMock).toHaveBeenCalledTimes(2)
    expect(enrollmentMock).not.toHaveBeenCalled()
    imports[1]!.resolve(importResult(42))
    await flushPromises()
    expect(enrollmentMock).toHaveBeenCalledTimes(1)
    expect(enrollmentMock).toHaveBeenLastCalledWith(expect.objectContaining({
      account_id: 42, login_email: logins[1]!.email,
      password: logins[1]!.password, totp_secret: logins[1]!.mfa_secret
    }), { signal: controller.signal })
    expect(completed).toEqual([])
    imports[0]!.resolve(importResult(41))
    await flushPromises()
    expect(enrollmentMock).toHaveBeenLastCalledWith(expect.objectContaining({
      account_id: 41, login_email: logins[0]!.email,
      password: logins[0]!.password, totp_secret: logins[0]!.mfa_secret
    }), { signal: controller.signal })
    enrollments[1]!.resolve()
    await flushPromises()
    expect(completed).toEqual([1])
    enrollments[0]!.resolve()
    await Promise.all(tasks)
    expect(completed).toEqual([1, 0])
  })

  it('does not enroll when cancelled while an import response is pending', async () => {
    const pendingImport = deferred<CodexSessionImportResult>()
    importMock.mockReturnValueOnce(pendingImport.promise)
    const controller = new AbortController()
    const task = importOpenAITwoFA(credential, login.email, login, {}, controller.signal)
    const rejection = expect(task).rejects.toThrow()
    expect(importMock.mock.calls[0]?.[1]?.signal).toBe(controller.signal)
    controller.abort()
    pendingImport.resolve(importResult())
    await rejection
    expect(enrollmentMock).not.toHaveBeenCalled()
  })

  it('does not start an import with an already cancelled signal', async () => {
    const controller = new AbortController()
    controller.abort()
    await expect(importOpenAITwoFA(credential, login.email, login, {}, controller.signal)).rejects.toThrow()
    expect(importMock).not.toHaveBeenCalled()
    expect(enrollmentMock).not.toHaveBeenCalled()
  })

  it('does not report success after cancellation during enrollment', async () => {
    const pendingEnrollment = deferred<void>()
    enrollmentMock.mockReturnValueOnce(pendingEnrollment.promise as never)
    const controller = new AbortController()
    const task = importOpenAITwoFA(credential, login.email, login, {}, controller.signal)
    const rejection = expect(task).rejects.toThrow()
    await flushPromises()
    expect(enrollmentMock).toHaveBeenCalledWith(expect.anything(), { signal: controller.signal })
    controller.abort()
    pendingEnrollment.resolve()
    await rejection
  })

  it.each([
    { result: { ...importResult(), failed: 1 }, error: 'import_failed' },
    { result: { ...importResult(), items: [] }, error: 'import_missing_account_id' }
  ])('rejects an incomplete import result before enrollment', async ({ result, error }) => {
    importMock.mockResolvedValueOnce(result)
    await expect(importOpenAITwoFA(credential, login.email, login)).rejects.toThrow(error)
    expect(enrollmentMock).not.toHaveBeenCalled()
  })
})
