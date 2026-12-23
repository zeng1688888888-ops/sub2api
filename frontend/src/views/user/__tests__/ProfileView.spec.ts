import { enableAutoUnmount, flushPromises, mount } from '@vue/test-utils'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { balanceMasked, selectSkin } from '@/composables/appearance'
import ProfileView from '@/views/user/ProfileView.vue'

const {
  fetchPublicSettingsMock,
  refreshUserMock,
  authState
} = vi.hoisted(() => ({
  fetchPublicSettingsMock: vi.fn(),
  refreshUserMock: vi.fn(),
  authState: {
    user: null as Record<string, unknown> | null,
    refreshUser: vi.fn()
  }
}))

vi.mock('@/stores/auth', () => ({
  useAuthStore: () => authState
}))

vi.mock('@/stores/app', () => ({
  useAppStore: () => ({
    fetchPublicSettings: fetchPublicSettingsMock
  })
}))

vi.mock('@/utils/format', () => ({
  formatDate: () => 'April 2026',
  formatDateOnly: () => '2026-04-20'
}))

const api = vi.hoisted(() => ({
  totpAPI: { getStatus: vi.fn() },
  passkeyAPI: { isSupported: () => true, list: vi.fn() },
  userAPI: { updateProfile: vi.fn() },
}))
vi.mock('@/api', () => api)

vi.mock('vue-i18n', async (importOriginal) => {
  const actual = await importOriginal<typeof import('vue-i18n')>()
  return {
    ...actual,
    useI18n: () => ({
      t: (key: string) => key
    })
  }
})

enableAutoUnmount(afterEach)
afterEach(() => {
  selectSkin('bolt')
  balanceMasked.value = false
})

function mountThemed(theme: 'bolt' | 'drift') {
  selectSkin(theme)
  return mount(ProfileView, {
    global: {
      stubs: {
        AppLayout: { template: '<main><slot /></main>' },
        ProfileIdentityBindingsSection: true,
        TotpSetupModal: true,
        teleport: true,
        transition: true,
      },
    },
  })
}

describe('ProfileView', () => {
  beforeEach(() => {
    vi.clearAllMocks()
    api.totpAPI.getStatus.mockResolvedValue({ feature_enabled: true, enabled: false })
    api.passkeyAPI.list.mockResolvedValue([])
    refreshUserMock.mockReset()
    fetchPublicSettingsMock.mockReset()
    refreshUserMock.mockResolvedValue(undefined)
    authState.refreshUser = refreshUserMock
    authState.user = {
      id: 1,
      username: 'alice',
      email: 'alice@example.com',
      role: 'user',
      balance: 10,
      concurrency: 2,
      status: 'active',
      allowed_groups: null,
      balance_notify_enabled: true,
      balance_notify_threshold: null,
      balance_notify_extra_emails: [],
      created_at: '2026-04-20T00:00:00Z',
      updated_at: '2026-04-20T00:00:00Z'
    }
    fetchPublicSettingsMock.mockResolvedValue({
      contact_info: '',
      balance_low_notify_enabled: false,
      balance_low_notify_threshold: 0,
      linuxdo_oauth_enabled: true,
      wechat_oauth_enabled: true,
      wechat_oauth_open_enabled: true,
      wechat_oauth_mp_enabled: false,
      oidc_oauth_enabled: true,
      oidc_oauth_provider_name: 'OIDC'
    })
  })

  it.each(['bolt', 'drift'] as const)('keeps profile and security actions reachable with real settings in %s', async (theme) => {
    authState.user = {
      ...authState.user, email_bound: true, avatar_url: '/avatar.jpg',
      balance_notify_extra_emails: [
        { email: 'alerts@example.org', verified: true, disabled: false },
        { email: 'pending@example.net', verified: false },
        { email: 'disabled@example.cn', verified: true, disabled: true },
      ],
    }
    fetchPublicSettingsMock.mockResolvedValue({
      contact_info: 'QQ:12345678\nQQ群:98765432\n工作日 9:00', balance_low_notify_enabled: true,
      balance_low_notify_threshold: 8, passkey_enabled: true, oidc_oauth_enabled: true,
      oidc_oauth_provider_name: 'Partner ID',
    })
    const view = mountThemed(theme)
    await flushPromises()
    expect(view.findAll('.account-panel')).toHaveLength(4)
    expect(view.find('.bolt-profile-hero .bunny').exists()).toBe(theme === 'bolt')
    expect(view.find('.pixel-hero').exists()).toBe(theme === 'drift')
    expect(view.get('[data-testid=profile-overview-metric-concurrency]').text()).toContain('2')
    expect(view.get('[data-testid=profile-overview-metric-member-since]').text()).toContain('2026-04-20')
    expect(view.get('.avatar img').attributes('src')).toBe('/avatar.jpg')
    expect(view.get('.identity').text()).toContain('al***@example.com')
    expect(view.get('.account-contact').text()).toContain('工作日 9:00')
    expect(view.findAll('.account-contact a').map(a => a.attributes('href'))).toEqual([
      expect.stringContaining('uin=12345678'), expect.stringContaining('uin=98765432'),
    ])
    expect(view.get('.account-alerts').text()).toContain('al***@example.org')
    expect(view.get('.account-alerts').text()).not.toMatch(/example\.(net|cn|com)/)
    await view.get('.account-alerts .account-setting button').trigger('click')
    expect(view.get('.account-alerts input[type=number]').attributes('placeholder')).toContain('$8')
    expect(view.get('.account-alerts').text()).toContain('pending@example.net')
    await view.get('[data-testid=profile-overview-metric-balance] button').trigger('click')
    expect(view.text()).not.toContain('$10.00')
    await view.get('.identity button:last-child').trigger('click')
    expect(view.find('.bolt-profile-dialog').exists()).toBe(theme === 'bolt')
    expect(view.find('[data-testid=profile-avatar-file-input]').exists()).toBe(true)
    expect(view.get<HTMLInputElement>('#username').element.value).toBe('alice')
    await view.get('.modal-header button').trigger('click')
    await view.get('[data-testid=profile-auth-bindings-panel] button').trigger('click')
    expect(view.getComponent({ name: 'ProfileIdentityBindingsSection' }).props()).toMatchObject({
      oidcEnabled: true, oidcProviderName: 'Partner ID',
    })
    await view.get('.modal-header button').trigger('click')
    await view.get('.account-security button').trigger('click')
    expect(view.find('#confirm_password').exists()).toBe(true)
    await view.get('.modal-header button').trigger('click')
    await view.get('.account-passkeys button').trigger('click')
    expect(view.find('#passkey-add-password').exists()).toBe(true)
    expect(api.passkeyAPI.list).toHaveBeenCalledTimes(1)
    expect(api.totpAPI.getStatus).toHaveBeenCalledTimes(1)
    expect(api.userAPI.updateProfile).not.toHaveBeenCalled()
  })

  it.each(['bolt', 'drift'] as const)('hides unconfigured panels and unavailable security actions in %s', async (theme) => {
    authState.user = { ...authState.user, email: 'placeholder@oauth.invalid', username: '' }
    api.totpAPI.getStatus.mockResolvedValue({ feature_enabled: false, enabled: false })
    const view = mountThemed(theme)
    await flushPromises()
    expect(view.findAll('.account-panel')).toHaveLength(2)
    expect(view.find('.account-contact').exists()).toBe(false)
    expect(view.find('.account-alerts').exists()).toBe(false)
    expect(view.text()).not.toContain('oauth.invalid')
    const security = view.get('.account-security').text()
    expect(security).toContain('profile.totp.title')
    expect(security).toContain('profile.totp.description')
    expect(security).toContain('profile.totp.featureDisabledHint')
    expect(security).toContain('profile.passkey.description')
    expect(security).toContain('profile.passkey.featureDisabled')
    expect(security).not.toContain('profile.passkey.empty')
    expect(view.get('.account-security').findAll('button')).toHaveLength(1)
    expect(api.passkeyAPI.list).not.toHaveBeenCalled()
  })

  it('shows the account fallback and binding sources in Bolt, and closes the editor on a theme change', async () => {
    authState.user = { ...authState.user, avatar_source: 'dingtalk', username_source: 'wechat' }
    const view = mountThemed('bolt')
    await flushPromises()
    expect(view.get('.avatar').text()).toBe('AL')
    expect(view.get('.account-bindings').text()).toContain('profile.authBindings.source.avatar')
    expect(view.get('.account-bindings').text()).toContain('profile.authBindings.source.username')
    await view.get('.avatar').trigger('click')
    expect(view.find('.bolt-editors #username').exists()).toBe(true)
    selectSkin('drift')
    await flushPromises()
    expect(view.find('.bolt-profile').exists()).toBe(false)
    expect(view.find('.pixel-profile').exists()).toBe(true)
    expect(view.find('.modal-overlay').exists()).toBe(false)
    expect(document.body.classList.contains('modal-open')).toBe(false)
  })

  it('keeps the classic single-column profile shell without separate stat cards', async () => {
    selectSkin('classic')
    const wrapper = mount(ProfileView, {
      global: {
        stubs: {
          AppLayout: { template: '<div><slot /></div>' },
          StatCard: { template: '<div class="stat-card" />' },
          ProfileInfoCard: { template: '<div data-testid="profile-info-card" />' },
          ProfileBalanceNotifyCard: { template: '<div data-testid="profile-balance-notify-card" />' },
          ProfilePasswordForm: { template: '<div data-testid="profile-password-form" />' },
          ProfileTotpCard: { template: '<div data-testid="profile-totp-card" />' },
          Icon: true
        }
      }
    })

    await flushPromises()

    expect(wrapper.findAll('.stat-card')).toHaveLength(0)
    expect(wrapper.get('[data-testid="profile-shell"]').exists()).toBe(true)
    expect(wrapper.get('[data-testid="profile-shell"]').html()).toContain('profile-info-card')
    expect(wrapper.get('[data-testid="profile-shell"]').html()).toContain('profile-password-form')
    expect(wrapper.get('[data-testid="profile-shell"]').html()).toContain('profile-totp-card')
  })
})
