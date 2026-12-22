import { mount } from '@vue/test-utils'
import { afterEach, describe, expect, it, vi } from 'vitest'
import PixelHero from '../PixelHero.vue'

vi.mock('vue-i18n', () => ({ useI18n: () => ({ t: (key: string) => key }) }))

describe('PixelHero companion', () => {
  afterEach(() => {
    vi.useRealTimers()
    vi.restoreAllMocks()
  })

  it.each(['dashboard', 'keys'] as const)('cycles greetings and extends the reaction on %s', async (kind) => {
    vi.useFakeTimers()
    const wrapper = mount(PixelHero, { props: { kind } })
    const robot = wrapper.get('button.robot')
    expect(robot.attributes('type')).toBe('button')
    expect(robot.attributes('aria-label')).toBe('velora.robot')
    await robot.trigger('click')
    expect(robot.get('.bubble').text()).toBe('velora.hello')
    vi.advanceTimersByTime(1000)
    await robot.trigger('click')
    expect(robot.get('.bubble').text()).toBe('♥ +1')
    vi.advanceTimersByTime(1000)
    expect(robot.classes()).toContain('happy')
    vi.advanceTimersByTime(1000)
    expect(robot.classes()).not.toContain('happy')
    wrapper.unmount()
  })

  it('tracks the pointer within the banner and stops when unmounted', async () => {
    vi.spyOn(window, 'matchMedia').mockReturnValue({ matches: false } as MediaQueryList)
    const wrapper = mount(PixelHero, { props: { kind: 'dashboard' } })
    const robot = wrapper.get<HTMLButtonElement>('.robot').element
    vi.spyOn(robot, 'getBoundingClientRect').mockReturnValue(new DOMRect(300, 10, 100, 118))
    const banner = wrapper.element
    const lookLeft = () => banner.dispatchEvent(new MouseEvent('pointermove', { clientX: 10 }))
    lookLeft()
    expect(robot.style.getPropertyValue('--ex')).toBe('-1')
    await wrapper.trigger('pointerleave')
    expect(robot.style.getPropertyValue('--ex')).toBe('0')
    wrapper.unmount()
    lookLeft()
    expect(robot.style.getPropertyValue('--ex')).toBe('0')
  })

  it.each(['gift', 'subscriptions', 'profile', 'affiliate'] as const)('leaves %s unchanged', (kind) => {
    const wrapper = mount(PixelHero, { props: { kind } })
    expect(wrapper.find('.robot').exists()).toBe(false)
    wrapper.unmount()
  })
})
