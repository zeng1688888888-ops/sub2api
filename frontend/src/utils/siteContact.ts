// The site setting can also contain plain text such as email or service hours.
export function parseSiteContact(raw: string, mobile: boolean) {
  const links: { number: string; group: boolean; href: string }[] = []
  const text = raw
    .replace(
      /QQ\s*(群|group)?\s*(?:号)?\s*[:：]?\s*(\d{5,12})(?!\d)/gi,
      (_, group: string | undefined, number: string) => {
        const href = group
          ? `mqqapi://card/show_pslcard?src_type=internal&version=1&uin=${number}&card_type=group&source=qrcode`
          : mobile
            ? `mqqwpa://im/chat?chat_type=wpa&uin=${number}&version=1&src_type=web`
            : `tencent://message/?uin=${number}&Site=&Menu=yes`
        if (!links.some((link) => link.href === href)) links.push({ number, group: !!group, href })
        return ''
      },
    )
    .replace(/^[\s,，、;；|]+|[\s,，、;；|]+$/g, '')
    .trim()
  return { links, text }
}
