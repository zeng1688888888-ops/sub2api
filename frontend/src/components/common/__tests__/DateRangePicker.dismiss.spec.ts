import { mount } from '@vue/test-utils'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { nextTick, ref } from 'vue'
import DateRangePicker from '../DateRangePicker.vue'

vi.mock('vue-i18n', () => ({ useI18n: () => ({ t: (key: string) => key, locale: ref('en') }) }))
let wrapper: ReturnType<typeof mount<typeof DateRangePicker>>
beforeEach(() => { vi.useFakeTimers(); vi.setSystemTime(new Date(2026, 8, 13, 12)) })
afterEach(async () => {
  // Finish any leave transition in the portal before the next mount reuses its ID.
  await vi.runAllTimersAsync()
  wrapper?.unmount()
  vi.useRealTimers()
})

async function chooseDraft() {
  wrapper = mount(DateRangePicker, {
    props: {
      startDate: '2026-09-13', endDate: '2026-09-13',
      'onUpdate:startDate': (startDate: string) => { void wrapper.setProps({ startDate }) },
      'onUpdate:endDate': (endDate: string) => { void wrapper.setProps({ endDate }) },
    },
  })
  await wrapper.get('.date-picker-trigger').trigger('click')
  await wrapper.findAll('.date-picker-preset').find(node => node.text() === 'dates.last7Days')!.trigger('click')
}

describe('DateRangePicker unapplied changes', () => {
  it.each(['outside', 'escape', 'toggle'])('discards draft dates when dismissed with %s', async (method) => {
    await chooseDraft()
    if (method === 'outside') document.body.click()
    else if (method === 'escape') document.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape' }))
    else await wrapper.get('.date-picker-trigger').trigger('click')
    await nextTick()
    expect(wrapper.emitted('change')).toBeUndefined()
    expect(wrapper.get('.date-picker-trigger').text()).toContain('dates.today')
    await wrapper.get('.date-picker-trigger').trigger('click')
    expect(wrapper.findAll<HTMLInputElement>('input[type="date"]').map(input => input.element.value))
      .toEqual(['2026-09-13', '2026-09-13'])
  })

  it.each(['bolt', 'drift'] as const)('edits, cancels and applies custom dates in the %s portal', async appearance => {
    wrapper = mount(DateRangePicker, {
      attachTo: document.body,
      props: { startDate: '2026-09-07', endDate: '2026-09-13', appearance, calendarDaysOnly: true },
    })
    const trigger = wrapper.get('.date-picker-trigger')
    const open = async () => {
      await trigger.trigger('click')
      const panel = document.getElementById(trigger.attributes('aria-controls'))!
      expect(panel.getAttribute('role')).toBe('dialog')
      return panel
    }
    const draft = await open()
    draft.querySelectorAll('button')[4].click()
    await nextTick()
    expect(trigger.text()).toContain('dates.last7Days')
    expect(draft.querySelector<HTMLInputElement>('input')!.value).toBe('2026-08-31')
    draft.querySelector<HTMLButtonElement>('.date-picker-cancel')!.click()
    await nextTick()
    expect(wrapper.emitted('change')).toBeUndefined()
    const panel = await open()
    const [start, end] = panel.querySelectorAll('input')
    expect(start.value).toBe('2026-09-07')
    const apply = panel.querySelector<HTMLButtonElement>('.date-picker-apply')!
    const enterDate = async (field: HTMLInputElement, date: string) => {
      field.value = date
      field.dispatchEvent(new Event('input'))
      field.dispatchEvent(new Event('change'))
      await nextTick()
    }
    await enterDate(end, '')
    expect(apply.disabled).toBe(true)
    await enterDate(end, '2026-09-03')
    expect(apply.disabled).toBe(true)
    await enterDate(start, '2026-08-30')
    expect(apply.disabled).toBe(false)
    apply.click()
    await nextTick()
    expect(wrapper.emitted('change')).toEqual([[{ startDate: '2026-08-30', endDate: '2026-09-03', preset: null }]])
    expect(trigger.attributes('aria-expanded')).toBe('false')
    expect(document.activeElement).toBe(trigger.element)
  })

  it('retains a newly applied range after the parent accepts both updates', async () => {
    await chooseDraft()
    await wrapper.get('.date-picker-apply').trigger('click')
    await nextTick()
    expect(wrapper.emitted('change')).toEqual([[{ startDate: '2026-09-07', endDate: '2026-09-13', preset: '7days' }]])
    expect(wrapper.get('.date-picker-trigger').text()).toContain('dates.last7Days')
    await wrapper.get('.date-picker-trigger').trigger('click')
    expect(wrapper.findAll<HTMLInputElement>('input[type="date"]').map(input => input.element.value))
      .toEqual(['2026-09-07', '2026-09-13'])
  })
})
