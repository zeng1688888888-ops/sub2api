import { flushPromises, mount } from '@vue/test-utils'
import { createPinia } from 'pinia'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { nextTick, ref } from 'vue'
import { createMemoryHistory, createRouter } from 'vue-router'
import { selectSkin, setAdminAppearance } from '@/composables/appearance'
import i18n, { initI18n } from '@/i18n'
import { useAppStore, useAuthStore } from '@/stores'
import AppLayout from '../AppLayout.vue'

const desktop = ref(true)
vi.mock('@vueuse/core', async (importOriginal) => ({
  ...await importOriginal<typeof import('@vueuse/core')>(),
  useMediaQuery: () => desktop,
}))

async function mountLayout(withHeading = true) {
  const pinia = createPinia()
  useAuthStore(pinia).$patch({ user: { role: 'user', username: 'preview' } })
  useAppStore(pinia).$patch({ cachedPublicSettings: { payment_enabled: false } })
  const router = createRouter({
    history: createMemoryHistory(),
    routes: [{ path: '/:pathMatch(.*)*', component: AppLayout, meta: { title: 'Page title' } }],
  })
  await router.push('/dashboard')
  return mount(AppLayout, {
    global: {
      plugins: [pinia, router, i18n],
      stubs: { VersionBadge: true, AnnouncementBell: true, SubscriptionProgressMini: true },
    },
    slots: withHeading ? { heading: '<h2>Hello</h2>', action: '<button id="create">Create</button>' } : {},
  })
}

describe('dashboard header', () => {
  beforeEach(async () => {
    await initI18n()
    selectSkin('bolt')
    desktop.value = true
  })

  it('keeps the action in a single place as the theme and viewport change', async () => {
    const wrapper = await mountLayout()
    expect(wrapper.get('header nav').exists()).toBe(true)
    expect(wrapper.get('header .header-actions #create').text()).toBe('Create')
    expect(wrapper.findAll('#create')).toHaveLength(1)
    expect(wrapper.find('.page-intro').exists()).toBe(false)
    expect(wrapper.get('main h2').text()).toBe('Hello')

    selectSkin('drift')
    await nextTick()
    expect(wrapper.find('aside nav').exists()).toBe(true)
    expect(wrapper.find('header #create').exists()).toBe(false)
    expect(wrapper.get('main #create').text()).toBe('Create')

    desktop.value = false
    selectSkin('bolt')
    await nextTick()
    expect(wrapper.find('header nav').exists()).toBe(false)
    expect(wrapper.findAll('#create')).toHaveLength(1)
    expect(wrapper.find('main #create').exists()).toBe(true)
    wrapper.unmount()
  })

  it('restores the original admin background and header without overwriting the personal skin', async () => {
    selectSkin('drift')
    const wrapper = await mountLayout(false)
    try {
      expect(wrapper.find('.pixel-shell').exists()).toBe(true)
      expect(wrapper.find('header .skin-switch').exists()).toBe(true)
      setAdminAppearance(true)
      await nextTick()
      expect(wrapper.find('.bg-mesh-gradient').exists()).toBe(true)
      expect(wrapper.find('.pixel-shell, .top-nav, .app-header, header .skin-switch').exists()).toBe(false)
      expect(wrapper.find('aside nav').exists()).toBe(true)
      setAdminAppearance(false)
      await nextTick()
      expect(wrapper.find('.bg-mesh-gradient').exists()).toBe(false)
      expect(wrapper.find('.pixel-shell').exists()).toBe(true)
      expect(wrapper.find('header .skin-switch').exists()).toBe(true)
    } finally {
      setAdminAppearance(false)
      wrapper.unmount()
    }
  })

  it('keeps the main destinations directly accessible without a More menu', async () => {
    const wrapper = await mountLayout(false)
    expect(wrapper.get('.page-intro h1').text()).toBe('Page title')
    expect(wrapper.find('nav a[href="/purchase"]').exists()).toBe(false)
    expect(wrapper.find('.sidebar-section > a[href="/keys"]').exists()).toBe(true)
    expect(wrapper.find('.sidebar-section > a[href="/usage"]').exists()).toBe(true)
    expect(wrapper.find('.more-links').exists()).toBe(false)
    expect(wrapper.findAll('nav a[href="/usage"]')).toHaveLength(1)
    wrapper.unmount()
  })

  it('swaps QQ binding and subscriptions only in the Bolt user navigation', async () => {
    const wrapper = await mountLayout(false)
    const app = useAppStore()
    const paths = () => wrapper.findAll('nav a').map(link => link.attributes('href'))
      .filter(path => ['/keys', '/subscriptions', '/redeem', '/checkin', '/stardrop', '/qq-binding'].includes(path))
    app.$patch({ cachedPublicSettings: { qq_club_enabled: true, subscription_enabled: true } })
    for (const theme of ['bolt', 'drift', 'classic'] as const) {
      selectSkin(theme)
      for (const wide of [true, false]) {
        desktop.value = wide
        await nextTick()
        expect(paths()).toEqual(theme === 'bolt'
          ? ['/keys', '/qq-binding', '/redeem', '/checkin', '/stardrop', '/subscriptions']
          : ['/keys', '/subscriptions', '/redeem', '/checkin', '/stardrop', '/qq-binding'])
      }
    }
    selectSkin('bolt')
    app.$patch({ cachedPublicSettings: { qq_club_enabled: false } })
    await nextTick()
    expect(paths()).toEqual(['/keys', '/subscriptions', '/redeem', '/checkin', '/stardrop'])
    wrapper.unmount()
  })

  it('keeps the configured user destinations, icons and order across theme and viewport changes', async () => {
    const wrapper = await mountLayout(false)
    const app = useAppStore()
    const item = { visibility: 'user' as const, url: 'md:guide', icon_svg: '', sort_order: 2 }
    app.$patch({ cachedPublicSettings: { custom_menu_items: [
      { ...item, id: 'guide', label: 'Guide' },
      { ...item, id: 'staff', label: 'Staff', visibility: 'admin' },
      { ...item, id: 'help', label: 'Support', sort_order: 1, icon_svg: '<svg viewBox="0 0 24 24"><path d="M1 1h3"/></svg>' },
    ] } })
    for (const theme of ['bolt', 'drift', 'classic'] as const) {
      selectSkin(theme)
      for (const wide of [true, false]) {
        desktop.value = wide
        await nextTick()
        const entries = wrapper.findAll('nav a[href^="/custom/"]')
        expect(entries.map(a => a.attributes('href'))).toEqual(['/custom/help', '/custom/guide'])
        expect(entries[0].find('svg path').exists()).toBe(true)
        expect(wrapper.find('nav a[href^="/admin"]').exists()).toBe(false)
      }
    }
    app.$patch({ cachedPublicSettings: { custom_menu_items: [] } })
    await nextTick()
    expect(wrapper.find('nav a[href^="/custom/"]').exists()).toBe(false)
    wrapper.unmount()
  })

  it('opens the profile from the avatar menu without duplicating it in the top nav', async () => {
    const wrapper = await mountLayout(false)
    expect(wrapper.find('header nav a[href="/profile"]').exists()).toBe(false)
    await wrapper.get('.header-user > button').trigger('click')
    await wrapper.get('.header-user a[href="/profile"]').trigger('click')
    await flushPromises()
    expect(wrapper.vm.$route.path).toBe('/profile')
    expect(wrapper.find('header nav a[href="/profile"]').exists()).toBe(false)

    desktop.value = false
    await nextTick()
    expect(wrapper.find('aside nav a[href="/profile"]').exists()).toBe(true)
    wrapper.unmount()
  })
})
