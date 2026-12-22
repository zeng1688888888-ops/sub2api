import { shallowMount } from '@vue/test-utils'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

const state = vi.hoisted(() => ({
  route: { path: '/admin/dashboard', query: {} as Record<string, string> },
  router: { push: vi.fn() },
  app: {
    sidebarCollapsed: false,
    mobileOpen: false,
    sidebarScrollTop: 0,
    siteName: 'Sub2API',
    siteLogo: '',
    siteVersion: '',
    publicSettingsLoaded: true,
    cachedPublicSettings: null,
    setMobileOpen: vi.fn(),
    setSidebarCollapsed: vi.fn(),
    toggleSidebar: vi.fn(),
  },
  onboarding: {
    isCurrentStep: vi.fn(() => false), nextStep: vi.fn(),
    getDriverInstance: vi.fn<() => { refresh: () => void } | null>(() => null),
  },
  admin: { customMenuItems: [], fetch: vi.fn(), opsMonitoringEnabled: false, paymentEnabled: false },
}))

vi.mock('vue-router', () => ({ useRoute: () => state.route, useRouter: () => state.router }))
vi.mock('vue-i18n', () => ({ useI18n: () => ({ t: (key: string) => key }) }))
vi.mock('@/stores', async () => {
  const { reactive } = await import('vue')
  const app = reactive(state.app)
  state.app.setSidebarCollapsed.mockImplementation((collapsed: boolean) => { app.sidebarCollapsed = collapsed })
  return {
    useAppStore: () => app,
    useAuthStore: () => ({ isAdmin: true, isSimpleMode: false }),
    useOnboardingStore: () => state.onboarding,
    useAdminSettingsStore: () => state.admin,
  }
})
vi.mock('@/utils/featureFlags', () => ({
  FeatureFlags: {}, makeSidebarFlag: () => () => false, resolveFeatureFlag: () => false,
}))
vi.mock('@/components/common/VersionBadge.vue', () => ({ default: { template: '<span />' } }))
vi.mock('@/components/icons/Icon.vue', () => ({ default: { template: '<span />' } }))
vi.mock('@/components/user/drift/pixelArt', () => ({ navArt: {}, art: {} }))
vi.mock('@/composables/appearance', () => ({
  adminPage: { value: true }, skin: { value: 'default' }, isDark: { value: false },
  themeLogo: '', toggleTheme: vi.fn(),
}))
vi.mock('@/composables/useBatchImageAccess', () => ({
  useBatchImageAccess: () => ({ canUseBatchImage: { value: false }, refreshBatchImageAccess: vi.fn() }),
}))

import AppSidebar from '../AppSidebar.vue'

const mountSidebar = () => shallowMount(AppSidebar, {
  global: {
    stubs: {
      RouterLink: { props: ['to'], template: '<a :href="to" @click.prevent><slot /></a>' },
    },
  },
})

beforeEach(() => {
  vi.clearAllMocks()
  state.route.path = '/admin/dashboard'
  state.route.query = {}
  state.app.sidebarCollapsed = false
  state.app.mobileOpen = false
  state.onboarding.isCurrentStep.mockReturnValue(false)
  state.onboarding.getDriverInstance.mockReturnValue(null)
})

afterEach(() => { vi.useRealTimers() })

describe('AppSidebar account management navigation', () => {
  it('toggles all three account entries without navigating from the parent', async () => {
    const wrapper = mountSidebar()
    const accountGroup = wrapper.get('#sidebar-channel-manage')
    const accountMenu = accountGroup.get('button')
    expect(accountMenu.text()).toContain('nav.accounts')
    expect(wrapper.find('a[href="/admin/token-guard-v2"]').exists()).toBe(false)

    await accountMenu.trigger('click')

    expect(state.router.push).not.toHaveBeenCalled()
    expect(accountMenu.attributes('aria-expanded')).toBe('true')
    const submenu = accountMenu.element.nextElementSibling
    expect(Array.from(submenu?.querySelectorAll('a') ?? [], link => link.getAttribute('href')))
      .toEqual(['/admin/accounts', '/admin/accounts/gpt-authorization', '/admin/token-guard-v2'])
    expect(submenu?.querySelector('a[href="/admin/accounts"]')?.textContent).toContain('nav.accounts')
    expect(submenu?.querySelector('a[href="/admin/accounts/gpt-authorization"]')?.textContent)
      .toContain('openaiRelogin.navigation.workspace')
    expect(submenu?.querySelector('a[href="/admin/token-guard-v2"]')?.textContent)
      .toContain('tokenGuardV2.title')
    expect(wrapper.findAll('a[href="/admin/token-guard-v2"]')).toHaveLength(1)
    await accountMenu.trigger('click')
    expect(accountMenu.attributes('aria-expanded')).toBe('false')
    expect(wrapper.find('a[href="/admin/accounts"]').exists()).toBe(false)
    expect(state.router.push).not.toHaveBeenCalled()
    wrapper.unmount()
  })

  it.each([
    ['/admin/accounts', {}],
    ['/admin/accounts/gpt-authorization', {}],
    ['/admin/token-guard-v2', {}],
    ['/admin/token-guard-v2', { section: 'rules' }],
  ] as const)('expands account tools on %s with query %o', (path, query) => {
    state.route.path = path
    state.route.query = { ...query }
    const wrapper = mountSidebar()
    expect(wrapper.find('a[href="/admin/accounts/gpt-authorization"]').exists()).toBe(true)
    expect(wrapper.find('a[href="/admin/token-guard-v2"]').exists()).toBe(true)
    const activeItem = wrapper.get(`a[href="${path}"]`)
    expect(activeItem.classes()).toContain('sidebar-link-active')
    expect(wrapper.get('#sidebar-channel-manage button').classes()).not.toContain('sidebar-link-active')
    wrapper.unmount()
  })

  it.each(['/admin/dashboard', '/admin/accounts'])('reveals all entries from a collapsed sidebar on %s', async (path) => {
    state.route.path = path
    state.app.sidebarCollapsed = true
    const wrapper = mountSidebar()
    const accountMenu = wrapper.get('#sidebar-channel-manage button')
    if (path === '/admin/accounts') expect(accountMenu.classes()).toContain('sidebar-link-active')
    await accountMenu.trigger('click')
    expect(state.app.setSidebarCollapsed).toHaveBeenCalledWith(false)
    expect(accountMenu.attributes('aria-expanded')).toBe('true')
    expect(wrapper.get('a[href="/admin/accounts"]').text()).toBe('nav.accounts')
    expect(wrapper.find('a[href="/admin/accounts/gpt-authorization"]').exists()).toBe(true)
    expect(wrapper.find('a[href="/admin/token-guard-v2"]').exists()).toBe(true)
    expect(state.router.push).not.toHaveBeenCalled()
    wrapper.unmount()
  })

  it('advances onboarding and closes the mobile menu only after choosing the account child', async () => {
    vi.useFakeTimers()
    state.app.mobileOpen = true
    state.onboarding.isCurrentStep.mockReturnValue(true)
    const refresh = vi.fn()
    state.onboarding.getDriverInstance.mockReturnValue({ refresh })
    const wrapper = mountSidebar()
    const accountGroup = wrapper.get('#sidebar-channel-manage')
    const guideClick = vi.fn()
    accountGroup.element.addEventListener('click', guideClick)
    await accountGroup.get('button').trigger('click')
    vi.advanceTimersByTime(150)
    expect(refresh).toHaveBeenCalledOnce()
    expect(guideClick).not.toHaveBeenCalled()
    expect(state.onboarding.nextStep).not.toHaveBeenCalled()
    expect(state.app.setMobileOpen).not.toHaveBeenCalled()

    await wrapper.get('a[href="/admin/accounts"]').trigger('click')
    expect(state.onboarding.isCurrentStep).toHaveBeenCalledWith('#sidebar-channel-manage')
    expect(state.onboarding.nextStep).toHaveBeenCalledWith(500)
    expect(guideClick).toHaveBeenCalledOnce()
    vi.advanceTimersByTime(150)
    expect(state.app.setMobileOpen).toHaveBeenCalledWith(false)
    wrapper.unmount()
  })
})
