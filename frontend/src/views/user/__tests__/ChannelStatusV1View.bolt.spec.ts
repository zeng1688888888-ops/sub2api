import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { enableAutoUnmount, flushPromises, mount } from '@vue/test-utils'
import { ref } from 'vue'
import type { UserMonitorView } from '@/api/channelMonitor'
import ChannelStatusV1View from '../ChannelStatusV1View.vue'

const narrow = ref(false)
vi.mock('@vueuse/core', async (importOriginal) => ({
  ...(await importOriginal<typeof import('@vueuse/core')>()),
  useMediaQuery: () => narrow,
}))
const api = vi.hoisted(() => ({ list: vi.fn(), status: vi.fn() }))
const settings = vi.hoisted(() => ({ channel_monitor_enabled: true, channel_monitor_show_quota: false }))
vi.mock('@/api/channelMonitor', () => api)
const skin = ref('bolt')
vi.mock('@/composables/appearance', () => ({
  get skin() {
    return skin
  },
}))
vi.mock('@/stores/app', () => ({
  useAppStore: () => ({ cachedPublicSettings: settings, showError: vi.fn() }),
}))
vi.mock('vue-i18n', async () => ({
  ...(await vi.importActual<typeof import('vue-i18n')>('vue-i18n')),
  useI18n: () => ({ t: (key: string) => key, locale: 'zh' }),
}))

const channel = (id: number): UserMonitorView => ({
  id,
  name: `Channel ${id}`,
  provider: 'openai',
  group_name: 'hidden-tier',
  primary_model: 'main',
  primary_status: id === 1 ? 'failed' : id === 2 ? 'error' : id === 3 ? 'degraded' : 'operational',
  primary_latency_ms: null,
  primary_ping_latency_ms: 35,
  availability_7d: 99,
  extra_models: [{ model: `extra-${id}`, status: 'operational', latency_ms: 123 }],
  timeline: [],
})

function detail(id: number, rate = 95) {
  return {
    id,
    models: [
      {
        model: 'main',
        latest_status: 'operational',
        availability_7d: 99,
        availability_15d: rate,
        availability_30d: 92,
      },
    ],
  }
}

async function openMonitor() {
  const view = mount(ChannelStatusV1View, {
    global: {
      stubs: {
        AppLayout: { template: '<main><slot name="heading" /><slot /></main>' },
        BoltMonitorArt: true,
        ProviderIcon: true,
        Icon: true,
        MonitorQuotaView: true,
      },
    },
  })
  await flushPromises()
  return view
}

enableAutoUnmount(afterEach)
beforeEach(() => {
  vi.resetAllMocks()
  narrow.value = false
  skin.value = 'bolt'
  settings.channel_monitor_show_quota = false
  api.list.mockImplementation(async () => ({ items: Array.from({ length: 13 }, (_, i) => channel(i + 1)) }))
  api.status.mockImplementation(async (id: number) => detail(id))
})
afterEach(() => {
  vi.useRealTimers()
  localStorage.clear()
})

describe('Themed channel status', () => {
  it.each(['bolt', 'drift'])('combines live platform, status and search filters in %s', async (theme) => {
    skin.value = theme
    api.list.mockResolvedValueOnce({ items: Array.from({ length: 13 }, (_, i) => ({
      ...channel(i + 1), provider: i % 2 ? 'deepseek' : 'gemini',
    })) })
    const view = await openMonitor()
    await view.get('.fleet-pages button:last-child').trigger('click')
    await view.get('.fleet-route').trigger('click')
    await flushPromises()
    expect(view.find('.fleet-detail').exists()).toBe(true)
    const select = view.getComponent({ name: 'Select' })
    expect(select.props('options').map((option: { value: string }) => option.value)).toEqual(['', 'gemini', 'deepseek'])
    select.vm.$emit('update:modelValue', 'deepseek')
    await flushPromises()
    expect(view.find('.fleet-detail').exists()).toBe(false)
    expect(view.get('.fleet-title').text()).toBe('Channel 2')
    expect(view.get('[data-state=all] strong').text()).toBe('6')
    await view.get('[data-state=down]').trigger('click')
    expect(view.findAll('.fleet-route')).toHaveLength(1)
    await view.get('.fleet-search input').setValue('extra-1')
    await view.get('.fleet-empty button').trigger('click')
    expect(view.get('[data-state=all] strong').text()).toBe('13')
    expect(select.props('modelValue')).toBe('')
  })

  it.each(['bolt', 'drift'])('filters faults and models without exposing the group in %s', async (theme) => {
    skin.value = theme
    const view = await openMonitor()
    const controls = view.get('.fleet-controls')
    const counts = theme === 'drift' ? '.px-counts' : '.fleet-totals'
    expect(controls.findAll(counts + ' strong').map((el) => el.text())).toEqual(['13', '10', '1', '2'])
    expect(view.text()).not.toContain('hidden-tier')
    await view.get('.fleet-pages button:last-child').trigger('click')
    await controls.get('[data-state="down"]').trigger('click')
    expect(view.findAll('.fleet-route')).toHaveLength(2)
    await controls.get('input').setValue('EXTRA-2')
    expect(view.findAll('.fleet-route')).toHaveLength(1)
    expect(view.get('.fleet-title').text()).toBe('Channel 2')
    await controls.get('input').setValue('hidden-tier')
    await view.get('.fleet-empty button').trigger('click')
    expect(view.findAll('.fleet-route')).toHaveLength(6)
    await controls.get('[data-mode="list"]').trigger('click')
    expect(view.text()).not.toContain('hidden-tier')
    expect(view.findAll('.fleet-route')).toHaveLength(12)
    expect(api.status).not.toHaveBeenCalled()
  })

  it('reduces page size and expands directly below the channel on mobile', async () => {
    narrow.value = true
    const view = await openMonitor()
    expect(view.findAll('.fleet-route')).toHaveLength(3)
    await view.get('.fleet-route').trigger('click')
    await flushPromises()
    expect(view.get('.fleet-grid > :nth-child(2)').classes()).toContain('fleet-detail')
    await view.get('[data-mode="list"]').trigger('click')
    expect(view.findAll('.fleet-route')).toHaveLength(6)
  })

  it('inserts one detail at the end of the selected row and reuses it across windows', async () => {
    const view = await openMonitor()
    await view.get('.fleet-route').trigger('click')
    await flushPromises()
    expect(view.get('.fleet-grid > :nth-child(4)').classes()).toContain('fleet-detail')
    expect(api.status).toHaveBeenCalledTimes(1)
    await view.findAll('.period button')[1].trigger('click')
    await flushPromises()
    expect(api.status.mock.calls.map(([id]) => id)).toEqual([1, 2, 3, 4, 5, 6])
    expect(view.get('.fleet-availability b').text()).toBe('95.00')
    await view.findAll('.period button')[2].trigger('click')
    expect(view.get('.fleet-availability b').text()).toBe('92.00')
    expect(api.status).toHaveBeenCalledTimes(6)
    await view.get('.fleet-pages button:last-child').trigger('click')
    await flushPromises()
    expect(view.find('.fleet-detail').exists()).toBe(false)
    expect(api.status).toHaveBeenCalledTimes(12)
    await view.get('.reload').trigger('click')
    await flushPromises()
    expect(api.status.mock.calls.slice(12).map(([id]) => id)).toEqual([7, 8, 9, 10, 11, 12])
  })

  it('retries a failed detail and discards stale results after refresh', async () => {
    const view = await openMonitor()
    api.status.mockRejectedValueOnce(new Error('offline'))
    await view.get('.fleet-route').trigger('click')
    await flushPromises()
    let resolveOld!: (value: ReturnType<typeof detail>) => void
    api.status.mockReturnValueOnce(
      new Promise((resolve) => {
        resolveOld = resolve
      }),
    )
    await view.get('.model-message button').trigger('click')
    await view.get('.reload').trigger('click')
    await flushPromises()
    resolveOld(detail(1, 14))
    await flushPromises()
    expect(view.get('[data-column="15d"]').text()).toBe('95.00%')
    expect(api.status).toHaveBeenCalledTimes(3)
  })

  it('refreshes the open model on a timer and keeps quota behind the existing flag', async () => {
    vi.useFakeTimers()
    api.list.mockImplementation(async () => ({
      items: [{ ...channel(1), primary_model: 'quota', latest_quota: { success: true } }],
    }))
    const view = await openMonitor()
    expect(view.get('.fleet-model').text()).toContain('monitorCommon.checkMode.quota')
    expect(view.find('monitor-quota-view-stub').exists()).toBe(false)
    settings.channel_monitor_show_quota = true
    await view.get('.fleet-route').trigger('click')
    await view.get('.auto .control').trigger('click')
    await view.findAll('.options button')[1].trigger('click')
    await vi.advanceTimersByTimeAsync(30_000)
    await flushPromises()
    expect(api.list).toHaveBeenCalledTimes(2)
    expect(api.status).toHaveBeenCalledTimes(2)
    expect(view.find('monitor-quota-view-stub').exists()).toBe(true)
  })
})
