import { sanitizeUrl } from '@/utils/url'

export const defaultBrand = 'velora'
export const publicSite = 'https://velora-api.com/'

// Respect custom deployments while mapping legacy defaults to our public brand.
export function displayBrand(name?: string | null): string {
  const label = name?.trim()
  return !label || /^sub2api$/i.test(label) ? defaultBrand : label
}

export function updateFavicon(logoUrl: string): void {
  const sanitizedLogoUrl = sanitizeUrl(logoUrl, {
    allowRelative: true,
    allowDataUrl: true,
  })
  if (!sanitizedLogoUrl) {
    return
  }

  let link = document.querySelector<HTMLLinkElement>('link[rel="icon"]')
  if (!link) {
    link = document.createElement('link')
    link.rel = 'icon'
    document.head.appendChild(link)
  }

  link.type = sanitizedLogoUrl.endsWith('.svg') ? 'image/svg+xml' : 'image/x-icon'
  link.href = sanitizedLogoUrl
}
