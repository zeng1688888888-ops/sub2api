import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { enableAutoUnmount, flushPromises, mount, RouterLinkStub } from '@vue/test-utils'
import { createI18n } from 'vue-i18n'
import { selectSkin } from '@/composables/appearance'
import { calendarMonth, wheelSectors } from '@/utils/checkin'
import zh from '@/i18n/locales/zh'
import CheckinView from '../CheckinView.vue'
import AdminCheckinView from '../../admin/CheckinView.vue'

const { api, app, auth } = vi.hoisted(() => ({
  api: { getCalendar: vi.fn(), claimToday: vi.fn(), getCheckinReport: vi.fn(), saveCheckinRules: vi.fn() },
  app: { cachedPublicSettings: { qq_club_enabled: true }, showError: vi.fn(), showInfo: vi.fn(), showSuccess: vi.fn() },
  auth: { refreshUser: vi.fn() }
}))
vi.mock('@/api/checkin', () => api)
vi.mock('@/stores/app', () => ({ useAppStore: () => app }))
vi.mock('@/stores/auth', () => ({ useAuthStore: () => auth }))

const rules = {
  enabled: true, min_cents: 1, max_cents: 5, min_recharge_cents: 0, monthly_cap_cents: 0, daily_budget_cents: 0,
  milestones: [{ days: 3, cents: 10 }, { days: 7, cents: 30 }, { days: 15, cents: 50 }, { days: 30, cents: 300 }]
}
const calendar = {
  today: '2026-01-03', month: '2026-01', streak: 2, checked_today: false, recharge_shortfall_cents: 0, total_cents: 5, days: 2,
  rules, entries: [{ date: '2026-01-02', streak: 2, base_cents: 2, bonus_cents: 0, source: 'qq', limited: false }]
}
const entry = { date: '2026-01-03', streak: 3, base_cents: 5, bonus_cents: 10, source: 'web', limited: false }
const signed = { ...calendar, checked_today: true, total_cents: 20, streak: 3, entries: [entry, ...calendar.entries] }
const off = { ...calendar, rules: { ...rules, enabled: false } }
const locked = { ...calendar, rules: { ...rules, min_recharge_cents: 500 }, recharge_shortfall_cents: 201 }
const report = {
  today: calendar.today, date: calendar.today, rules, count: 1, spent_cents: 15, more: false,
  entries: [{ ...entry, user_id: 7, username: '小明', email: 'alice@example.org' }],
}
const global = () => ({
  plugins: [createI18n({ legacy: false, locale: 'zh', messages: { zh } })],
  stubs: { RouterLink: RouterLinkStub, AppLayout: { template: '<main><slot /></main>' }, TotpStepUpDialog: true },
})

enableAutoUnmount(afterEach)
beforeEach(() => {
  vi.resetAllMocks()
  auth.refreshUser.mockResolvedValue({})
  api.getCalendar.mockResolvedValue(structuredClone(calendar))
  api.getCheckinReport.mockResolvedValue(structuredClone(report))
  app.cachedPublicSettings.qq_club_enabled = true
})
afterEach(() => {
  vi.useRealTimers()
  selectSkin('bolt')
})

describe('Daily check-in', () => {
  it('opens the history in a dialog even at the end of the page and lets users change months', async () => {
    const view = mount(CheckinView, { global: global() })
    await flushPromises()
    await view.get('.stats button').trigger('click')
    await flushPromises()
    const popup = document.body.querySelector<HTMLElement>('[role="dialog"]')!
    expect(popup.textContent).toContain('签到明细 · 2026-01')
    expect(popup.querySelector('tbody')?.textContent).toContain('2026-01-02')
    expect(popup.querySelector('tbody')?.textContent).toContain('QQ 群')
    api.getCalendar.mockResolvedValueOnce({ ...calendar, month: '2025-12', entries: [] })
    popup.querySelector<HTMLButtonElement>('.months button')!.click()
    await flushPromises()
    expect(api.getCalendar).toHaveBeenLastCalledWith('2025-12')
    expect(popup.textContent).toContain('签到明细 · 2025-12')
    expect(popup.textContent).toContain('本月暂无签到记录')
    expect(view.get('.calendar .months').text()).toContain('2025-12')
    popup.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape', bubbles: true }))
    await vi.waitFor(() => expect(document.body.querySelector('.history-popup')).toBeNull())
    expect(api.claimToday).not.toHaveBeenCalled()
  })

  it('locks the button and wheel until a recharge qualifies, without consuming a spin', async () => {
    api.getCalendar.mockResolvedValueOnce(structuredClone(locked))
    const view = mount(CheckinView, { global: global() })
    await flushPromises()
    expect(view.get('.hero').text()).toContain('累计充值满 $5.00 即可签到')
    expect(view.get('.hero').text()).toContain('还差 $2.01')
    expect(view.find('.claim').exists()).toBe(false)
    expect(view.get('.hub').attributes('disabled')).toBeDefined()
    expect(view.text()).not.toContain('今日可领')
    await view.get('.hub').trigger('click')
    api.getCalendar.mockResolvedValueOnce({ ...locked, recharge_shortfall_cents: 0 })
    await view.get('.spin-btn').trigger('click')
    await flushPromises()
    expect(api.claimToday).not.toHaveBeenCalled()
    expect(view.find('.claim').exists()).toBe(true)
    expect(view.get('.hub').attributes('disabled')).toBeUndefined()
    await view.get('.rules-btn').trigger('click')
    expect(document.body.querySelector('.checkin-rules')?.textContent).toContain('累计充值满 $5.00')
  })

  it('refreshes eligibility on a server refusal after a rule change', async () => {
    const view = mount(CheckinView, { global: global() })
    await flushPromises()
    api.claimToday.mockRejectedValueOnce({ reason: 'CHECKIN_RECHARGE_REQUIRED' })
    api.getCalendar.mockResolvedValueOnce(structuredClone(locked))
    await view.get('.claim').trigger('click')
    await flushPromises()
    expect(app.showInfo).toHaveBeenCalledWith(expect.stringContaining('未达到签到门槛'))
    expect(app.showError).not.toHaveBeenCalled()
    expect(view.find('.claim').exists()).toBe(false)
    expect(view.get('.hero').text()).toContain('还差 $2.01')
    expect(document.body.querySelector('.checkin-result')).toBeNull()
  })

  it('uses the server base award for the pointer and itemizes the bonus separately', async () => {
    const view = mount(CheckinView, { global: global() })
    await flushPromises()
    const sectors = view.findAll('.wheel-sector')
    expect(sectors).toHaveLength(10)
    for (const amount of ['0.01', '0.02', '0.03', '0.04', '0.05']) {
      expect(sectors.filter(s => s.text() === `$${amount}`)).toHaveLength(2)
    }
    const hit = { ...entry, base_cents: 3 }
    api.getCalendar.mockResolvedValueOnce({ ...signed, entries: [hit], total_cents: 18 })
    api.claimToday.mockResolvedValueOnce({ ...hit, already_checked_in: false, total_reward_cents: 13 })
    await view.get('.hub').trigger('click')
    await flushPromises()
    expect(api.claimToday).toHaveBeenCalledWith()
    const angle = Number(view.get('.wheel-disc').attributes('style')?.match(/rotate\(-([\d.]+)deg\)/)?.[1])
    expect(sectors.find(s => s.attributes('transform') === `rotate(${angle})`)?.text()).toBe('$0.03')
    const result = document.body.querySelector('.checkin-result')?.textContent
    expect(result).toContain('+$0.13')
    expect(result).toContain('日常奖励 $0.03')
    expect(result).toContain('连签奖励 $0.10')
    expect(view.find('.hub').exists()).toBe(false)
  })

  it('does not point at a prize after the budget is exhausted', async () => {
    const view = mount(CheckinView, { global: global() })
    await flushPromises()
    const noReward = { ...entry, base_cents: 0, bonus_cents: 0, limited: true }
    api.claimToday.mockResolvedValueOnce({ ...noReward, already_checked_in: false, total_reward_cents: 0 })
    api.getCalendar.mockResolvedValueOnce({ ...signed, entries: [noReward], total_cents: 5 })
    await view.get('.claim').trigger('click')
    await flushPromises()
    expect(view.find('.wheel-needle').exists()).toBe(false)
    expect(view.get('.hero').text()).toContain('奖励已达上限')
    expect(document.body.querySelector('.checkin-result')).toBeNull()
  })

  it('locks both buttons until the server-directed spin finishes', async () => {
    const view = mount(CheckinView, { global: global() })
    await flushPromises()
    let finish!: () => void
    const finished = new Promise<void>(resolve => { finish = resolve })
    const animate = vi.fn(() => ({ finished }))
    Object.defineProperty(view.get('.wheel-disc').element, 'animate', { value: animate })
    const visible = vi.spyOn(document, 'hidden', 'get').mockReturnValue(false)
    const media = vi.spyOn(window, 'matchMedia').mockReturnValue({ matches: false } as MediaQueryList)
    try {
      api.claimToday.mockResolvedValueOnce({ ...entry, already_checked_in: false, total_reward_cents: 15 })
      api.getCalendar.mockResolvedValueOnce(structuredClone(signed))
      await view.get('.claim').trigger('click')
      await flushPromises()
      expect(animate).toHaveBeenCalledOnce()
      expect(view.get('.hub').attributes('disabled')).toBeDefined()
      expect(view.get('.claim').attributes('disabled')).toBeDefined()
      expect(document.body.querySelector('.checkin-result')).toBeNull()
      finish()
      await flushPromises()
      expect(document.body.querySelector('.checkin-result')?.textContent).toContain('+$0.15')
      expect(api.claimToday).toHaveBeenCalledOnce()
    } finally {
      finish()
      media.mockRestore()
      visible.mockRestore()
    }
  })

  it('covers the full payout range with equal angular space per cent', () => {
    expect(wheelSectors(0, 5)).toEqual([])
    expect(wheelSectors(5, 4)).toEqual([])
    for (const count of [1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 19, 20, 21, 37, 1000000]) {
      const sectors = wheelSectors(1, count)
      expect(sectors.length).toBeLessThanOrEqual(10)
      expect(sectors.reduce((sum, s) => sum + s.width, 0)).toBeCloseTo(360)
      sectors.forEach((s, index) => {
        const next = sectors[(index + 1) % sectors.length]
        expect(s.angle + s.width / 2).toBeCloseTo((next.angle || 360) - next.width / 2)
      })
      if (count > 10) {
        let start = 1
        for (const s of sectors) {
          expect(s.low).toBe(start)
          expect(s.width / (s.high - s.low + 1)).toBeCloseTo(360 / count)
          start = s.high + 1
        }
        expect(start).toBe(count + 1)
      } else {
        for (let k = 1; k <= count; k++) {
          expect(sectors.filter(s => s.low === k && s.high === k)).toHaveLength(sectors.length / count)
        }
      }
    }
  })

  it.each(['classic', 'bolt', 'drift'] as const)('credits once and refreshes the calendar and wallet in %s', async (skin) => {
    selectSkin(skin)
    const view = mount(CheckinView, { global: global() })
    await flushPromises()
    expect(view.findAll('.day')).toHaveLength(31)
    expect(view.findAll('.day.signed')).toHaveLength(1)
    expect(view.text()).toContain('$0.01 ～ $0.05')
    expect(view.get('ol').text()).toContain('+$3.00')
    expect(view.get('.history').text()).toContain('QQ 群')
    expect(view.getComponent(RouterLinkStub).props('to')).toBe('/qq-binding')
    api.getCalendar.mockResolvedValueOnce(structuredClone(signed))
    api.claimToday.mockResolvedValue({ ...entry, already_checked_in: false, total_reward_cents: 15 })
    await Promise.all([view.get('.claim').trigger('click'), view.get('.claim').trigger('click')])
    await flushPromises()
    expect(api.claimToday).toHaveBeenCalledOnce()
    expect(auth.refreshUser).toHaveBeenCalledOnce()
    expect(view.get('.claim').attributes('disabled')).toBeDefined()
    expect(view.get('.today').text()).toContain('$0.15')
    expect(view.get('.hero').text()).toContain('今日已到账 $0.15')
    expect(view.get('.stats').text()).toContain('$0.20')
    expect(view.findAll('.reached')).toHaveLength(1)
  })

  it('shows the closed notice and updates when the admin reopens, including without QQ', async () => {
    vi.useFakeTimers({ toFake: ['setInterval', 'clearInterval'] })
    app.cachedPublicSettings.qq_club_enabled = false
    api.getCalendar.mockResolvedValueOnce(structuredClone(off))
    const view = mount(CheckinView, { global: global() })
    await flushPromises()
    expect(view.text()).toContain('签到功能暂未开启。')
    expect(view.find('.claim').exists()).toBe(false)
    expect(view.findComponent(RouterLinkStub).exists()).toBe(false)
    await vi.advanceTimersByTimeAsync(30000)
    await flushPromises()
    expect(view.find('.claim').exists()).toBe(true)
    api.claimToday.mockRejectedValueOnce({ reason: 'CHECKIN_DISABLED' })
    api.getCalendar.mockResolvedValueOnce(structuredClone(off))
    await view.get('.claim').trigger('click')
    await flushPromises()
    expect(app.showInfo).toHaveBeenCalledWith('签到功能暂未开启。')
    expect(view.find('.claim').exists()).toBe(false)
    expect(app.showSuccess).not.toHaveBeenCalled()
  })

  it('never reports a second reward after a QQ claim and handles a failed initial request', async () => {
    api.getCalendar.mockRejectedValueOnce(new Error('offline'))
    const view = mount(CheckinView, { global: global() })
    await flushPromises()
    expect(view.find('.claim').exists()).toBe(false)
    await view.get('.retry button').trigger('click')
    await flushPromises()
    api.claimToday.mockResolvedValueOnce({ already_checked_in: true, streak: 3, total_reward_cents: 0 })
    api.getCalendar.mockResolvedValueOnce(structuredClone(signed))
    await view.get('.claim').trigger('click')
    await flushPromises()
    expect(app.showInfo).toHaveBeenCalledWith('今日已签到')
    expect(app.showSuccess).not.toHaveBeenCalled()
    expect(view.get('.claim').attributes('disabled')).toBeDefined()
  })

  it('uses server month labels for leap years and year boundaries', async () => {
    expect(calendarMonth('2024-02')).toEqual({ label: '2024-02', days: 29, blanks: 3 })
    const view = mount(CheckinView, { global: global() })
    await flushPromises()
    api.getCalendar.mockResolvedValueOnce({ ...calendar, month: '2025-12', entries: [] })
    await view.get('[aria-label="上个月"]').trigger('click')
    await flushPromises()
    expect(api.getCalendar).toHaveBeenLastCalledWith('2025-12')
    expect(view.get('.history').text()).toContain('本月暂无签到记录')
    await view.get('.foot button').trigger('click')
    await flushPromises()
    expect(api.getCalendar).toHaveBeenLastCalledWith(undefined)
  })
})

describe('Check-in administration', () => {
  it('does not overwrite a threshold if a previous server returned outdated rules', async () => {
    api.getCheckinReport.mockResolvedValueOnce({ ...report, date: undefined, rules: { ...rules, min_recharge_cents: undefined } })
    const view = mount(AdminCheckinView, { global: global() })
    await flushPromises()
    expect(view.get('.version-notice').text()).toContain('请更新后端')
    expect(view.get('.report-filters fieldset').attributes('disabled')).toBeDefined()
    await view.get('.settings').trigger('submit')
    expect(api.saveCheckinRules).not.toHaveBeenCalled()
    await view.get('.refresh').trigger('click')
    await flushPromises()
    expect(view.find('.version-notice').exists()).toBe(false)
    expect(view.get('.settings fieldset').attributes('disabled')).toBeUndefined()
  })

  it('filters by server day and user, retaining filters on pagination and preserving draft settings', async () => {
    const view = mount(AdminCheckinView, { global: global() })
    await flushPromises()
    expect(api.getCheckinReport).toHaveBeenCalledWith(1, {})
    const day = view.get<HTMLInputElement>('[name=date]')
    const user = view.get<HTMLInputElement>('[name=user]')
    expect(day.element.value).toBe(calendar.today)
    expect(day.attributes('max')).toBe(calendar.today)
    expect(view.get('.account').text()).toContain('小明')
    expect(view.get('.account').text()).toContain('alice@example.org')
    expect(view.get('.account').text()).toContain('#7')
    await view.get('[name=min_recharge]').setValue('5.01')
    await day.setValue('2025-12-31')
    await user.setValue('  alice  ')
    const filter = { date: '2025-12-31', user: 'alice' }
    const filtered = { ...report, date: filter.date, count: 21, spent_cents: 101, more: true }
    api.getCheckinReport.mockResolvedValueOnce(structuredClone(filtered))
    await view.get('.report-filters').trigger('submit')
    await flushPromises()
    expect(api.getCheckinReport).toHaveBeenLastCalledWith(1, filter)
    expect(view.get('.summary').text()).toContain('$1.01')
    expect(view.get('.summary').text()).not.toContain('今日签到人数')
    expect(view.get('.summary').text()).toContain('2025-12-31')
    api.getCheckinReport.mockResolvedValueOnce({ ...filtered, more: false })
    await view.findAll('.report button').find(el => el.text() === '下一页')!.trigger('click')
    await flushPromises()
    expect(api.getCheckinReport).toHaveBeenLastCalledWith(2, filter)
    await view.get('.report-filters [type=button]').trigger('click')
    await flushPromises()
    expect(api.getCheckinReport).toHaveBeenLastCalledWith(1, {})
    expect(day.element.value).toBe(calendar.today)
    expect(user.element.value).toBe('')
    expect(view.get('.summary').text()).toContain('今日签到人数')
    expect(view.get<HTMLInputElement>('[name=min_recharge]').element.value).toBe('5.01')
    expect(api.saveCheckinRules).not.toHaveBeenCalled()
  })

  it('previews unsaved fixed and grouped wheel amounts without making a claim', async () => {
    const view = mount(AdminCheckinView, { global: global() })
    await flushPromises()
    expect(view.get('.wheel-preview').text()).toContain('20%')
    expect(view.findAll('.wheel-values span')).toHaveLength(10)
    const min = view.get('[name=min_reward]')
    const max = view.get('[name=max_reward]')
    await min.setValue('0.05')
    expect(view.get('.wheel-preview').text()).toContain('每日奖励 $0.05')
    expect(view.findAll('.wheel-values span').every(el => el.text() === '$0.05')).toBe(true)
    await max.setValue('2.00')
    expect(view.get('.wheel-preview').text()).toContain('按区间显示')
    expect(view.findAll('.wheel-values span').at(-1)?.text()).toContain('$2.00')
    await max.setValue('0.02')
    expect(view.find('.wheel-preview').exists()).toBe(false)
    expect(api.saveCheckinRules).not.toHaveBeenCalled()
    expect(api.claimToday).not.toHaveBeenCalled()
  })

  it('saves the shared switch and exact cents, with no affiliate fields', async () => {
    const view = mount(AdminCheckinView, { global: global() })
    await flushPromises()
    expect(view.get('.summary').text()).toContain('$0.15')
    expect(view.get('tbody').text()).toContain('7')
    await view.get('[role="switch"]').trigger('click')
    await view.get('[name=min_reward]').setValue('0.03')
    await view.get('[name=min_recharge]').setValue('5.01')
    await view.get('[name=daily_budget]').setValue('100.29')
    const updated = { ...rules, enabled: false, min_cents: 3, min_recharge_cents: 501, daily_budget_cents: 10029 }
    api.saveCheckinRules.mockResolvedValueOnce(updated)
    await view.get('form').trigger('submit')
    await flushPromises()
    expect(api.saveCheckinRules).toHaveBeenCalledWith(updated)
    expect(view.get('.rule-state').text()).toBe('已关闭')
    expect(app.showSuccess).toHaveBeenCalledOnce()
  })
  it('rejects invalid ranges, duplicate milestone days and fractional cents', async () => {
    const view = mount(AdminCheckinView, { global: global() })
    await flushPromises()
    const min = view.get('[name=min_reward]')
    const days = view.get('.tiers input')
    const threshold = view.get('[name=min_recharge]')
    for (const amount of ['-1', '0.001', '10000000.01', '']) {
      await threshold.setValue(amount)
      await view.get('.settings').trigger('submit')
      expect(view.find('[role="alert"]').exists()).toBe(true)
    }
    await threshold.setValue('0')
    for (const amount of ['0.06', '0.012']) {
      await min.setValue(amount)
      await view.get('form').trigger('submit')
      expect(view.find('[role="alert"]').exists()).toBe(true)
    }
    await min.setValue('0.01')
    await days.setValue('7')
    await view.get('form').trigger('submit')
    expect(api.saveCheckinRules).not.toHaveBeenCalled()
  })
})
