import { enableAutoUnmount, flushPromises, mount } from '@vue/test-utils'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { selectSkin } from '@/composables/appearance'
import SubscriptionsView from '../SubscriptionsView.vue'

const { list, push } = vi.hoisted(() => ({ list: vi.fn(), push: vi.fn() }))
vi.mock('@/api/subscriptions', () => ({ default: { getMySubscriptions: list } }))
vi.mock('@/stores/app', () => ({ useAppStore: () => ({ cachedPublicSettings: { server_utc_offset: '+08:00' } }) }))
vi.mock('vue-router', () => ({ useRouter: () => ({ push }) }))
vi.mock('vue-i18n', async (original) => ({
  ...(await original<typeof import('vue-i18n')>()), useI18n: () => ({ t: (key: string) => key }),
}))

enableAutoUnmount(afterEach)
afterEach(() => {
  selectSkin('bolt')
  vi.clearAllMocks()
})

async function renderPlans(statuses: string[]) {
  list.mockResolvedValue(statuses.map((status, i) => ({
    id: i + 1, group_id: i + 1, status, starts_at: '2026-01-01T00:00:00Z', expires_at: null,
    daily_usage_usd: 4, weekly_usage_usd: 9, monthly_usage_usd: 15,
    group: {
      name: `Plan ${i + 1}`, platform: 'openai', rate_multiplier: 1.5,
      peak_rate_enabled: true, peak_start: '18:00', peak_end: '20:00', peak_rate_multiplier: 2,
      daily_limit_usd: 10, weekly_limit_usd: 70, monthly_limit_usd: 300,
    },
  })))
  const view = mount(SubscriptionsView, { global: { stubs: {
    AppLayout: { template: '<main><slot name="heading"/><slot /></main>' }, teleport: true, transition: true,
  } } })
  await flushPromises()
  return view
}

describe('Subscription library', () => {
  it.each(['bolt', 'drift'] as const)('keeps every status, limits and renewal in %s', async (skin) => {
    selectSkin(skin)
    const view = await renderPlans(['expired', 'active', 'revoked', 'suspended', 'active'])
    expect(view.findAll('.plan-filters b').map(el => el.text())).toEqual(['2', '1', '1', '1'])
    expect(view.findAll('.plan-card')).toHaveLength(2)
    await view.get('.plan-head button').trigger('click')
    expect(push).toHaveBeenCalledWith({ path: '/purchase', query: { tab: 'subscription', group: '2' } })
    for (const [status, id] of [['expired', 1], ['revoked', 3], ['suspended', 4]]) {
      await view.get(`[data-status=${status}]`).trigger('click')
      expect(view.get('.plan-head').text()).toContain(`Plan ${id}`)
      expect(view.find('.plan-head button').exists()).toBe(false)
    }
    await view.get('.plan-more').trigger('click')
    const details = view.get('.plan-details').text()
    expect(details).toContain('Plan 4')
    expect(details).toContain('18:00-20:00 ×2 (UTC+08:00)')
    for (const limit of ['10.00', '70.00', '300.00']) expect(details).toContain(`$${limit}`)
    await view.get('.modal-header button').trigger('click')
    expect(view.find('.plan-details').exists()).toBe(false)
    expect(list).toHaveBeenCalledTimes(1)
  })

  it('opens a populated tab without active plans and restores the complete list in classic', async () => {
    const view = await renderPlans(['expired', 'suspended'])
    expect(view.get('[data-status=expired]').attributes('aria-pressed')).toBe('true')
    expect(view.findAll('.plan-card')).toHaveLength(1)
    selectSkin('classic')
    await flushPromises()
    expect(view.findAll('.plan-card')).toHaveLength(2)
    expect(view.find('.plan-filters').exists()).toBe(false)
    expect(view.find('.plan-more').exists()).toBe(false)
  })
})
