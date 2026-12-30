import { enableAutoUnmount, flushPromises, mount } from '@vue/test-utils'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import UserBalanceModal from '../UserBalanceModal.vue'
import type { AdminUser } from '@/types'
const mocks = vi.hoisted(() => ({ updateBalance: vi.fn(), showError: vi.fn(), showSuccess: vi.fn() }))
vi.mock('@/api/admin', () => ({ adminAPI: { users: mocks } }))
vi.mock('@/stores/app', () => ({ useAppStore: () => mocks }))
vi.mock('vue-i18n', () => ({ useI18n: () => ({ t: (key: string) => key }) }))
enableAutoUnmount(afterEach)
beforeEach(() => { vi.clearAllMocks(); vi.spyOn(console, 'error').mockImplementation(() => {}) })
afterEach(() => vi.restoreAllMocks())
describe('balance operation error feedback', () => {
  it.each([
    [{ message: 'User balance changed; retry' }, 'User balance changed; retry'],
    [{ response: { data: { detail: 'Legacy detail' } } }, 'Legacy detail'],
    [{}, 'common.error'],
  ])('shows the available API error and keeps the dialog open', async (error, message) => {
    mocks.updateBalance.mockRejectedValueOnce(error)
    const w = mount(UserBalanceModal, { props: { show: true, operation: 'add', user: { id: 1, email: 'a@example.com', balance: 5 } as AdminUser },
      global: { stubs: { BaseDialog: { template: '<div><slot /><slot name="footer" /></div>' } } } })
    await w.get('input[type="number"]').setValue('1')
    await w.get('form').trigger('submit'); await flushPromises()
    expect(mocks.showError).toHaveBeenCalledWith(message)
    expect(w.emitted('success')).toBeUndefined(); expect(w.emitted('close')).toBeUndefined()
    expect(w.get('button[type="submit"]').attributes('disabled')).toBeUndefined()
  })
})

it('uses a stable key on deposit retry without asking for promotion enrollment', async () => {
  mocks.updateBalance.mockRejectedValue({ message: 'unconfirmed' })
  const view = mount(UserBalanceModal, {
    props: { show: true, operation: 'add', user: { id: 1, email: 'a@example.com', balance: 5 } as AdminUser },
    global: { stubs: { BaseDialog: { template: '<div><slot /></div>' } } }
  })
  await flushPromises()
  expect(view.find('[type="checkbox"]').exists()).toBe(false)
  await view.get('[type="number"]').setValue(10)
  await view.get('form').trigger('submit')
  await flushPromises()
  await view.get('form').trigger('submit')
  await flushPromises()
  const key = mocks.updateBalance.mock.calls[0][4]
  expect(key).toMatch(/^deposit-1-/)
  expect(mocks.updateBalance.mock.calls[1][4]).toBe(key)
  await view.get('[type="number"]').setValue(12)
  await view.get('form').trigger('submit')
  await flushPromises()
  expect(mocks.updateBalance.mock.calls[2][4]).not.toBe(key)
  await view.setProps({ operation: 'subtract' })
  await view.get('[type="number"]').setValue(2)
  await view.get('form').trigger('submit')
  await flushPromises()
  expect(mocks.updateBalance).toHaveBeenLastCalledWith(1, 2, 'subtract', '')
  expect(view.find('[type="checkbox"]').exists()).toBe(false)
})
