export function qqGroupHref(number: string) {
  return `mqqapi://card/show_pslcard?src_type=internal&version=1&uin=${encodeURIComponent(number)}&card_type=group&source=qrcode`
}

export function qqChatHref(number: string, mobile: boolean) {
  return mobile
    ? `mqqwpa://im/chat?chat_type=wpa&uin=${encodeURIComponent(number)}&version=1&src_type=web`
    : `tencent://message/?uin=${encodeURIComponent(number)}&Site=&Menu=yes`
}

// The site setting can also contain plain text such as email or service hours.
export function parseSiteContact(raw: string, mobile: boolean) {
  const links: { number: string; group: boolean; href: string }[] = []
  const text = raw
    .replace(
      /QQ\s*(群|group)?\s*(?:号)?\s*[:：]?\s*(\d{5,12})(?!\d)/gi,
      (_, group: string | undefined, number: string) => {
        const href = group ? qqGroupHref(number) : qqChatHref(number, mobile)
        if (!links.some((link) => link.href === href)) links.push({ number, group: !!group, href })
        return ''
      },
    )
    .replace(/^[\s,，、;；|]+|[\s,，、;；|]+$/g, '')
    .trim()
  return { links, text }
}
