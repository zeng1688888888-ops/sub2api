import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import { balanceMasked, selectSkin } from '@/composables/appearance'
import RedeemView from '../RedeemView.vue'

const { redeem, getHistory, getPublicSettings, refreshUser, fetchActiveSubscriptions, showError, showWarning, showSuccess } = vi.hoisted(() => ({
  redeem: vi.fn(),
  getHistory: vi.fn(),
  getPublicSettings: vi.fn().mockResolvedValue({}),
  refreshUser: vi.fn(),
  fetchActiveSubscriptions: vi.fn(),
  showError: vi.fn(),
  showWarning: vi.fn(),
  showSuccess: vi.fn(),
}))

vi.mock('@/api/stardrop', () => ({ wallet: async () => ({ boxes: [], enabled: false }) }))
vi.mock('@/api', () => ({
  redeemAPI: { redeem, getHistory },
  authAPI: { getPublicSettings },
}))
vi.mock('@/stores/auth', () => ({
  useAuthStore: () => ({ user: { balance: 10, concurrency: 2 }, refreshUser }),
}))
vi.mock('@/stores/subscriptions', () => ({
  useSubscriptionStore: () => ({ fetchActiveSubscriptions }),
}))
vi.mock('@/stores/app', () => ({
  useAppStore: () => ({ showError, showWarning, showSuccess }),
}))
vi.mock('vue-i18n', async () => {
  const actual = await vi.importActual<typeof import('vue-i18n')>('vue-i18n')
  return { ...actual, useI18n: () => ({ t: (key: string) => key }) }
})

async function mountPage() {
  const wrapper = mount(RedeemView, {
    attachTo: document.body,
    global: { stubs: { RouterLink: true, AppLayout: { template: '<div><slot name="heading"/><slot /></div>' }, Icon: true } },
  })
  await flushPromises()
  return wrapper
}

async function submitCode() {
  const wrapper = await mountPage()
  await wrapper.get('input#code').setValue(' REDEEM-CODE ')
  await wrapper.get('form').trigger('submit')
  await flushPromises()
  return wrapper
}

describe('RedeemView refresh after redemption', () => {
  beforeEach(() => {
    vi.clearAllMocks()
    redeem.mockResolvedValue({ type: 'balance', value: 20, message: 'Code applied' })
    getHistory.mockResolvedValue({ items: [], total: 0 })
    refreshUser.mockResolvedValue({ balance: 30, concurrency: 2 })
    fetchActiveSubscriptions.mockResolvedValue([])
    vi.spyOn(console, 'error').mockImplementation(() => {})
  })

  afterEach(() => {
    balanceMasked.value = false
    selectSkin('bolt')
    vi.restoreAllMocks()
  })

  it('opens all original rules with site contact, and clears a draft without submitting it', async () => {
    getPublicSettings.mockResolvedValueOnce({ contact_info: 'Support desk' })
    const wrapper = await mountPage()
    const toggle = wrapper.get('button[aria-controls="redeem-rules"]')
    const rules = wrapper.get('#redeem-rules')
    expect(rules.isVisible()).toBe(false)
    await toggle.trigger('click')
    expect(rules.isVisible()).toBe(true)
    expect(rules.findAll('li')).toHaveLength(4)
    expect(rules.text()).toContain('Support desk')
    expect(wrapper.get('.redeem-contact p').text()).toBe('Support desk')
    expect(wrapper.find('.redeem-contact a').exists()).toBe(false)
    await toggle.trigger('keydown', { key: 'Escape' })
    expect(toggle.attributes('aria-expanded')).toBe('false')

    const input = wrapper.get<HTMLInputElement>('#code')
    expect(input.element.value).toBe('')
    expect(wrapper.get('button[type="submit"]').attributes('disabled')).toBeDefined()
    await input.setValue('Do-Not-Redeem')
    await wrapper.get('button[aria-label="redeem.clearCode"]').trigger('click')
    expect(input.element.value).toBe('')
    expect(redeem).not.toHaveBeenCalled()
    wrapper.unmount()
  })

  it('uses the site contacts for the Bolt support bar as well as the original instructions', async () => {
    const contact = 'QQ:123456789   QQ群：987654321'
    getPublicSettings.mockResolvedValueOnce({ contact_info: contact })
    const wrapper = await mountPage()
    const bar = wrapper.get('.redeem-ticket + .redeem-contact')
    expect(wrapper.find('.redeem-contact + .bolt-activity').exists()).toBe(true)
    const links = bar.findAll('a')
    expect(links).toHaveLength(2)
    expect(links[0].text()).toContain('123456789')
    expect(links[0].attributes('href')).toBe('tencent://message/?uin=123456789&Site=&Menu=yes')
    expect(links[1].text()).toContain('987654321')
    expect(links[1].attributes('href')).toContain('uin=987654321&card_type=group')
    expect(wrapper.get('#redeem-rules').text()).toContain(contact)
    for (const theme of ['drift', 'classic', 'bolt'] as const) {
      selectSkin(theme)
      await flushPromises()
      expect(wrapper.find('.redeem-contact').exists()).toBe(theme === 'bolt')
      expect(wrapper.get('#redeem-rules').text()).toContain(contact)
    }
    expect(getPublicSettings).toHaveBeenCalledOnce()
    wrapper.unmount()
  })

  it.each([
    ['QQ：10101010', '10101010'],
    ['QQ群: 20202020', '20202020'],
  ])('only shows the configured contact for %s', async (contact, number) => {
    getPublicSettings.mockResolvedValueOnce({ contact_info: contact })
    const wrapper = await mountPage()
    const links = wrapper.findAll('.redeem-contact a')
    expect(links).toHaveLength(1)
    expect(links[0].attributes('href')).toContain('uin=' + number)
    wrapper.unmount()
  })

  it('does not show a placeholder contact or an empty bar when no contact is set', async () => {
    getPublicSettings.mockResolvedValueOnce({ contact_info: '  ' })
    const wrapper = await mountPage()
    expect(wrapper.find('.redeem-contact').exists()).toBe(false)
    expect(wrapper.find('.redeem-ticket + .bolt-activity').exists()).toBe(true)
    wrapper.unmount()
  })

  it('keeps the draft and masks history codes across themes without requesting another page', async () => {
    getHistory.mockResolvedValueOnce({ total: 2, items: [
      { id: 1, type: 'admin_balance', code: 'ADMIN-PRIVATE', value: -2, notes: 'Adjustment note' },
      { id: 2, type: 'subscription', code: 'FIRST-8-PRIVATE', value: 30, validity_days: 30, group: { name: 'Pro group' } },
    ] })
    const wrapper = await mountPage()
    await wrapper.get('#code').setValue('Keep-MixedCase')
    for (const theme of ['bolt', 'drift', 'classic', 'bolt'] as const) {
      selectSkin(theme)
      await flushPromises()
      expect(wrapper.find('.redeem-ticket').exists()).toBe(theme === 'bolt')
      expect(wrapper.get<HTMLInputElement>('#code').element.value).toBe('Keep-MixedCase')
      expect(wrapper.text()).toContain('FIRST-8-...')
      expect(wrapper.text()).not.toContain('PRIVATE')
      expect(wrapper.text()).toContain('redeem.adminAdjustment')
      expect(wrapper.text()).toContain('Adjustment note')
      expect(wrapper.text()).toContain('Pro group')
    }
    expect(getHistory).toHaveBeenCalledOnce()
    expect(getPublicSettings).toHaveBeenCalledOnce()
    expect(redeem).not.toHaveBeenCalled()
    wrapper.unmount()
  })

  it('locks the form and paging during submission and keeps the next redemption available', async () => {
    let resolveRedeem!: (value: unknown) => void
    redeem.mockImplementationOnce(() => new Promise(resolve => { resolveRedeem = resolve }))
    getHistory.mockResolvedValue({ items: [], total: 40 })
    const wrapper = await mountPage()
    await wrapper.get('#code').setValue(' Mixed-Case ')
    await wrapper.get('form').trigger('submit')
    expect(redeem).toHaveBeenCalledWith('Mixed-Case')
    for (const selector of ['#code', '.clear-code', 'button[type="submit"]', 'select', '.page-controls button:last-child']) {
      expect(wrapper.get(selector).attributes('disabled')).toBeDefined()
    }
    resolveRedeem({ type: 'balance', value: 20, new_balance: 30, message: 'Code applied' })
    await flushPromises()
    const submit = wrapper.get('button[type="submit"]')
    expect(submit.text()).toContain('redeem.redeemSuccess')
    expect(wrapper.text()).toContain('$30.00')
    await wrapper.get('[aria-label="velora.hide"]').trigger('click')
    expect(balanceMasked.value).toBe(true)
    expect(wrapper.text()).not.toContain('$30.00')
    expect(wrapper.text()).not.toContain('$10.00')
    await wrapper.get('#code').setValue('Next-Code')
    expect(submit.text()).toContain('redeem.redeemNow')
    expect(submit.attributes('disabled')).toBeUndefined()
    expect(wrapper.text()).toContain('Code applied')
    expect(redeem).toHaveBeenCalledOnce()
    wrapper.unmount()
  })

  it.each(['balance', 'concurrency', 'subscription'])(
    'keeps a successful %s redemption when profile refresh fails', async (type) => {
      redeem.mockResolvedValue({ type, value: 20, message: 'Code applied' })
      refreshUser.mockRejectedValue({ status: 503, message: 'Service unavailable' })
      getHistory.mockResolvedValueOnce({ items: [], total: 0 }).mockResolvedValueOnce({ total: 1, items: [{
        id: 1, code: 'REDEEM-CODE', type, value: 20, used_at: '2026-03-08T00:00:00Z',
      }] })

      const wrapper = await submitCode()

      expect(redeem).toHaveBeenCalledWith('REDEEM-CODE')
      expect(showError).not.toHaveBeenCalled()
      expect(showWarning).toHaveBeenCalledWith('redeem.userRefreshFailed')
      expect(showSuccess).toHaveBeenCalledWith('redeem.codeRedeemSuccess')
      expect(wrapper.text()).toContain('Code applied')
      expect(wrapper.text()).not.toContain('redeem.failedToRedeem')
      expect((wrapper.get('input#code').element as HTMLInputElement).value).toBe('')
      expect((wrapper.get('input#code').element as HTMLInputElement).disabled).toBe(false)
      expect(getHistory).toHaveBeenCalledTimes(2)
      expect(wrapper.text()).toContain('REDEEM-C...')
      if (type === 'subscription') {
        expect(fetchActiveSubscriptions).toHaveBeenCalledWith(true)
      } else {
        expect(fetchActiveSubscriptions).not.toHaveBeenCalled()
      }
      wrapper.unmount()
    }
  )

  it('pages on the server, changes size, and resets page and total after redeeming', async () => {
    getHistory.mockResolvedValue({ items: [], total: 101 })
    const wrapper = mount(RedeemView, {
      global: { stubs: { RouterLink: true, AppLayout: { template: '<div><slot /></div>' }, Icon: true } },
    })
    await flushPromises()
    const button = (text: string) => wrapper.findAll('button').find(b => b.text() === text)!
    expect(getHistory).toHaveBeenLastCalledWith(1, 20)
    expect(button('pagination.previous').attributes('disabled')).toBeDefined()
    await button('pagination.next').trigger('click')
    await flushPromises()
    expect(getHistory).toHaveBeenLastCalledWith(2, 20)
    await button('pagination.previous').trigger('click')
    await flushPromises()
    expect(getHistory).toHaveBeenLastCalledWith(1, 20)
    expect(wrapper.findAll('select option').map(o => o.text())).toEqual(['20', '50', '100'])
    await wrapper.get('select').setValue('50')
    await flushPromises()
    expect(getHistory).toHaveBeenLastCalledWith(1, 50)
    await wrapper.get('select').setValue('100')
    await flushPromises()
    await button('pagination.next').trigger('click')
    await flushPromises()
    expect(getHistory).toHaveBeenLastCalledWith(2, 100)
    expect(button('pagination.next').attributes('disabled')).toBeDefined()
    getHistory.mockResolvedValue({ items: [], total: 102 })
    await wrapper.get('input#code').setValue('NEW-CODE')
    await wrapper.get('form').trigger('submit')
    await flushPromises()
    expect(getHistory).toHaveBeenLastCalledWith(1, 100)
    expect(wrapper.text()).toContain('102')
    expect(button('pagination.previous').attributes('disabled')).toBeDefined()
    wrapper.unmount()
  })

  it('restores the loaded size and keeps rows and navigation usable after a size request fails', async () => {
    const item = { id: 1, code: 'OLD-ROWS', type: 'balance', value: 20, used_at: '2026-03-08T00:00:00Z' }
    getHistory.mockResolvedValue({ items: [item], total: 61 })
    const wrapper = mount(RedeemView, {
      global: { stubs: { RouterLink: true, AppLayout: { template: '<div><slot /></div>' }, Icon: true } },
    })
    await flushPromises()
    const button = (text: string) => wrapper.findAll('button').find(b => b.text() === text)!
    await button('pagination.next').trigger('click')
    await flushPromises()
    let rejectRequest!: (error: Error) => void
    getHistory.mockImplementationOnce(() => new Promise((_resolve, reject) => { rejectRequest = reject }))
    await wrapper.get('select').setValue('50')
    expect(getHistory).toHaveBeenLastCalledWith(1, 50)
    expect(button('pagination.next').attributes('disabled')).toBeDefined()
    rejectRequest(new Error('Network error'))
    await flushPromises()
    expect(wrapper.get('select').element.value).toBe('20')
    expect(wrapper.text()).toContain('OLD-ROWS')
    expect(wrapper.text()).toContain('61')
    expect(button('pagination.previous').attributes('disabled')).toBeUndefined()
    expect(button('pagination.next').attributes('disabled')).toBeUndefined()
    expect(showError).toHaveBeenCalledWith('redeem.historyLoadFailed')
    await button('pagination.next').trigger('click')
    await flushPromises()
    expect(getHistory).toHaveBeenLastCalledWith(3, 20)
    await wrapper.get('select').setValue('50')
    await flushPromises()
    expect(getHistory).toHaveBeenLastCalledWith(1, 50)
    expect(wrapper.get('select').element.value).toBe('50')
    expect(button('pagination.previous').attributes('disabled')).toBeDefined()
    wrapper.unmount()
  })

  it.each(['success', 'failure'])('ignores a stale history %s after a newer size request succeeds', async (outcome) => {
    let resolveOld!: (value: unknown) => void
    let rejectOld!: (error: Error) => void
    getHistory.mockImplementationOnce(() => new Promise((resolve, reject) => {
      resolveOld = resolve
      rejectOld = reject
    }))
    const wrapper = mount(RedeemView, {
      global: { stubs: { RouterLink: true, AppLayout: { template: '<div><slot /></div>' }, Icon: true } },
    })
    getHistory.mockResolvedValue({ items: [{
      id: 2, code: 'NEW-ROWS', type: 'balance', value: 30, used_at: '2026-03-08T00:00:00Z',
    }], total: 61 })
    // Force overlapping requests to exercise responses arriving out of order.
    await wrapper.get('select').setValue('50')
    await flushPromises()
    const button = (text: string) => wrapper.findAll('button').find(b => b.text() === text)!
    await button('pagination.next').trigger('click')
    await flushPromises()
    expect(getHistory).toHaveBeenLastCalledWith(2, 50)
    if (outcome === 'success') {
      resolveOld({ items: [], total: 0 })
    } else {
      rejectOld(new Error('Stale network error'))
    }
    await flushPromises()
    expect(wrapper.get('select').element.value).toBe('50')
    expect(wrapper.text()).toContain('NEW-ROWS')
    expect(wrapper.text()).toContain('61')
    expect(button('pagination.previous').attributes('disabled')).toBeUndefined()
    expect(button('pagination.next').attributes('disabled')).toBeDefined()
    expect(wrapper.get('select').attributes('disabled')).toBeUndefined()
    expect(showError).not.toHaveBeenCalled()
    await button('pagination.previous').trigger('click')
    await flushPromises()
    expect(getHistory).toHaveBeenLastCalledWith(1, 50)
    wrapper.unmount()
  })

  it('disables both paging buttons for empty history', async () => {
    const wrapper = await submitCode()
    for (const button of wrapper.findAll('button').filter(b => b.text().startsWith('pagination.'))) {
      expect(button.attributes('disabled')).toBeDefined()
    }
    wrapper.unmount()
  })

  it('finishes normally without a warning when profile refresh succeeds', async () => {
    const wrapper = await submitCode()

    expect(refreshUser).toHaveBeenCalledOnce()
    expect(showWarning).not.toHaveBeenCalled()
    expect(showError).not.toHaveBeenCalled()
    expect(showSuccess).toHaveBeenCalledWith('redeem.codeRedeemSuccess')
    expect((wrapper.get('input#code').element as HTMLInputElement).value).toBe('')
    wrapper.unmount()
  })

  it('preserves the existing subscription refresh warning after successful redemption', async () => {
    redeem.mockResolvedValue({ type: 'subscription', value: 20, message: 'Code applied' })
    fetchActiveSubscriptions.mockRejectedValue(new Error('Network Error'))
    const wrapper = await submitCode()

    expect(showWarning).toHaveBeenCalledWith('redeem.subscriptionRefreshFailed')
    expect(showError).not.toHaveBeenCalled()
    expect(showSuccess).toHaveBeenCalledWith('redeem.codeRedeemSuccess')
    expect(getHistory).toHaveBeenCalledTimes(2)
    wrapper.unmount()
  })

  it('keeps the code and reports failure when the redemption request itself fails', async () => {
    redeem.mockRejectedValue({ response: { data: { detail: 'Invalid code' } } })
    const wrapper = await submitCode()

    expect(showError).toHaveBeenCalledWith('redeem.redeemFailed')
    expect(wrapper.text()).toContain('Invalid code')
    expect(wrapper.text()).not.toContain('Code applied')
    expect((wrapper.get('input#code').element as HTMLInputElement).value).toBe(' REDEEM-CODE ')
    expect(refreshUser).not.toHaveBeenCalled()
    expect(fetchActiveSubscriptions).not.toHaveBeenCalled()
    expect(getHistory).toHaveBeenCalledOnce()
    expect(showSuccess).not.toHaveBeenCalled()
    expect(showWarning).not.toHaveBeenCalled()
    wrapper.unmount()
  })
})
