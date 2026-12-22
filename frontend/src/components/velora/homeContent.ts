export const features = [
  {
    art: 'key',
    tag: 'home.tags.subscriptionToApi',
    title: 'home.features.unifiedGateway',
    description: 'home.features.unifiedGatewayDesc',
  },
  {
    art: 'shield',
    tag: 'home.tags.stickySession',
    title: 'home.features.multiAccount',
    description: 'home.features.multiAccountDesc',
  },
  {
    art: 'coin',
    tag: 'home.tags.realtimeBilling',
    title: 'home.features.balanceQuota',
    description: 'home.features.balanceQuotaDesc',
  },
] as const

export const providers = [
  { platform: 'anthropic', label: 'home.providers.claude' },
  { platform: 'openai' },
  { platform: 'gemini', label: 'home.providers.gemini' },
  { platform: 'antigravity', label: 'home.providers.antigravity' },
] as const
