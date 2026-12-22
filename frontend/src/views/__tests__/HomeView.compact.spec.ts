import { beforeEach, describe, expect, it, vi } from 'vitest'
import { nextTick } from 'vue'
import { mount, RouterLinkStub } from '@vue/test-utils'

import HomeView from '../HomeView.vue'
import { selectSkin, type Skin } from '@/composables/appearance'
import { isMobileDevice } from '@/utils/device'

vi.mock('@/utils/device', () => ({ isMobileDevice: vi.fn(() => false) }))

const { appStore, authStore } = vi.hoisted(() => ({
  appStore: {
    cachedPublicSettings: {} as Record<string, unknown>,
    siteName: 'Fallback site',
    siteLogo: '',
    docUrl: '',
    publicSettingsLoaded: true,
    fetchPublicSettings: vi.fn(),
  },
  authStore: {
    isAuthenticated: false,
    isAdmin: false,
    user: null as { email?: string } | null,
    checkAuth: vi.fn(),
  },
}))

vi.mock('@/stores', () => ({
  useAppStore: () => appStore,
  useAuthStore: () => authStore,
}))

vi.mock('@/stores/app', () => ({
  useAppStore: () => appStore,
}))

vi.mock('vue-i18n', async (importOriginal) => {
  const actual = await importOriginal<typeof import('vue-i18n')>()
  return {
    ...actual,
    useI18n: () => ({ t: (key: string) => key }),
  }
})

function mountHome(settings: Record<string, unknown> = {}) {
  appStore.cachedPublicSettings = {
    site_name: 'Test site',
    site_subtitle: 'Test subtitle',
    ...settings,
  }

  return mount(HomeView, {
    global: {
      stubs: {
        Transition: true,
        RouterLink: RouterLinkStub,
        LocaleSwitcher: { template: '<div data-testid="locale-switcher" />' },
        Icon: { template: '<span data-testid="icon" />' },
      },
    },
  })
}

function compactDestination(wrapper: ReturnType<typeof mountHome>) {
  return wrapper.get('[data-testid="compact-home"]').findComponent(RouterLinkStub).props('to')
}

async function chooseTheme(wrapper: ReturnType<typeof mountHome>, id: Skin) {
  await wrapper.get('.skin-switch').trigger('click')
  document.querySelector<HTMLButtonElement>(`[role="dialog"] [data-theme="${id}"]`)!.click()
  await nextTick()
  expect(document.querySelector('[role="dialog"]')).toBeNull()
}

describe('HomeView compact mode', () => {
  beforeEach(() => {
    authStore.isAuthenticated = false
    authStore.isAdmin = false
    authStore.user = null
    authStore.checkAuth.mockClear()
    appStore.fetchPublicSettings.mockClear()
    localStorage.clear()
    selectSkin('bolt')
    vi.spyOn(window, 'matchMedia').mockReturnValue({ matches: false } as MediaQueryList)
  })

  it.each([
    ['Subscription to API Conversion Platform', 'velora.subtitle'],
    ['Custom tagline', 'Custom tagline'],
  ])('renders the correct cover subtitle for %s', (site_subtitle, expected) => {
    const wrapper = mountHome({ site_subtitle })
    expect(wrapper.get('.cover-copy h2').text()).toBe(expected)
    wrapper.unmount()
  })

  it('changes both the artwork and brand on a compact legacy home', async () => {
    const wrapper = mountHome({ compact_home_enabled: true, site_name: 'Sub2API' })
    expect(wrapper.get('.cover-logo').text()).toBe('velora')
    expect(wrapper.find('.bunny').exists()).toBe(true)
    await chooseTheme(wrapper, 'drift')
    expect(wrapper.find('.robot').exists()).toBe(true)
    expect(wrapper.find('.bunny').exists()).toBe(false)
    expect(wrapper.get('.drift-title img').attributes('alt')).toBe('velora')
    expect(localStorage.getItem('velora.skin')).toBe('drift')
    wrapper.unmount()
  })

  it('marks the current theme and dismisses the picker without applying a change', async () => {
    const wrapper = mountHome()
    const trigger = wrapper.get('.skin-switch')
    expect(trigger.attributes('aria-haspopup')).toBe('dialog')
    await trigger.trigger('click')
    expect(trigger.attributes('aria-expanded')).toBe('true')
    expect(Array.from(document.querySelectorAll<HTMLElement>('[data-theme]'), (el) => el.dataset.theme))
      .toEqual(['bolt', 'drift', 'classic'])
    expect(document.querySelector('[data-theme="bolt"] .default-tag')?.textContent).toContain('velora.defaultTheme')
    expect(document.querySelectorAll('.default-tag')).toHaveLength(1)
    expect(document.querySelector('[data-theme="bolt"]')?.getAttribute('aria-pressed')).toBe('true')
    expect(document.querySelector('[data-theme="drift"]')?.getAttribute('aria-pressed')).toBe('false')
    document.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape' }))
    await nextTick()
    expect(trigger.attributes('aria-expanded')).toBe('false')
    await trigger.trigger('click')
    document.querySelector<HTMLElement>('[role="dialog"]')!.click()
    await nextTick()
    expect(document.querySelector('[role="dialog"]')).toBeNull()
    expect(localStorage.getItem('velora.skin')).toBe('bolt')
    expect(localStorage.getItem('theme')).toBeNull()
    wrapper.unmount()
  })

  it('keeps the selected light or dark mode across theme changes', async () => {
    const wrapper = mountHome()
    await wrapper.get('.mode').trigger('click')
    const mode = localStorage.getItem('theme')
    expect(mode).toBe('dark')
    await chooseTheme(wrapper, 'drift')
    expect(wrapper.get('.skin-switch').text()).toContain('velora.drift')
    expect(localStorage.getItem('theme')).toBe(mode)
    await chooseTheme(wrapper, 'bolt')
    expect(localStorage.getItem('velora.skin')).toBe('bolt')
    expect(localStorage.getItem('theme')).toBe(mode)
    await wrapper.get('.mode').trigger('click')
    wrapper.unmount()
  })

  it('renders custom HTML ahead of compact mode', () => {
    const wrapper = mountHome({
      compact_home_enabled: true,
      home_content: '<section id="custom-home">Custom home</section>',
    })

    expect(wrapper.get('#custom-home').text()).toBe('Custom home')
    expect(wrapper.find('[data-testid="compact-home"]').exists()).toBe(false)
  })

  it('switches to the original landing page, retaining velora branding, contact and documentation', async () => {
    const wrapper = mountHome({ site_name: 'Sub2API', doc_url: 'https://docs.example.com/', contact_info: 'QQ:123450001 QQ群:123450002' })
    await chooseTheme(wrapper, 'classic')
    expect(localStorage.getItem('velora.skin')).toBe('classic')
    expect(wrapper.get('.classic-home h1').text()).toBe('velora')
    expect(wrapper.get('.terminal-window').text()).toContain('/v1/messages')
    expect(wrapper.find('.world-cover').exists()).toBe(false)
    expect(wrapper.findAll('article')).toHaveLength(3)
    expect(wrapper.get('footer a').attributes('href')).toBe('https://docs.example.com/')
    await wrapper.get('[data-testid="contact-button"]').trigger('click')
    expect(document.querySelectorAll('[role="dialog"] a')).toHaveLength(2)
    document.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape' }))
    await nextTick()
    await chooseTheme(wrapper, 'bolt')
    expect(wrapper.find('.bunny').exists()).toBe(true)
    expect(wrapper.find('.classic-home').exists()).toBe(false)
    wrapper.unmount()
  })

  it('preserves compact mode, the custom brand and the dashboard link on the classic home', async () => {
    authStore.isAuthenticated = true
    const wrapper = mountHome({ compact_home_enabled: true, site_logo: '/my-brand.svg' })
    await chooseTheme(wrapper, 'classic')
    expect(compactDestination(wrapper)).toBe('/dashboard')
    expect(wrapper.get('.classic-home h1').text()).toBe('Test site')
    expect(wrapper.get('main img').attributes('src')).toBe('/my-brand.svg')
    expect(wrapper.find('.terminal-container').exists()).toBe(false)
    expect(wrapper.find('article').exists()).toBe(false)
    await chooseTheme(wrapper, 'drift')
    expect(wrapper.find('.robot').exists()).toBe(true)
    wrapper.unmount()
  })

  it('renders custom URL content ahead of compact mode', () => {
    const wrapper = mountHome({
      compact_home_enabled: true,
      home_content: ' https://example.com/home ',
    })

    expect(wrapper.get('iframe').attributes('src')).toBe('https://example.com/home')
    expect(wrapper.find('[data-testid="compact-home"]').exists()).toBe(false)
  })

  it('treats whitespace-only custom content as empty and selects compact mode', () => {
    const wrapper = mountHome({ compact_home_enabled: true, home_content: ' \n\t ' })

    expect(wrapper.get('[data-testid="compact-home"]').text()).toContain('Test site')
  })

  it.each([undefined, false])('selects the default home when compact mode is %s', (enabled) => {
    const settings = enabled === undefined ? {} : { compact_home_enabled: enabled }
    const wrapper = mountHome(settings)

    expect(wrapper.find('[data-testid="compact-home"]').exists()).toBe(false)
    expect(wrapper.find('.terminal-container').exists()).toBe(true)
    expect(wrapper.find('footer a').exists()).toBe(false)
  })

  it('keeps the API demo and footer out of compact mode', () => {
    const wrapper = mountHome({ compact_home_enabled: true })
    expect(wrapper.find('.terminal-container').exists()).toBe(false)
    expect(wrapper.find('footer').exists()).toBe(false)
    wrapper.unmount()
  })

  it('retains the feature list, models and configured footer after switching themes', async () => {
    const wrapper = mountHome({ doc_url: 'https://docs.example.com/', site_logo: '/custom.svg' })
    const sticker = wrapper.get('.terminal-container img').attributes('src')
    await chooseTheme(wrapper, 'drift')

    expect(wrapper.get('.terminal-container img').attributes('src')).not.toBe(sticker)
    expect(wrapper.findAll('.features article')).toHaveLength(3)
    expect(wrapper.findAll('.model-list small').map((item) => item.text())).toEqual([
      ...Array(4).fill('home.providers.supported'),
      'home.providers.soon',
    ])
    expect(wrapper.get('footer img').attributes('src')).toBe('/custom.svg')
    expect(wrapper.get('footer').text()).toContain('Test site')
    expect(wrapper.findAll('footer a').map((link) => link.attributes('href'))).toEqual([
      'https://docs.example.com/',
    ])
    wrapper.unmount()
  })

  it('replays only the sample output and keeps focus on the same button', async () => {
    const wrapper = mountHome()
    const example = wrapper.get('.terminal-container')
    const sample = example.get('code').element
    const replay = example.get('button')
    await replay.trigger('click')
    expect(example.get('code').element).not.toBe(sample)
    expect(example.get('button').element).toBe(replay.element)
    expect(example.text()).toContain('/v1/messages')
    expect(example.text()).toContain('200 OK')
    wrapper.unmount()
  })

  it('links unauthenticated visitors to login', () => {
    expect(compactDestination(mountHome({ compact_home_enabled: true }))).toBe('/login')
  })

  it('links authenticated users to their dashboard', () => {
    authStore.isAuthenticated = true

    expect(compactDestination(mountHome({ compact_home_enabled: true }))).toBe('/dashboard')
  })

  it('links administrators to the admin dashboard', () => {
    authStore.isAuthenticated = true
    authStore.isAdmin = true

    const wrapper = mountHome({ compact_home_enabled: true })
    expect(compactDestination(wrapper)).toBe('/admin/dashboard')
    expect(authStore.checkAuth).toHaveBeenCalledOnce()
    expect(appStore.fetchPublicSettings).not.toHaveBeenCalled()
  })

  it('temporarily hides the public resource links from the home navigation', () => {
    const wrapper = mountHome({
      model_plaza_enabled: true,
      model_plaza_require_auth: false,
      channel_monitor_enabled: true,
      doc_url: 'https://docs.example.com/',
    })

    expect(wrapper.find('.cover-links').exists()).toBe(false)
    expect(wrapper.find('[href="/key-usage"]').exists()).toBe(false)
    expect(wrapper.find('[href="/model-plaza"]').exists()).toBe(false)
    expect(wrapper.find('[href="/monitor"]').exists()).toBe(false)
    expect(wrapper.find('footer a[href="https://docs.example.com/"]').exists()).toBe(true)
    wrapper.unmount()
  })

  it.each(['bolt', 'drift', 'classic'] as const)('hides empty contacts and supports plain text on %s', async theme => {
    selectSkin(theme)
    for (const contact_info of [undefined, '', '  ']) {
      const wrapper = mountHome({ contact_info })
      expect(wrapper.find('[data-testid="contact-button"]').exists()).toBe(false)
      wrapper.unmount()
    }
    const wrapper = mountHome({ contact_info: 'Support desk' })
    await wrapper.get('[data-testid="contact-button"]').trigger('click')
    const dialog = document.querySelector('[role="dialog"]')
    expect(dialog?.textContent).toContain('Support desk')
    expect(dialog?.querySelectorAll('a')).toHaveLength(0)
    wrapper.unmount()
  })

  it.each([
    { mobile: false, chatUrl: 'tencent://message/?uin=123450001&Site=&Menu=yes' },
    { mobile: true, chatUrl: 'mqqwpa://im/chat?chat_type=wpa&uin=123450001&version=1&src_type=web' },
  ])('links to QQ chat and the group card from the hero action (mobile: $mobile)', async ({ mobile, chatUrl }) => {
    vi.mocked(isMobileDevice).mockReturnValueOnce(mobile)
    const wrapper = mountHome({ contact_info: 'QQ:123450001 QQ群:123450002' })

    expect(wrapper.get('[data-testid="contact-button"]').text()).toBe('velora.contact')
    await wrapper.get('[data-testid="contact-button"]').trigger('click')
    await nextTick()

    const dialog = document.querySelector('[role="dialog"]')
    const links = dialog!.querySelectorAll('a')
    expect(links).toHaveLength(2)
    expect(links[0].textContent).toContain('QQ:123450001')
    expect(links[0].getAttribute('href')).toBe(chatUrl)
    expect(links[1].textContent).toContain('velora.qqGroup:123450002')
    expect(links[1].getAttribute('href')).toBe(
      'mqqapi://card/show_pslcard?src_type=internal&version=1&uin=123450002&card_type=group&source=qrcode',
    )
    expect(dialog?.textContent).not.toContain('velora.hint')
    wrapper.unmount()
  })
})
