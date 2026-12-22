import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { initializeAppearance, isDark, selectSkin, setAdminAppearance, skin, themeLogo, toggleTheme } from '../appearance'

describe('appearance preferences', () => {
  beforeEach(() => {
    localStorage.clear()
    vi.spyOn(window, 'matchMedia').mockReturnValue({ matches: false } as MediaQueryList)
  })

  afterEach(() => {
    setAdminAppearance(false)
    localStorage.clear()
    vi.restoreAllMocks()
  })

  it('uses Bolt for missing and unknown preferences', () => {
    initializeAppearance()
    expect(document.documentElement.dataset.skin).toBe('bolt')
    localStorage.setItem('velora.skin', 'unknown')
    initializeAppearance()
    expect(skin.value).toBe('bolt')
  })

  it('restores skin and light mode independently across startup and live switches', () => {
    localStorage.setItem('theme', 'dark')
    localStorage.setItem('velora.skin', 'drift')
    initializeAppearance()
    const logo = themeLogo.value
    expect(skin.value).toBe('drift')
    expect(document.documentElement.classList.contains('dark')).toBe(true)
    selectSkin('bolt')
    expect(themeLogo.value).not.toBe(logo)
    expect(localStorage.getItem('velora.skin')).toBe('bolt')
    expect(isDark.value).toBe(true)
    toggleTheme()
    expect(localStorage.getItem('theme')).toBe('light')
    expect(document.documentElement.classList.contains('dark')).toBe(false)
    expect(skin.value).toBe('bolt')
  })

  it('keeps the admin palette independent of the personal theme, including changes from other tabs', () => {
    localStorage.setItem('velora.skin', 'drift')
    localStorage.setItem('theme', 'dark')
    initializeAppearance()
    setAdminAppearance(true)
    expect(skin.value).toBe('classic')
    expect(document.documentElement.dataset.skin).toBe('classic')
    expect(localStorage.getItem('velora.skin')).toBe('drift')
    expect(isDark.value).toBe(true)
    setAdminAppearance(false)
    expect(skin.value).toBe('drift')
    expect(document.documentElement.dataset.skin).toBe('drift')

    setAdminAppearance(true)
    window.dispatchEvent(new StorageEvent('storage', { key: 'velora.skin', newValue: 'bolt' }))
    expect(document.documentElement.dataset.skin).toBe('classic')
    setAdminAppearance(false)
    expect(document.documentElement.dataset.skin).toBe('bolt')
  })

  it('applies changes made in another tab', () => {
    initializeAppearance()
    window.dispatchEvent(new StorageEvent('storage', { key: 'velora.skin', newValue: 'drift' }))
    expect(document.documentElement.dataset.skin).toBe('drift')
    window.dispatchEvent(new StorageEvent('storage', { key: 'theme', newValue: 'dark' }))
    expect(isDark.value).toBe(true)
  })

  it('restores the classic skin separately from dark mode and falls back to Bolt on reset', () => {
    localStorage.setItem('velora.skin', 'classic')
    localStorage.setItem('theme', 'dark')
    initializeAppearance()
    expect(skin.value).toBe('classic')
    expect(document.documentElement.dataset.skin).toBe('classic')
    const logo = themeLogo.value
    window.dispatchEvent(new StorageEvent('storage', { key: 'velora.skin', newValue: null }))
    expect(skin.value).toBe('bolt')
    expect(themeLogo.value).not.toBe(logo)
    expect(isDark.value).toBe(true)
  })
})
