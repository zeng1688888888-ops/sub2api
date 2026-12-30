import { enableAutoUnmount, flushPromises, mount } from '@vue/test-utils'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { selectSkin } from '@/composables/appearance'
import QQBindingView from '../QQBindingView.vue'

const { api, app, copy } = vi.hoisted(() => ({
  api: { getQQBinding: vi.fn(), startQQPairing: vi.fn(), cancelQQPairing: vi.fn(), bindQQ: vi.fn(), unbindQQ: vi.fn() },
  app: { cachedPublicSettings: { affiliate_enabled: true }, showSuccess: vi.fn(), showError: vi.fn(), showInfo: vi.fn() },
  copy: vi.fn(),
}))
vi.mock('@/api/qqClub', () => api)
vi.mock('@/stores/app', () => ({ useAppStore: () => app }))
vi.mock('@/composables/useClipboard', () => ({ useClipboard: () => ({ copyToClipboard: copy }) }))
vi.mock('vue-i18n', async (original) => ({
  ...await original<typeof import('vue-i18n')>(),
  useI18n: () => ({ t: (key: string, args?: { count: number }) => key + (args?.count ?? '') }),
}))

const unlinked = { group_id: '2200001', bound: false, checked_today: false, streak: 0 }
const linked = { ...unlinked, bound: true, masked_qq: '****0001', checked_today: true, streak: 3 }
const online = { ...unlinked, bot_id: '1200001' }
const pairing = { id: 'test-request', state: 'pending', expires_in: 600 }
const issued = { ...pairing, code: 'ABCD-EFGH-IJKL-MNOP' }

enableAutoUnmount(afterEach)
async function render() {
  const view = mount(QQBindingView, {
    global: {
      stubs: {
        AppLayout: { template: '<main><slot name="heading" /><slot /></main>' },
        PixelHero: { template: '<header><slot /></header>' },
        Icon: true,
        RouterLink: { props: ['to'], template: '<a :href="to"><slot /></a>' },
        TotpStepUpDialog: true,
        ConfirmDialog: true,
      },
    },
  })
  await flushPromises()
  return view
}

async function enterCode(view: Awaited<ReturnType<typeof render>>) {
  const [number, code] = view.findAll('input')
  await number.setValue('3200001')
  await code.setValue('abcdef234567')
  await view.get('form').trigger('submit')
  await flushPromises()
}

describe('QQ binding', () => {
  beforeEach(() => {
    vi.resetAllMocks()
    api.getQQBinding.mockResolvedValue(unlinked)
    app.cachedPublicSettings.affiliate_enabled = true
  })
  afterEach(() => {
    vi.useRealTimers()
    selectSkin('bolt')
  })

  it.each(['bolt', 'drift', 'classic'] as const)('links from a private code and confirms unlinking in %s', async (theme) => {
    selectSkin(theme)
    const view = await render()
    expect(view.find(`.club-${theme}`).exists()).toBe(true)
    expect(view.find('header').exists()).toBe(theme === 'drift')
    expect(view.get('.group-number').text()).toBe('2200001')
    expect(view.get('.group-links a').attributes('href')).toContain('uin=2200001&card_type=group')
    await view.get('.copy-group').trigger('click')
    expect(copy).toHaveBeenCalledWith('2200001')
    expect(view.get('dl').text()).toContain('我的邀请')
    await view.get('dt button').trigger('click')
    expect(copy).toHaveBeenLastCalledWith('绑定')
    expect(view.get('dl').text()).toContain('qqClub.requestCode')
    await view.get('form').trigger('submit')
    expect(api.bindQQ).not.toHaveBeenCalled()
    api.getQQBinding.mockResolvedValueOnce(linked)
    await enterCode(view)
    expect(api.bindQQ).toHaveBeenCalledWith('3200001', 'ABCDEF234567', false)
    expect(view.find('form').exists()).toBe(false)
    expect(view.get('.masked').text()).toBe('****0001')
    expect(view.get('dl').text()).not.toContain('qqClub.requestCode')
    await view.get('dt button').trigger('click')
    expect(copy).toHaveBeenLastCalledWith('签到')
    expect(view.text()).not.toContain('3200001')
    expect(view.get('.attendance').text()).toContain('qqClub.today')
    expect(view.get('.attendance').text()).toContain('qqClub.streak3')
    await view.get('.unlink').trigger('click')
    const confirm = view.getComponent({ name: 'ConfirmDialog' })
    expect(confirm.props('show')).toBe(true)
    expect(api.unbindQQ).not.toHaveBeenCalled()
    confirm.vm.$emit('confirm')
    await flushPromises()
    expect(api.unbindQQ).toHaveBeenCalledTimes(1)
    expect(view.findAll('input').every((input) => input.element.value === '')).toBe(true)
  })

  it('requires successful status retrieval and respects the invitation switch', async () => {
    app.cachedPublicSettings.affiliate_enabled = false
    api.getQQBinding.mockRejectedValueOnce(new Error('offline'))
    const view = await render()
    expect(view.text()).toContain('qqClub.loadError')
    expect(view.find('form').exists()).toBe(false)
    await view.get('button').trigger('click')
    await flushPromises()
    expect(view.find('form').exists()).toBe(true)
    expect(view.get('dl').text()).not.toContain('我的邀请')
    expect(view.find('a[href="/affiliate"]').exists()).toBe(false)
  })

  it.each(['bolt', 'drift', 'classic'] as const)('starts on the website and polls a private binding in %s', async (theme) => {
    selectSkin(theme)
    vi.useFakeTimers({ toFake: ['setInterval', 'clearInterval', 'Date'] })
    api.getQQBinding.mockResolvedValue(online)
    api.startQQPairing.mockResolvedValue(issued)
    const view = await render()
    expect(view.get('.open-chat').attributes('href')).toContain('uin=1200001')
    expect(view.get('details.alternative').attributes('open')).toBeUndefined()
    expect(view.get('a[href="/dashboard"]').text()).toBe('qqClub.webBalance')
    expect(view.get('a[href="/affiliate"]').text()).toBe('qqClub.webInvites')
    expect(api.startQQPairing).not.toHaveBeenCalled()
    await view.get('.generate').trigger('click')
    await flushPromises()
    expect(api.startQQPairing).toHaveBeenCalledWith(false)
    expect(view.get('time').text()).toBe('10:00')
    await view.get('.copy-instruction').trigger('click')
    expect(copy).toHaveBeenCalledWith(`绑定码 ${issued.code}`)
    expect(view.get('.open-chat').attributes('href')).not.toContain(issued.code)
    api.getQQBinding.mockResolvedValueOnce({ ...online, pairing })
    await view.get('.check').trigger('click')
    await flushPromises()
    expect(view.get('.instruction').text()).toContain(issued.code)
    api.getQQBinding.mockResolvedValueOnce({ ...online, ...linked, pairing: { ...pairing, state: 'linked' } })
    await vi.advanceTimersByTimeAsync(3100)
    await flushPromises()
    expect(view.get('.masked').text()).toBe('****0001')
    expect(view.text()).not.toContain(issued.code)
    expect(app.showSuccess).toHaveBeenCalledWith('qqClub.done')
    await vi.advanceTimersByTimeAsync(5000)
    expect(api.getQQBinding).toHaveBeenCalledTimes(3)
    expect(api.bindQQ).not.toHaveBeenCalled()
  })

  it('requires step-up on start and keeps the old link until replacement succeeds', async () => {
    api.getQQBinding.mockResolvedValue({ ...online, ...linked })
    api.startQQPairing.mockRejectedValueOnce({ reason: 'STEP_UP_REQUIRED' }).mockResolvedValueOnce(issued)
    const view = await render()
    await view.get('.replace').trigger('click')
    await view.get('.generate').trigger('click')
    await flushPromises()
    expect(api.unbindQQ).not.toHaveBeenCalled()
    expect(view.find('.instruction').exists()).toBe(false)
    view.getComponent({ name: 'TotpStepUpDialog' }).props('controller').onVerified()
    await flushPromises()
    expect(api.startQQPairing).toHaveBeenLastCalledWith(true)
    expect(view.find('.preserved').exists()).toBe(true)
    await view.get('.cancel-pair').trigger('click')
    await flushPromises()
    expect(api.cancelQQPairing).toHaveBeenCalledWith(pairing.id)
    expect(api.unbindQQ).not.toHaveBeenCalled()
    expect(view.get('.masked').text()).toBe('****0001')
    expect(view.text()).not.toContain(issued.code)
  })

  it('recovers a pending state without a code, and stops on expiry', async () => {
    vi.useFakeTimers({ toFake: ['setInterval', 'clearInterval', 'Date'] })
    api.getQQBinding.mockResolvedValueOnce({ ...online, pairing: { ...pairing, expires_in: 2 } }).mockResolvedValue(online)
    const view = await render()
    expect(view.text()).toContain('qqClub.hidden')
    expect(view.find('.copy-instruction').exists()).toBe(false)
    await vi.advanceTimersByTimeAsync(2100)
    await flushPromises()
    expect(view.text()).toContain('qqClub.expired')
    expect(view.find('.check').exists()).toBe(false)
    expect(api.startQQPairing).not.toHaveBeenCalled()
  })

  it('keeps the command through a transient error but hides it after a conflict', async () => {
    api.getQQBinding.mockResolvedValue(online)
    api.startQQPairing.mockResolvedValue(issued)
    const view = await render()
    await view.get('.generate').trigger('click')
    await flushPromises()
    api.getQQBinding.mockRejectedValueOnce(new Error('offline'))
    await view.get('.check').trigger('click')
    await flushPromises()
    expect(view.text()).toContain('qqClub.pollError')
    expect(view.text()).toContain(issued.code)
    api.getQQBinding.mockResolvedValueOnce({ ...online, pairing: { ...pairing, state: 'conflict' } })
    await view.get('.check').trigger('click')
    await flushPromises()
    expect(view.text()).toContain('qqClub.conflict')
    expect(view.text()).not.toContain(issued.code)
  })

  it('does not let a delayed poll or cancel hide a newer replacement from another tab', async () => {
    const current = { ...online, ...linked, pairing }
    api.getQQBinding.mockResolvedValueOnce(current)
    const view = await render()
    let finish!: (status: typeof current) => void
    api.getQQBinding.mockReturnValueOnce(new Promise(resolve => { finish = resolve }))
    await view.get('.check').trigger('click')
    api.getQQBinding.mockResolvedValueOnce({ ...current, pairing: { ...pairing, id: 'newer' } })
    await view.get('.cancel-pair').trigger('click')
    await flushPromises()
    expect(api.cancelQQPairing).toHaveBeenCalledWith(pairing.id)
    finish(current)
    await flushPromises()
    expect(view.get('.preserved').exists()).toBe(true)
    expect(view.text()).toContain('qqClub.hidden')
    api.getQQBinding.mockResolvedValueOnce({ ...online, ...linked })
    await view.get('.cancel-pair').trigger('click')
    await flushPromises()
    expect(api.cancelQQPairing).toHaveBeenLastCalledWith('newer')
    expect(view.get('.masked').text()).toBe('****0001')
  })

  it('pauses polling in the background and checks the website on return even after expiry', async () => {
    vi.useFakeTimers({ toFake: ['setInterval', 'clearInterval', 'Date'] })
    const hidden = vi.spyOn(document, 'hidden', 'get').mockReturnValue(true)
    try {
      api.getQQBinding.mockResolvedValueOnce({ ...online, pairing: { ...pairing, expires_in: 5 } })
        .mockResolvedValueOnce({ ...online, ...linked })
      const view = await render()
      await vi.advanceTimersByTimeAsync(6000)
      expect(api.getQQBinding).toHaveBeenCalledTimes(1)
      hidden.mockReturnValue(false)
      document.dispatchEvent(new Event('visibilitychange'))
      await flushPromises()
      expect(view.get('.masked').text()).toBe('****0001')
      expect(view.text()).not.toContain('qqClub.expired')
    } finally {
      hidden.mockRestore()
    }
  })

  it('shows the newly linked QQ if a replacement completes just before the timer runs out', async () => {
    vi.useFakeTimers({ toFake: ['setInterval', 'clearInterval', 'Date'] })
    api.getQQBinding.mockResolvedValueOnce({ ...online, ...linked, pairing: { ...pairing, expires_in: 1 } })
      .mockResolvedValueOnce({ ...online, ...linked, masked_qq: '****0002' })
    const view = await render()
    await vi.advanceTimersByTimeAsync(1100)
    await flushPromises()
    expect(view.get('.masked').text()).toBe('****0002')
    expect(view.text()).not.toContain('qqClub.expired')
    expect(view.find('.preserved').exists()).toBe(false)
  })

  it('keeps the current QQ on replacement conflict and dismisses that result on cancel', async () => {
    const current = { ...online, ...linked }
    api.getQQBinding.mockResolvedValueOnce({ ...current, pairing: { ...pairing, state: 'conflict' } })
      .mockResolvedValueOnce(current)
    const view = await render()
    expect(view.text()).toContain('qqClub.conflict')
    await view.get('.cancel-pair').trigger('click')
    await flushPromises()
    expect(api.cancelQQPairing).toHaveBeenCalledWith(pairing.id)
    expect(view.get('.masked').text()).toBe('****0001')
    expect(api.unbindQQ).not.toHaveBeenCalled()
  })

  it('rejects malformed codes locally and clears expired codes without echoing backend messages', async () => {
    const view = await render()
    const [number, code] = view.findAll('input')
    await number.setValue('3200001')
    await code.setValue('123456789012')
    await view.get('form').trigger('submit')
    expect(api.bindQQ).not.toHaveBeenCalled()
    api.bindQQ.mockRejectedValueOnce({ reason: 'QQ_CODE_INVALID', message: 'private' })
    await enterCode(view)
    expect(app.showError).toHaveBeenCalledWith('qqClub.invalid')
    expect(code.element.value).toBe('')
    expect(number.element.value).toBe('3200001')
  })

  it('waits for step-up before retrying and prevents double submission', async () => {
    const view = await render()
    api.bindQQ.mockRejectedValueOnce({ reason: 'STEP_UP_REQUIRED' })
    api.getQQBinding.mockResolvedValueOnce(linked)
    await enterCode(view)
    await view.get('form').trigger('submit')
    expect(api.bindQQ).toHaveBeenCalledTimes(1)
    const dialog = view.getComponent({ name: 'TotpStepUpDialog' })
    dialog.props('controller').onVerified()
    await flushPromises()
    expect(api.bindQQ).toHaveBeenCalledTimes(2)
    expect(view.get('.masked').text()).toBe('****0001')
  })
})
