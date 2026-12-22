import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { enableAutoUnmount, flushPromises, mount } from '@vue/test-utils'
import OpenAIReloginSettings from '../OpenAIReloginSettings.vue'
import { getReloginConfig, saveReloginConfig } from '@/api/admin/openaiRelogin'

vi.mock('vue-i18n', async original => ({ ...await original<typeof import('vue-i18n')>(), useI18n: () => ({ locale: { value: 'zh' } }) }))
vi.mock('@/api/admin/openaiRelogin', () => ({ getReloginConfig: vi.fn(), saveReloginConfig: vi.fn() }))
enableAutoUnmount(afterEach)
beforeEach(() => {
  vi.resetAllMocks()
  vi.mocked(getReloginConfig).mockResolvedValue({ relogin_endpoint: '', relogin_headers: {} })
  vi.mocked(saveReloginConfig).mockImplementation(async value => value)
})

describe('administrator login service configuration', () => {
  it('loads an empty endpoint and saves only the administrator supplied service', async () => {
    const wrapper = mount(OpenAIReloginSettings)
    expect(getReloginConfig).not.toHaveBeenCalled()
    await wrapper.get('button').trigger('click')
    await flushPromises()
    expect((wrapper.get('input[type="url"]').element as HTMLInputElement).value).toBe('')
    await wrapper.get('input[type="url"]').setValue('https://login.example.test/authorize')
    await wrapper.get('textarea').setValue('{"X-Service-Key":"synthetic-key"}')
    await wrapper.get('form').trigger('submit')
    await flushPromises()
    expect(saveReloginConfig).toHaveBeenCalledWith({ relogin_endpoint: 'https://login.example.test/authorize', relogin_headers: { 'X-Service-Key': 'synthetic-key' } })
    expect(wrapper.get('[role="status"]').text()).toBe('已保存')
  })

  it('rejects invalid header values before sending configuration', async () => {
    const wrapper = mount(OpenAIReloginSettings)
    await wrapper.get('button').trigger('click'); await flushPromises()
    await wrapper.get('textarea').setValue('{"Authorization":123}')
    await wrapper.get('form').trigger('submit'); await flushPromises()
    expect(saveReloginConfig).not.toHaveBeenCalled()
    expect(wrapper.get('[role="alert"]').text()).toContain('请求头 JSON')
  })

  it('does not show raw service errors containing private configuration', async () => {
    vi.mocked(getReloginConfig).mockRejectedValueOnce(new Error('private service token'))
    const wrapper = mount(OpenAIReloginSettings)
    await wrapper.get('button').trigger('click'); await flushPromises()
    expect(wrapper.get('[role="alert"]').text()).toBe('无法读取重登服务配置')
    expect(wrapper.text()).not.toContain('private service token')
  })
})
