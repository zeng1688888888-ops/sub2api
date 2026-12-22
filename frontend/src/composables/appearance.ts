import { computed, readonly, ref } from 'vue'
import boltLogo from '@/assets/velora/bolt.svg'
import driftLogo from '@/assets/velora/drift.svg'
import classicLogo from '@/assets/velora/classic.svg'

export const skins = ['bolt', 'drift', 'classic'] as const
export type Skin = (typeof skins)[number]
export const defaultSkin = skins[0]
const logos: Record<Skin, string> = { bolt: boltLogo, drift: driftLogo, classic: classicLogo }
const preference = 'velora.skin'
const preferredSkin = ref<Skin>(defaultSkin)
const adminOverride = ref(false)
export const adminPage = readonly(adminOverride)
const dark = ref(false)
// Keep the dashboard and account header in sync while the balance is masked.
export const balanceMasked = ref(false)
export const skin = computed<Skin>(() => adminPage.value ? 'classic' : preferredSkin.value)
export const isDark = readonly(dark)
export const themeLogo = computed(() => logos[skin.value])

function applySkin(value: string | null) {
  preferredSkin.value = skins.find((id) => id === value) ?? defaultSkin
  document.documentElement.dataset.skin = skin.value
}

// Override the rendered palette, including teleported menus, without changing the user's preference.
export function setAdminAppearance(active: boolean) {
  adminOverride.value = active
  document.documentElement.dataset.skin = skin.value
}

function applyMode(value: string | null) {
  dark.value = value === 'dark' || (!value && window.matchMedia('(prefers-color-scheme: dark)').matches)
  document.documentElement.classList.toggle('dark', dark.value)
}

function syncPreferences(event: StorageEvent) {
  if (event.key === preference || event.key === null) applySkin(event.newValue)
  if (event.key === 'theme' || event.key === null) applyMode(event.newValue)
}

export function initializeAppearance() {
  // Let local preview links open the requested skin before the auth redirect.
  const preview = import.meta.env.DEV && new URLSearchParams(location.search).get('skin')
  const requested = skins.find(id => id === preview)
  if (requested) localStorage.setItem(preference, requested)
  applySkin(localStorage.getItem(preference))
  applyMode(localStorage.getItem('theme'))
  window.addEventListener('storage', syncPreferences)
}

export function selectSkin(value: Skin) {
  applySkin(value)
  localStorage.setItem(preference, value)
}

export function toggleTheme() {
  const value = dark.value ? 'light' : 'dark'
  applyMode(value)
  localStorage.setItem('theme', value)
}
