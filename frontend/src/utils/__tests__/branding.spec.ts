import { beforeEach, describe, expect, it } from 'vitest'
import { displayBrand, updateFavicon } from '@/utils/branding'

describe('updateFavicon', () => {
  beforeEach(() => {
    document.head.innerHTML = '<link rel="icon" href="/logo.svg">'
  })

  it('replaces the default favicon with the configured logo', () => {
    updateFavicon('https://example.com/custom-logo.png')

    const link = document.querySelector<HTMLLinkElement>('link[rel="icon"]')
    expect(link?.href).toBe('https://example.com/custom-logo.png')
  })

  it('ignores unsafe logo URLs', () => {
    updateFavicon('javascript:alert(1)')

    const link = document.querySelector<HTMLLinkElement>('link[rel="icon"]')
    expect(link?.getAttribute('href')).toBe('/logo.svg')
  })
})

describe('displayBrand', () => {
  it('replaces legacy defaults without overriding a custom deployment name', () => {
    expect(displayBrand('  Sub2API ')).toBe('velora')
    expect(displayBrand('sub2api')).toBe('velora')
    expect(displayBrand(null)).toBe('velora')
    expect(displayBrand('  Studio One  ')).toBe('Studio One')
  })
})
