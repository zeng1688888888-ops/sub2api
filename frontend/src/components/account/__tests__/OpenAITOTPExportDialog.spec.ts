import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount, type VueWrapper } from '@vue/test-utils'
import { useAuthStore } from '@/stores/auth'
import QRCode from 'qrcode'
import OpenAITOTPExportDialog from '../OpenAITOTPExportDialog.vue'

const api = vi.hoisted(() => ({ export: vi.fn() }))
vi.mock('@/api/admin/openaiTotp', () => ({ exportTOTP: api.export }))
vi.mock('@/stores/auth', async () => {
  const { reactive } = await import('vue')
  const auth = reactive({ isAdmin: true })
  return { useAuthStore: () => auth }
})
vi.mock('vue-i18n', () => ({ useI18n: () => ({ t: (key: string) => key }) }))
vi.mock('qrcode', () => ({ default: { toDataURL: vi.fn().mockResolvedValue('data:image/png;base64,synthetic') } }))

const fixture = {
  email: 'owner@example.test', password: 'SYNTHETIC-PASSWORD', secret: 'SYNTHETIC-SECRET',
  otpauth_uri: 'otpauth://synthetic', source: 'current', state: 'saved'
}
const dialog = {
  props: ['show'], emits: ['close'],
  template: '<div v-if="show"><slot /><slot name="footer" /><button data-testid="close" @click="$emit(\'close\')">close</button></div>'
}
let wrapper: VueWrapper
function mountDialog(configured = true) {
  wrapper = mount(OpenAITOTPExportDialog, {
    props: { accountId: 42, accountName: 'Fixture account', configured },
    global: { stubs: { BaseDialog: dialog } }
  })
}
async function open() { mountDialog(); await wrapper.get('[data-testid="totp-export-open"]').trigger('click') }
async function reveal() { await wrapper.get('[data-testid="totp-export"]').trigger('click'); await flushPromises() }
async function readBlob(blob: Blob): Promise<string> {
  return new Promise(resolve => {
    const reader = new FileReader()
    reader.onload = () => resolve(reader.result as string)
    reader.readAsText(blob)
  })
}

beforeEach(() => {
  vi.clearAllMocks()
  Object.assign(useAuthStore(), { isAdmin: true })
  api.export.mockResolvedValue(fixture)
  vi.mocked(QRCode.toDataURL).mockResolvedValue('data:image/png;base64,synthetic')
})
afterEach(() => { wrapper?.unmount(); vi.restoreAllMocks(); vi.unstubAllGlobals() })

describe('current 2FA export', () => {
  it('reads credentials on demand and excludes a returned password from default JSON downloads', async () => {
    const createObjectURL = vi.fn().mockReturnValue('blob:fixture')
    const revokeObjectURL = vi.fn()
    vi.stubGlobal('URL', { createObjectURL, revokeObjectURL })
    vi.spyOn(HTMLAnchorElement.prototype, 'click').mockImplementation(() => {})
    await open()
    expect(api.export).not.toHaveBeenCalled()
    await reveal()
    expect(api.export).toHaveBeenCalledWith(42, 'current', false, expect.any(AbortSignal))
    expect((wrapper.get('[data-testid="totp-export-result"] input').element as HTMLInputElement).value).toBe(fixture.secret)
    await wrapper.get('[data-testid="totp-download-json"]').trigger('click')
    const content = JSON.parse(await readBlob(createObjectURL.mock.calls[0]![0]))
    expect(content).toMatchObject({ email: fixture.email, secret: fixture.secret })
    expect(content).not.toHaveProperty('password')
    await new Promise(resolve => setTimeout(resolve, 0))
    expect(revokeObjectURL).toHaveBeenCalledWith('blob:fixture')
    await wrapper.get('[data-testid="close"]').trigger('click')
    expect(wrapper.html()).not.toContain(fixture.secret)
    expect(wrapper.find('img').exists()).toBe(false)
  })

  it('clears plaintext when changing password inclusion and resets the choice after closing', async () => {
    await open(); await reveal()
    await wrapper.get('input[type="checkbox"]').setValue(true)
    expect(wrapper.find('[data-testid="totp-export-result"]').exists()).toBe(false)
    await reveal()
    expect(api.export).toHaveBeenLastCalledWith(42, 'current', true, expect.any(AbortSignal))
    await wrapper.get('[data-testid="close"]').trigger('click')
    await wrapper.get('[data-testid="totp-export-open"]').trigger('click')
    expect((wrapper.get('input[type="checkbox"]').element as HTMLInputElement).checked).toBe(false)
    expect(wrapper.find('[data-testid="totp-export-result"]').exists()).toBe(false)
  })

  it('aborts a pending read and ignores late credentials after closing and reopening', async () => {
    let resolve!: (value: typeof fixture) => void
    api.export.mockImplementationOnce(() => new Promise(done => { resolve = done }))
    await open()
    await wrapper.get('[data-testid="totp-export"]').trigger('click')
    const signal = api.export.mock.calls[0]![3] as AbortSignal
    await wrapper.get('[data-testid="close"]').trigger('click')
    await wrapper.get('[data-testid="totp-export-open"]').trigger('click')
    resolve(fixture); await flushPromises()
    expect(signal.aborted).toBe(true)
    expect(wrapper.find('[data-testid="totp-export-result"]').exists()).toBe(false)
    expect(wrapper.html()).not.toContain(fixture.secret)
  })

  it('does not restore a late QR image after closing', async () => {
    let resolve!: (value: string) => void
    vi.mocked(QRCode.toDataURL).mockImplementationOnce(() => new Promise(done => { resolve = done }))
    await open(); await reveal()
    await wrapper.get('[data-testid="close"]').trigger('click')
    resolve('data:image/png;base64,late-synthetic'); await flushPromises()
    await wrapper.get('[data-testid="totp-export-open"]').trigger('click')
    expect(wrapper.find('img').exists()).toBe(false)
  })

  it('hides export for non-admins and disables accounts without saved 2FA', async () => {
    Object.assign(useAuthStore(), { isAdmin: false })
    mountDialog()
    expect(wrapper.find('[data-testid="totp-export-open"]').exists()).toBe(false)
    wrapper.unmount()
    Object.assign(useAuthStore(), { isAdmin: true })
    mountDialog(false)
    expect(wrapper.get('[data-testid="totp-export-open"]').attributes('disabled')).toBeDefined()
    expect(api.export).not.toHaveBeenCalled()
  })

  it('clears displayed credentials when authorization or account identity changes', async () => {
    await open(); await reveal()
    await wrapper.setProps({ accountId: 43 })
    expect(wrapper.find('[data-testid="totp-export-result"]').exists()).toBe(false)
    await wrapper.get('[data-testid="totp-export-open"]').trigger('click'); await reveal()
    Object.assign(useAuthStore(), { isAdmin: false }); await flushPromises()
    expect(wrapper.html()).not.toContain(fixture.secret)
    expect(wrapper.find('[data-testid="totp-export-open"]').exists()).toBe(false)
  })

  it('uses a local failure message and never renders the upstream response body', async () => {
    api.export.mockRejectedValueOnce({ reason: 'UNKNOWN_PRIVATE_REASON', message: 'synthetic-private-response' })
    await open(); await reveal()
    expect(wrapper.text()).toContain('tokenGuardV2.totpExport.failed')
    expect(wrapper.text()).not.toContain('synthetic-private-response')
    expect(wrapper.text()).not.toContain('UNKNOWN_PRIVATE_REASON')
    api.export.mockRejectedValueOnce({ reason: 'TOTP_PASSWORD_REQUIRED', message: 'synthetic-private-response' })
    await reveal()
    expect(wrapper.text()).toContain('tokenGuardV2.bulkExport2fa.passwordMissing')
  })

  it('aborts the current request on unmount', async () => {
    api.export.mockImplementationOnce(() => new Promise(() => {}))
    await open(); await wrapper.get('[data-testid="totp-export"]').trigger('click')
    const signal = api.export.mock.calls[0]![3] as AbortSignal
    wrapper.unmount()
    expect(signal.aborted).toBe(true)
  })
})
