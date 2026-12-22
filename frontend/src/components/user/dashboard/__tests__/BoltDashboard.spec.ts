import { mount, RouterLinkStub } from '@vue/test-utils'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { nextTick, ref } from 'vue'
import { selectSkin } from '@/composables/appearance'
import type { ModelStat, TrendDataPoint } from '@/types'
import { calendarDays, modelShares, trendSeries } from '../usageMetrics'
import UserDashboardCharts from '../UserDashboardCharts.vue'
import UserDashboardQuickActions from '../UserDashboardQuickActions.vue'

// jsdom has no canvas. Exercise the actual view model and stub only the chart renderers.
vi.mock('vue-chartjs', () => ({
  Line: { template: '<div data-chart="line" />' },
  Bar: { template: '<div data-chart="bar" />' },
  Doughnut: { template: '<div />' },
}))
const batchEnabled = ref(false)
vi.mock('@/composables/useBatchImageAccess', () => ({
  useBatchImageAccess: () => ({ canUseBatchImage: batchEnabled, refreshBatchImageAccess: vi.fn() }),
}))
vi.mock('vue-i18n', async (importOriginal) => ({
  ...(await importOriginal<typeof import('vue-i18n')>()),
  useI18n: () => ({ locale: ref('zh'), t: (key: string, params?: { value?: string }) => params?.value || key }),
}))

const usage = {
  requests: 6,
  total_tokens: 100,
  input_tokens: 50,
  output_tokens: 25,
  cache_creation_tokens: 10,
  cache_read_tokens: 15,
  actual_cost: 0.5,
  cost: 1,
}
const trend: TrendDataPoint[] = [{ date: '2026-03-08', ...usage }]
const models: ModelStat[] = [
  { ...usage, model: 'A', requests: 5, total_tokens: 30, actual_cost: 0.5 },
  { ...usage, model: 'B', requests: 1, total_tokens: 70, actual_cost: 0 },
]

function renderCharts() {
  return mount(UserDashboardCharts, {
    props: {
      loading: false,
      startDate: '2026-03-07',
      endDate: '2026-03-09',
      granularity: 'day',
      trend,
      models,
    },
    global: {
      stubs: { TokenUsageTrend: true, teleport: true, Select: true },
    },
  })
}

describe('Bolt dashboard', () => {
  beforeEach(() => {
    selectSkin('bolt')
  })

  it('fills sparse calendar buckets and counts inclusive days, including over a DST boundary', () => {
    expect(calendarDays('2026-03-07', '2026-03-09')).toBe(3)
    expect(
      trendSeries(trend, 'requests', '2026-03-07', '2026-03-09', false).map((row) => row.value),
    ).toEqual([0, 6, 0])
    const hourly = trendSeries(
      [{ ...usage, date: '2026-03-08 05:00' }],
      'actual_cost',
      '2026-03-08',
      '2026-03-08',
      true,
    )
    expect(hourly).toHaveLength(24)
    expect(hourly[5].value).toBe(0.5)
    expect(trendSeries([], 'requests', '2026-03-07', '2026-03-09', false)).toEqual([])
    expect(modelShares([models[1]], 'actual_cost')).toEqual([])
  })

  it('switches the total, daily average, chart style and sorted model shares together', async () => {
    const wrapper = renderCharts()
    const buttons = wrapper.findAll('.segments button')
    expect(wrapper.get('.trend-summary strong').text()).toBe('6')
    expect(wrapper.get('.average').text()).toContain('2 ')
    expect(wrapper.get('.model-list li').text()).toContain('A')
    await buttons[1].trigger('click')
    expect(wrapper.get('.trend-summary strong').text()).toBe('100')
    expect(wrapper.get('.model-list li').text()).toContain('B')
    expect(wrapper.get('.model-list li b').text()).toBe('70%')
    await buttons[2].trigger('click')
    expect(wrapper.get('.trend-summary strong').text()).toBe('$0.50')
    expect(wrapper.get('.average').text()).toBe('$0.17')
    expect(wrapper.findAll('.model-list li')).toHaveLength(1)
    expect(wrapper.find('[data-chart="line"]').exists()).toBe(true)
    await wrapper.get('.chart-modes button:last-child').trigger('click')
    expect(wrapper.find('[data-chart="bar"]').exists()).toBe(true)
    expect(wrapper.get('.chart-modes button:last-child').attributes('aria-pressed')).toBe('true')
    await wrapper.setProps({ trend: [], models: [] })
    expect(wrapper.find('.trend-summary').exists()).toBe(false)
    expect(wrapper.find('.model-ring').exists()).toBe(false)
    wrapper.unmount()
  })

  it.each(['bolt', 'drift'] as const)('offers all dates in the %s toolbar before opening usage details', async theme => {
    selectSkin(theme)
    const wrapper = renderCharts()
    try {
      const trigger = wrapper.get('.date-picker-trigger')
      expect(trigger.attributes('data-range-theme')).toBe(theme)
      expect(wrapper.find('#usage-filters').exists()).toBe(false)
      await trigger.trigger('click')
      const presets = wrapper.findAll('.date-picker-preset')
      expect(presets).toHaveLength(8)
      expect(presets[2].text()).toBe('dates.sinceYesterday')
      await presets.find(p => p.text() === 'dates.last30Days')!.trigger('click')
      expect(wrapper.emitted('dateRangeChange')).toBeUndefined()
      await wrapper.get('.date-picker-apply').trigger('click')
      const start = wrapper.emitted<[string]>('update:startDate')![0][0]
      const end = wrapper.emitted<[string]>('update:endDate')![0][0]
      expect(calendarDays(start, end)).toBe(30)
      expect(wrapper.emitted('update:granularity')).toEqual([['day']])
      expect(wrapper.emitted('dateRangeChange')).toHaveLength(1)
      await trigger.trigger('click')
      await wrapper.get('.date-picker-preset').trigger('click')
      await wrapper.get('.date-picker-apply').trigger('click')
      expect(wrapper.emitted('update:granularity')?.at(-1)).toEqual(['hour'])
      expect(wrapper.emitted('dateRangeChange')).toHaveLength(2)
      await wrapper.get('[aria-controls="usage-filters usage-breakdown"]').trigger('click')
      expect(wrapper.findAll('.date-picker-trigger')).toHaveLength(1)
      expect(wrapper.findAll('#usage-breakdown tbody tr')).toHaveLength(2)
      if (theme === 'bolt') expect(wrapper.get('.period-totals').text()).toContain('$1.0000')
    } finally {
      wrapper.unmount()
    }
  })

  it('always shows the original filters and charts on Classic without expanding other themes', async () => {
    const wrapper = renderCharts()
    selectSkin('classic')
    await nextTick()
    expect(wrapper.find('.trend-grid').exists()).toBe(false)
    expect(wrapper.find('.bolt-grid').exists()).toBe(false)
    expect(wrapper.find('#usage-filters').exists()).toBe(true)
    expect(wrapper.get('#usage-filters .date-picker-trigger').attributes('data-range-theme')).toBeUndefined()
    expect(wrapper.findAll('#usage-breakdown tbody tr')).toHaveLength(2)
    selectSkin('drift')
    await nextTick()
    expect(wrapper.find('.pixel-trends').exists()).toBe(true)
    expect(wrapper.find('.px-models').exists()).toBe(true)
    expect(wrapper.find('#usage-breakdown').exists()).toBe(false)
    wrapper.unmount()
  })

  it('uses actual destinations and respects batch image permissions under all themes', async () => {
    const wrapper = mount(UserDashboardQuickActions, {
      global: { stubs: { RouterLink: RouterLinkStub } },
    })
    const links = () => wrapper.findAllComponents(RouterLinkStub).map((link) => link.props('to'))
    expect(links()).toEqual(['/keys?create=1', '/usage', '/redeem'])
    batchEnabled.value = true
    await nextTick()
    expect(links()).toContain('/batch-image')
    selectSkin('drift')
    await nextTick()
    expect(links()).toContain('/batch-image')
    expect(wrapper.find('.shortcut-hero').exists()).toBe(false)
    selectSkin('classic')
    await nextTick()
    expect(links()).toContain('/batch-image')
    batchEnabled.value = false
    await nextTick()
    expect(links()).not.toContain('/batch-image')
    selectSkin('bolt')
    wrapper.unmount()
  })
})
