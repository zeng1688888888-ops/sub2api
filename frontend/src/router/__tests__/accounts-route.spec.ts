import { describe, expect, it, vi } from 'vitest'

const accountsView = vi.hoisted(() => ({ name: 'AccountsView', template: '<div>Accounts</div>' }))

vi.mock('@/stores/auth', () => ({ useAuthStore: () => ({ checkAuth: vi.fn(), isAuthenticated: false, isAdmin: false, isSimpleMode: false }) }))
vi.mock('@/stores/app', () => ({ useAppStore: () => ({ siteName: 'Sub2API', backendModeEnabled: false, cachedPublicSettings: null }) }))
vi.mock('@/stores/adminSettings', () => ({ useAdminSettingsStore: () => ({ customMenuItems: [] }) }))
vi.mock('@/stores/adminCompliance', () => ({ useAdminComplianceStore: () => ({}) }))
vi.mock('@/composables/useNavigationLoading', () => ({
  useNavigationLoadingState: () => ({ startNavigation: vi.fn(), endNavigation: vi.fn() })
}))
vi.mock('@/composables/useRoutePrefetch', () => ({ useRoutePrefetch: () => ({ triggerPrefetch: vi.fn() }) }))
vi.mock('@/views/auth/LoginView.vue', () => ({ default: { template: '<div>Login</div>' } }))
vi.mock('@/views/admin/AccountsView.vue', () => ({ default: accountsView }))
vi.mock('@/router/title', () => ({ resolveRouteDocumentTitle: () => 'Account Management' }))

describe('account management routes', () => {
  it.each([
    { path: '/admin/accounts', name: 'AdminAccounts', titleKey: 'admin.accounts.title' },
    { path: '/admin/accounts/gpt-authorization', name: 'AdminGPTAuthorization', titleKey: 'openaiRelogin.navigation.workspace' },
    { path: '/admin/token-guard-v2', name: 'AdminTokenGuardV2', titleKey: 'tokenGuardV2.title' }
  ])('preserves $path and requires an authenticated administrator', async ({ path, name, titleKey }) => {
    const { default: router } = await import('@/router')
    const record = router.getRoutes().find(route => route.name === name)

    expect(record?.path).toBe(path)
    expect(record?.meta.requiresAuth).toBe(true)
    expect(record?.meta.requiresAdmin).toBe(true)
    expect(record?.meta.titleKey).toBe(titleKey)
    expect(router.resolve(path).name).toBe(name)
  })

  it('keeps the original AccountsView for the account management page', async () => {
    const { default: router } = await import('@/router')
    const record = router.getRoutes().find(route => route.name === 'AdminAccounts')
    const loadView = record?.components?.default as (() => Promise<{ default: unknown }>) | undefined

    expect(loadView).toBeTypeOf('function')
    expect((await loadView!()).default).toBe(accountsView)
  })
})
