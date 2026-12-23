<template>
  <AppLayout>
    <template v-if="skin === 'drift'" #heading>
      <PixelHero kind="subscriptions">
        <div class="pixel-row"><img class="pixel-icon" :src="art.subs" alt="" />{{ t('nav.mySubscriptions') }}</div>
        <h2>{{ loading ? '…' : t('common.total') + ' · ' + subscriptions.length }}</h2>
      </PixelHero>
    </template>
    <div class="space-y-6" :class="{ 'pixel-subscriptions': skin === 'drift', 'plan-library': themed }">
      <!-- Loading State -->
      <div v-if="loading" class="flex justify-center py-12">
        <div
          class="h-8 w-8 animate-spin rounded-full border-2 border-primary-500 border-t-transparent"
        ></div>
      </div>

      <!-- Empty State -->
      <div v-else-if="subscriptions.length === 0" class="card subscriptions-empty p-12 text-center">
        <img v-if="skin === 'drift'" :src="art.subs" alt="" class="mx-auto mb-4" />
        <div
          v-else
          class="mx-auto mb-4 flex h-16 w-16 items-center justify-center rounded-full bg-gray-100 dark:bg-dark-700"
        >
          <Icon name="creditCard" size="xl" class="text-gray-400" />
        </div>
        <h3 class="mb-2 text-lg font-semibold text-gray-900 dark:text-white">
          {{ t('userSubscriptions.noActiveSubscriptions') }}
        </h3>
        <p class="text-gray-500 dark:text-dark-400">
          {{ t('userSubscriptions.noActiveSubscriptionsDesc') }}
        </p>
      </div>

      <div v-else-if="themed" class="plan-filters" role="group" :aria-label="t('common.status')">
        <button
          v-for="tab in tabs" :key="tab.status" type="button" :data-status="tab.status"
          :disabled="!tab.count" :aria-pressed="currentStatus === tab.status" @click="selectedStatus = tab.status"
        >
          {{ tab.status === 'active' ? t('userSubscriptions.inUse') : t(`userSubscriptions.status.${tab.status}`) }}
          <b>{{ tab.count }}</b>
        </button>
      </div>

      <!-- Subscriptions Grid -->
      <div v-if="!loading && subscriptions.length" class="grid gap-6 lg:grid-cols-2">
        <div
          v-for="subscription in visibleSubscriptions"
          :key="subscription.id"
          class="plan-card overflow-hidden rounded-2xl border bg-white dark:bg-dark-800"
          :class="platformBorderClass(subscription.group?.platform || '')"
        >
          <!-- Header -->
          <div
            class="plan-head flex items-center justify-between border-b border-gray-100 p-4 dark:border-dark-700"
          >
            <div class="flex items-center gap-3">
              <div :class="['h-1.5 w-1.5 shrink-0 rounded-full', platformAccentDotClass(subscription.group?.platform || '')]" />
              <div>
                <div class="flex items-center gap-2">
                  <h3 class="font-semibold text-gray-900 dark:text-white">
                    {{ subscription.group?.name || `Group #${subscription.group_id}` }}
                  </h3>
                  <span :class="['rounded-md border px-2 py-0.5 text-[11px] font-medium', platformBadgeClass(subscription.group?.platform || '')]">
                    {{ platformLabel(subscription.group?.platform || '') }}
                  </span>
                </div>
                <p v-if="subscription.group?.description" class="mt-0.5 text-xs text-gray-500 dark:text-dark-400">
                  {{ subscription.group.description }}
                </p>
                <div class="mt-1 flex flex-wrap gap-x-3 gap-y-1 text-[11px] text-gray-400 dark:text-gray-500">
                  <span>{{ t('payment.planCard.rate') }}: ×{{ subscription.group?.rate_multiplier ?? 1 }}</span>
                  <span v-if="subscriptionHasPeakRate(subscription)" class="text-amber-700 dark:text-amber-300">
                    {{ t('payment.planCard.peakRate') }}: {{ subscriptionPeakRateLabel(subscription) }}
                  </span>
                </div>
              </div>
            </div>
            <div class="flex items-center gap-2">
              <span
                :class="[
                  'rounded-full px-2 py-0.5 text-xs font-medium',
                  subscription.status === 'active'
                    ? 'bg-emerald-100 text-emerald-700 dark:bg-emerald-900/40 dark:text-emerald-300'
                    : subscription.status === 'expired'
                      ? 'bg-gray-100 text-gray-600 dark:bg-dark-700 dark:text-gray-400'
                      : 'bg-red-100 text-red-700 dark:bg-red-900/40 dark:text-red-300'
                ]"
              >
                {{ t(`userSubscriptions.status.${subscription.status}`) }}
              </span>
              <button
                v-if="subscription.status === 'active'"
                :class="['rounded-lg px-3 py-1.5 text-xs font-semibold text-white transition-colors', platformButtonClass(subscription.group?.platform || '')]"
                @click="router.push({ path: '/purchase', query: { tab: 'subscription', group: String(subscription.group_id) } })"
              >
                {{ t('payment.renewNow') }}
              </button>
            </div>
          </div>

          <!-- Usage Progress -->
          <div class="plan-quota space-y-4 p-4">
            <!-- Expiration Info -->
            <div v-if="subscription.expires_at" class="flex items-center justify-between text-sm">
              <span class="text-gray-500 dark:text-dark-400">{{
                t('userSubscriptions.expires')
              }}</span>
              <span :class="getExpirationClass(subscription.expires_at)">
                {{ formatExpirationDate(subscription.expires_at) }}
              </span>
            </div>
            <div v-else class="flex items-center justify-between text-sm">
              <span class="text-gray-500 dark:text-dark-400">{{
                t('userSubscriptions.expires')
              }}</span>
              <span class="text-gray-700 dark:text-gray-300">{{
                t('userSubscriptions.noExpiration')
              }}</span>
            </div>

            <!-- Daily Usage -->
            <div v-if="subscription.group?.daily_limit_usd" class="space-y-2">
              <div class="flex items-center justify-between">
                <span class="text-sm font-medium text-gray-700 dark:text-gray-300">
                  {{ t('userSubscriptions.daily') }}
                </span>
                <span class="text-sm text-gray-500 dark:text-dark-400">
                  ${{ (subscription.daily_usage_usd || 0).toFixed(2) }} / ${{
                    subscription.group.daily_limit_usd.toFixed(2)
                  }}
                </span>
              </div>
              <div class="relative h-2 overflow-hidden rounded-full bg-gray-200 dark:bg-dark-600">
                <div
                  class="absolute inset-y-0 left-0 rounded-full transition-all duration-300"
                  :class="
                    getProgressBarClass(
                      subscription.daily_usage_usd,
                      subscription.group.daily_limit_usd
                    )
                  "
                  :style="{
                    width: getProgressWidth(
                      subscription.daily_usage_usd,
                      subscription.group.daily_limit_usd
                    )
                  }"
                ></div>
              </div>
              <p
                v-if="subscription.daily_window_start"
                class="text-xs text-gray-500 dark:text-dark-400"
              >
                {{ formatDailyUsageWindow(subscription) }}
              </p>
            </div>

            <!-- Weekly Usage -->
            <div v-if="subscription.group?.weekly_limit_usd" class="space-y-2">
              <div class="flex items-center justify-between">
                <span class="text-sm font-medium text-gray-700 dark:text-gray-300">
                  {{ t('userSubscriptions.weekly') }}
                </span>
                <span class="text-sm text-gray-500 dark:text-dark-400">
                  ${{ (subscription.weekly_usage_usd || 0).toFixed(2) }} / ${{
                    subscription.group.weekly_limit_usd.toFixed(2)
                  }}
                </span>
              </div>
              <div class="relative h-2 overflow-hidden rounded-full bg-gray-200 dark:bg-dark-600">
                <div
                  class="absolute inset-y-0 left-0 rounded-full transition-all duration-300"
                  :class="
                    getProgressBarClass(
                      subscription.weekly_usage_usd,
                      subscription.group.weekly_limit_usd
                    )
                  "
                  :style="{
                    width: getProgressWidth(
                      subscription.weekly_usage_usd,
                      subscription.group.weekly_limit_usd
                    )
                  }"
                ></div>
              </div>
              <p
                v-if="subscription.weekly_window_start"
                class="text-xs text-gray-500 dark:text-dark-400"
              >
                {{
                  t('userSubscriptions.resetIn', {
                    time: formatResetTime(subscription.weekly_window_start, 168)
                  })
                }}
              </p>
            </div>

            <!-- Monthly Usage -->
            <div v-if="subscription.group?.monthly_limit_usd" class="space-y-2">
              <div class="flex items-center justify-between">
                <span class="text-sm font-medium text-gray-700 dark:text-gray-300">
                  {{ t('userSubscriptions.monthly') }}
                </span>
                <span class="text-sm text-gray-500 dark:text-dark-400">
                  ${{ (subscription.monthly_usage_usd || 0).toFixed(2) }} / ${{
                    subscription.group.monthly_limit_usd.toFixed(2)
                  }}
                </span>
              </div>
              <div class="relative h-2 overflow-hidden rounded-full bg-gray-200 dark:bg-dark-600">
                <div
                  class="absolute inset-y-0 left-0 rounded-full transition-all duration-300"
                  :class="
                    getProgressBarClass(
                      subscription.monthly_usage_usd,
                      subscription.group.monthly_limit_usd
                    )
                  "
                  :style="{
                    width: getProgressWidth(
                      subscription.monthly_usage_usd,
                      subscription.group.monthly_limit_usd
                    )
                  }"
                ></div>
              </div>
              <p
                v-if="subscription.monthly_window_start"
                class="text-xs text-gray-500 dark:text-dark-400"
              >
                {{
                  t('userSubscriptions.resetIn', {
                    time: formatResetTime(subscription.monthly_window_start, 720)
                  })
                }}
              </p>
            </div>

            <!-- No limits configured - Unlimited badge -->
            <div
              v-if="
                !subscription.group?.daily_limit_usd &&
                !subscription.group?.weekly_limit_usd &&
                !subscription.group?.monthly_limit_usd
              "
              class="flex items-center justify-center rounded-xl bg-gradient-to-r from-emerald-50 to-teal-50 py-6 dark:from-emerald-900/20 dark:to-teal-900/20"
            >
              <div class="flex items-center gap-3">
                <span class="text-4xl text-emerald-600 dark:text-emerald-400">∞</span>
                <div>
                  <p class="text-sm font-medium text-emerald-700 dark:text-emerald-300">
                    {{ t('userSubscriptions.unlimited') }}
                  </p>
                  <p class="text-xs text-emerald-600/70 dark:text-emerald-400/70">
                    {{ t('userSubscriptions.unlimitedDesc') }}
                  </p>
                </div>
              </div>
            </div>
          </div>
          <button v-if="themed" class="plan-more" type="button" @click="selectedPlan = subscription">
            {{ t('userSubscriptions.details') }} <Icon name="chevronRight" size="sm" />
          </button>
        </div>
      </div>
    </div>

    <BaseDialog
      v-if="themed" :show="!!selectedPlan" :title="t('userSubscriptions.details')"
      :close-label="t('common.close')" trap-focus close-on-click-outside @close="selectedPlan = null"
    >
      <div v-if="selectedPlan" class="plan-details">
        <h4>
          <img v-if="skin === 'drift'" :src="art.subs" class="pixel-icon" alt="" />
          {{ selectedPlan.group?.name || `Group #${selectedPlan.group_id}` }}
          <span>#{{ selectedPlan.id }}</span>
        </h4>
        <p v-if="selectedPlan.group?.description">{{ selectedPlan.group.description }}</p>
        <dl>
          <div><dt>{{ t('common.status') }}</dt><dd>{{ t(`userSubscriptions.status.${selectedPlan.status}`) }}</dd></div>
          <div v-if="selectedPlan.group?.platform"><dt>{{ t('userSubscriptions.platform') }}</dt><dd>{{ platformLabel(selectedPlan.group.platform) }}</dd></div>
          <div><dt>{{ t('userSubscriptions.starts') }}</dt><dd>{{ formatDateTimeToMinute(selectedPlan.starts_at) }}</dd></div>
          <div><dt>{{ t('userSubscriptions.expires') }}</dt><dd>{{ selectedPlan.expires_at ? formatDateTimeToMinute(selectedPlan.expires_at) : t('userSubscriptions.noExpiration') }}</dd></div>
          <div v-if="selectedPlan.revoked_at"><dt>{{ t('userSubscriptions.revokedAt') }}</dt><dd>{{ formatDateTimeToMinute(selectedPlan.revoked_at) }}</dd></div>
          <div><dt>{{ t('payment.planCard.rate') }}</dt><dd>×{{ selectedPlan.group?.rate_multiplier ?? 1 }}</dd></div>
          <div v-if="subscriptionHasPeakRate(selectedPlan)"><dt>{{ t('payment.planCard.peakRate') }}</dt><dd>{{ subscriptionPeakRateLabel(selectedPlan) }}</dd></div>
          <div v-for="{ period, used, limit } in quotaDetails" :key="period">
            <dt>{{ t(`userSubscriptions.${period}`) }}</dt>
            <dd>${{ used.toFixed(2) }} / {{ limit ? `$${limit.toFixed(2)}` : t('userSubscriptions.unlimited') }}</dd>
          </div>
        </dl>
      </div>
    </BaseDialog>
  </AppLayout>
</template>

<script setup lang="ts">
import { computed, ref, onMounted, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { useRouter } from 'vue-router'
import { useAppStore } from '@/stores/app'
import subscriptionsAPI from '@/api/subscriptions'
import type { UserSubscription } from '@/types'
import { skin } from '@/composables/appearance'
import PixelHero from '@/components/user/drift/PixelHero.vue'
import { art } from '@/components/user/drift/pixelArt'
import AppLayout from '@/components/layout/AppLayout.vue'
import BaseDialog from '@/components/common/BaseDialog.vue'
import Icon from '@/components/icons/Icon.vue'
import { formatDateTimeToMinute } from '@/utils/format'
import { hasPeakRate, formatPeakRateWindow, serverTimezoneLabel } from '@/utils/peak-rate'
import { platformBorderClass, platformBadgeClass, platformButtonClass, platformLabel } from '@/utils/platformColors'
import {
  getExpirationDateRelation,
  getRemainingDurationParts,
  isOneTimeDailyQuota,
  type RemainingDurationParts
} from '@/utils/subscriptionQuota'

function platformAccentDotClass(p: string): string {
  switch (p) {
    case 'anthropic': return 'bg-orange-500'
    case 'openai': return 'bg-emerald-500'
    case 'antigravity': return 'bg-purple-500'
    case 'gemini': return 'bg-blue-500'
    default: return 'bg-gray-400'
  }
}

const { t } = useI18n()
const router = useRouter()
const appStore = useAppStore()

const subscriptions = ref<UserSubscription[]>([])
const loading = ref(true)
const themed = computed(() => skin.value !== 'classic')
const selectedPlan = ref<UserSubscription | null>(null)
const selectedStatus = ref<UserSubscription['status']>('active')
const quotaPeriods = ['daily', 'weekly', 'monthly'] as const
const quotaDetails = computed(() => quotaPeriods.map(period => ({
  period,
  used: selectedPlan.value?.[`${period}_usage_usd`] ?? 0,
  limit: selectedPlan.value?.group?.[`${period}_limit_usd`],
})))
const tabs = computed(() => {
  const counts = new Map<UserSubscription['status'], number>([['active', 0], ['expired', 0]])
  for (const { status } of subscriptions.value) counts.set(status, (counts.get(status) ?? 0) + 1)
  return Array.from(counts, ([status, count]) => ({ status, count }))
})
const currentStatus = computed(() => tabs.value.find(tab => tab.status === selectedStatus.value && tab.count)?.status
  ?? tabs.value.find(tab => tab.count)?.status)
const visibleSubscriptions = computed(() => themed.value
  ? subscriptions.value.filter(item => item.status === currentStatus.value)
  : subscriptions.value)
watch(themed, () => { selectedPlan.value = null })

function subscriptionHasPeakRate(subscription: UserSubscription): boolean {
  return hasPeakRate(subscription.group)
}

function subscriptionPeakRateLabel(subscription: UserSubscription): string {
  return formatPeakRateWindow(subscription.group, serverTimezoneLabel(appStore.cachedPublicSettings?.server_utc_offset))
}

async function loadSubscriptions() {
  try {
    loading.value = true
    subscriptions.value = await subscriptionsAPI.getMySubscriptions()
  } catch (error) {
    console.error('Failed to load subscriptions:', error)
    appStore.showError(t('userSubscriptions.failedToLoad'))
  } finally {
    loading.value = false
  }
}

function getProgressWidth(used: number | undefined, limit: number | null | undefined): string {
  if (!limit || limit === 0) return '0%'
  const percentage = Math.min(((used || 0) / limit) * 100, 100)
  return `${percentage}%`
}

function getProgressBarClass(used: number | undefined, limit: number | null | undefined): string {
  if (!limit || limit === 0) return 'bg-gray-400'
  const percentage = ((used || 0) / limit) * 100
  if (percentage >= 90) return 'bg-red-500'
  if (percentage >= 70) return 'bg-orange-500'
  return 'bg-green-500'
}

function formatExpirationDate(expiresAt: string): string {
  const now = new Date()
  const expires = new Date(expiresAt)
  const diff = expires.getTime() - now.getTime()
  const days = Math.ceil(diff / (1000 * 60 * 60 * 24))
  const relation = getExpirationDateRelation(expires, now)

  if (relation === null) return ''

  if (relation === 'expired') {
    return t('userSubscriptions.status.expired')
  }

  const dateStr = formatDateTimeToMinute(expires)

  if (relation === 'today') {
    return `${dateStr} (${t('common.today')})`
  }
  if (relation === 'tomorrow') {
    return `${dateStr} (${t('common.tomorrow')})`
  }

  return t('userSubscriptions.daysRemaining', { days }) + ` (${dateStr})`
}

function getExpirationClass(expiresAt: string): string {
  const now = new Date()
  const expires = new Date(expiresAt)
  const diff = expires.getTime() - now.getTime()
  const days = Math.ceil(diff / (1000 * 60 * 60 * 24))

  if (diff <= 0) return 'text-red-600 dark:text-red-400 font-medium'
  if (days <= 3) return 'text-red-600 dark:text-red-400'
  if (days <= 7) return 'text-orange-600 dark:text-orange-400'
  return 'text-gray-700 dark:text-gray-300'
}

function formatDurationParts(parts: RemainingDurationParts): string {
  if (parts.days > 0) {
    return `${parts.days}d ${parts.hours}h`
  }

  if (parts.hours > 0) {
    return `${parts.hours}h ${parts.minutes}m`
  }

  return `${parts.minutes}m`
}

function formatDailyUsageWindow(subscription: UserSubscription): string {
  if (isOneTimeDailyQuota(subscription) && subscription.expires_at) {
    const parts = getRemainingDurationParts(subscription.expires_at)
    if (!parts) return t('userSubscriptions.windowNotActive')
    return t('userSubscriptions.quotaEndsIn', { time: formatDurationParts(parts) })
  }

  return t('userSubscriptions.resetIn', {
    time: formatResetTime(subscription.daily_window_start, 24)
  })
}

function formatResetTime(windowStart: string | null, windowHours: number): string {
  if (!windowStart) return t('userSubscriptions.windowNotActive')

  const start = new Date(windowStart)
  const end = new Date(start.getTime() + windowHours * 60 * 60 * 1000)
  const parts = getRemainingDurationParts(end)

  return parts ? formatDurationParts(parts) : t('userSubscriptions.windowNotActive')
}

onMounted(() => {
  loadSubscriptions()
})
</script>

<style scoped>
.plan-library { --plan-gap: var(--px-gap, 20px); }
.plan-filters {
  display: flex; flex-wrap: wrap; gap: 4px; padding: 4px; width: fit-content; max-width: 100%;
  background: var(--v-panel); border: var(--v-edge) solid var(--v-line); border-radius: 11px; box-shadow: var(--v-shadow);
}
.plan-filters button {
  display: flex; gap: 8px; align-items: center; justify-content: center; flex: auto;
  padding: 7px 14px; border-radius: 7px; font-weight: 650; font-size: 13px;
}
.plan-filters button:disabled { opacity: .55; }
.plan-filters button:hover:not(:disabled) { background: var(--v-soft); }
.plan-filters button[aria-pressed=true]:not(:disabled) { background: var(--v-brand); color: var(--v-label); }
.pixel-subscriptions .plan-filters button[aria-pressed=true]:not(:disabled) { color: white; background: linear-gradient(#8768ed, #6a48d6); }
.plan-filters b { padding: 0 6px; border-radius: 5px; background: color-mix(in srgb, currentColor 14%, transparent); }
.plan-library .grid { gap: var(--plan-gap); margin-top: var(--plan-gap); }
.plan-library .plan-card {
  min-width: 0; display: flex; flex-direction: column; font-variant-numeric: tabular-nums;
  background: var(--v-panel); border: var(--v-edge) solid var(--v-line); border-radius: var(--v-radius); box-shadow: var(--v-shadow);
}
.plan-library .plan-head {
  flex-wrap: wrap; gap: 12px; padding: 18px 20px; border-color: var(--px-rule, var(--v-line));
  background: linear-gradient(115deg, var(--v-soft), var(--v-panel));
}
.plan-library .plan-head > div:first-child { min-width: 0; overflow-wrap: anywhere; flex: 1 1 210px; }
.plan-library .plan-head > div:first-child > div:last-child { min-width: 0; }
.plan-library .plan-head > div:first-child > div:last-child > div { flex-wrap: wrap; }
.plan-library .plan-head h3 { color: var(--v-ink); font-size: 17px; font-weight: 750; }
.plan-library .plan-head p, .plan-library .plan-head .text-gray-400 { color: var(--px-muted, var(--v-ink)); font-size: 12px; }
.plan-library .plan-head button { padding: 7px 13px; background: var(--v-brand); color: var(--v-label); }
.pixel-subscriptions .plan-head button { color: white; box-shadow: 0 2px #493095; }
.plan-library .plan-head button:hover { filter: brightness(1.14); }
.pixel-subscriptions .plan-head {
  --landscape: var(--px-scene);
  background: linear-gradient(90deg, var(--v-panel) 15%, color-mix(in srgb, var(--v-panel) 84%, transparent) 43%, transparent),
    var(--landscape) right 58% / cover;
}
.pixel-subscriptions .plan-card:nth-child(even) .plan-head { --landscape: var(--px-bay); }
.plan-library .plan-quota { flex: 1; padding: 18px 20px; }
.plan-library .plan-quota .justify-between { gap: 6px 14px; flex-wrap: wrap; }
.pixel-subscriptions .plan-quota .h-2 { border-radius: 3px; background: var(--px-rule); }
.pixel-subscriptions .plan-quota .h-2 > div { border-radius: 3px; box-shadow: inset 0 -2px #24214e24; }
.pixel-subscriptions .plan-quota .bg-green-500 { background: linear-gradient(90deg, var(--v-pop), var(--v-brand)); }
.plan-more {
  display: flex; align-items: center; justify-content: space-between; margin: 0 20px;
  padding-block: 14px; border-top: 1px solid var(--px-rule, var(--v-line)); font-weight: 650; color: var(--v-focus); font-size: 14px;
}
.plan-more:hover { text-decoration: underline; text-underline-offset: 4px; }
.plan-details { font-size: 14px; color: var(--v-ink); overflow-wrap: anywhere; }
.plan-details h4 { display: flex; align-items: center; gap: 10px; font-size: 18px; font-weight: 750; }
.plan-details h4 span { margin-left: auto; color: var(--v-focus); font: 14px monospace; }
.plan-details p { margin-top: 6px; color: var(--px-muted, var(--v-ink)); }
.plan-details dl { margin-top: 16px; }
.plan-details dl div { display: flex; justify-content: space-between; gap: 12px; border-top: 1px solid var(--px-rule, var(--v-line)); padding-block: 9px; }
.plan-details dt { flex: none; color: var(--px-muted, var(--v-ink)); }
.plan-details dd { text-align: right; font-weight: 600; }
@media (max-width: 600px) {
  .plan-filters:has(button:nth-child(3)) { width: 100%; display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); }
  .plan-filters button:last-child:nth-child(3) { grid-column: 1 / -1; }
  .plan-library .plan-head, .plan-library .plan-quota { padding: 15px; }
  .plan-library .plan-head > div:last-child { width: 100%; justify-content: space-between; }
  .plan-filters button { padding-inline: 10px; }
}
</style>
