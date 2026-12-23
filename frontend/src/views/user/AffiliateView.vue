<template>
  <AppLayout>
    <template v-if="skin === 'drift'" #heading>
      <PixelHero kind="affiliate">
        <div class="pixel-row"><img class="pixel-icon" :src="art.invite" alt="" />{{ t('nav.affiliate') }}</div>
        <h2>{{ t('affiliate.share') }}</h2>
      </PixelHero>
    </template>
    <div :class="themed ? ['invite-board', `invite-${skin}`] : 'space-y-6'">
      <div v-if="loading" class="flex justify-center py-12">
        <div
          class="h-8 w-8 animate-spin rounded-full border-2 border-primary-500 border-t-transparent"
        ></div>
      </div>

      <template v-else-if="detail">
        <div class="invite-stats grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
          <div class="card p-5">
            <p class="flex items-center gap-1.5 text-sm text-gray-500 dark:text-dark-400">
              <img v-if="skin === 'drift'" :src="art.gem" class="pixel-icon" alt="" />
              <Icon v-else name="dollar" size="sm" class="text-primary-500" />
              {{ t('affiliate.stats.rebateRate') }}
            </p>
            <p class="mt-2 text-2xl font-semibold text-primary-600 dark:text-primary-400">
              {{ formattedRebateRate }}<span class="ml-0.5 text-base font-medium">%</span>
            </p>
            <p class="mt-1 text-xs text-gray-400 dark:text-dark-500">
              {{ t('affiliate.stats.rebateRateHint') }}
            </p>
          </div>
          <div class="card p-5">
            <p class="text-sm text-gray-500 dark:text-dark-400">
              <img v-if="skin === 'drift'" :src="art.profile" class="pixel-icon" alt="" />
              <Icon v-else-if="themed" name="users" size="sm" />
              {{ t('affiliate.stats.invitedUsers') }}
            </p>
            <p class="mt-2 text-2xl font-semibold text-gray-900 dark:text-white">
              {{ formatCount(detail.aff_count) }}
            </p>
          </div>
          <div class="card p-5">
            <p class="text-sm text-gray-500 dark:text-dark-400">
              <img v-if="skin === 'drift'" :src="art.money" class="pixel-icon" alt="" />
              <Icon v-else-if="themed" name="bolt" size="sm" />
              {{ t('affiliate.stats.availableQuota') }}
            </p>
            <p class="mt-2 text-2xl font-semibold text-emerald-600 dark:text-emerald-400">
              {{ formatCurrency(detail.aff_quota) }}
            </p>
          </div>
          <div class="card p-5">
            <p class="text-sm text-gray-500 dark:text-dark-400">
              <img v-if="skin === 'drift'" :src="art.pig" class="pixel-icon" alt="" />
              <Icon v-else-if="themed" name="chartBar" size="sm" />
              {{ t('affiliate.stats.totalQuota') }}
            </p>
            <p class="mt-2 text-2xl font-semibold text-gray-900 dark:text-white">
              {{ formatCurrency(detail.aff_history_quota) }}
            </p>
            <p v-if="detail.aff_frozen_quota > 0" class="mt-1 text-xs text-amber-600 dark:text-amber-400">
              {{ t('affiliate.stats.frozenQuota') }}: {{ formatCurrency(detail.aff_frozen_quota) }}
            </p>
          </div>
        </div>

        <div class="card invite-share p-6">
          <h3 class="text-base font-semibold text-gray-900 dark:text-white">
            <img v-if="skin === 'drift'" :src="art.gift" class="pixel-icon" alt="" />
            <Icon v-else-if="themed" name="gift" />
            {{ t('affiliate.title') }}
          </h3>
          <p class="mt-1 text-sm text-gray-500 dark:text-dark-400">{{ t('affiliate.description') }}</p>

          <div class="invite-values mt-5 grid gap-4 md:grid-cols-2">
            <div class="space-y-2">
              <p class="text-sm font-medium text-gray-700 dark:text-gray-300">{{ t('affiliate.yourCode') }}</p>
              <div class="flex flex-col items-stretch gap-2 rounded-xl border border-gray-200 bg-gray-50 px-3 py-2 dark:border-dark-700 dark:bg-dark-900 sm:flex-row sm:items-center">
                <code :title="detail.aff_code" class="min-w-0 break-all text-sm font-semibold text-gray-900 dark:text-white sm:flex-1 sm:truncate">{{ detail.aff_code }}</code>
                <button class="btn btn-secondary btn-sm w-full sm:w-auto sm:shrink-0" @click="copyCode">
                  <Icon name="copy" size="sm" />
                  <span>{{ t('affiliate.copyCode') }}</span>
                </button>
              </div>
            </div>

            <div class="space-y-2">
              <p class="text-sm font-medium text-gray-700 dark:text-gray-300">{{ t('affiliate.inviteLink') }}</p>
              <div class="flex flex-col items-stretch gap-2 rounded-xl border border-gray-200 bg-gray-50 px-3 py-2 dark:border-dark-700 dark:bg-dark-900 sm:flex-row sm:items-center">
                <code :title="inviteLink" class="min-w-0 break-all text-sm text-gray-700 dark:text-gray-300 sm:flex-1 sm:truncate">{{ inviteLink }}</code>
                <button class="btn btn-secondary btn-sm w-full sm:w-auto sm:shrink-0" @click="copyInviteLink">
                  <Icon name="copy" size="sm" />
                  <span>{{ t('affiliate.copyLink') }}</span>
                </button>
              </div>
            </div>
          </div>

          <div class="invite-tips mt-5 rounded-xl border border-primary-200 bg-primary-50 p-4 dark:border-primary-900/40 dark:bg-primary-900/20">
            <p class="text-sm font-medium text-primary-800 dark:text-primary-200">{{ t('affiliate.tips.title') }}</p>
            <ul class="mt-2 space-y-1 text-sm text-primary-700 dark:text-primary-300">
              <li>1. {{ t('affiliate.tips.line1') }}</li>
              <li>2. {{ t('affiliate.tips.line2', { rate: `${formattedRebateRate}%` }) }}</li>
              <li>3. {{ t('affiliate.tips.line3') }}</li>
              <li v-if="detail.aff_frozen_quota > 0">4. {{ t('affiliate.tips.line4') }}</li>
            </ul>
          </div>
        </div>

        <div class="card invite-transfer p-6">
          <div class="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
            <div>
              <h3 class="text-base font-semibold text-gray-900 dark:text-white">{{ t('affiliate.transfer.title') }}</h3>
              <strong v-if="themed">{{ formatCurrency(detail.aff_quota) }}</strong>
              <p class="mt-1 text-sm text-gray-500 dark:text-dark-400">{{ t('affiliate.transfer.description') }}</p>
            </div>
            <button
              class="btn btn-primary"
              :disabled="transferring || detail.aff_quota <= 0"
              @click="transferQuota"
            >
              <Icon v-if="transferring" name="refresh" size="sm" class="animate-spin" />
              <Icon v-else name="dollar" size="sm" />
              <span>{{ transferring ? t('affiliate.transfer.transferring') : t('affiliate.transfer.button') }}</span>
            </button>
          </div>
          <p v-if="detail.aff_quota <= 0" class="mt-3 text-sm text-amber-600 dark:text-amber-400">
            {{ t('affiliate.transfer.empty') }}
          </p>
        </div>

        <div class="card invite-history p-6">
          <h3 class="text-base font-semibold text-gray-900 dark:text-white">
            <img v-if="skin === 'drift'" :src="art.orders" class="pixel-icon" alt="" />
            <Icon v-else-if="themed" name="users" />
            {{ t('affiliate.invitees.title') }}
            <span v-if="themed">{{ formatCount(detail.aff_count) }}</span>
          </h3>
          <div v-if="detail.invitees.length === 0" class="invite-empty mt-4 rounded-xl border border-dashed border-gray-300 p-6 text-center text-sm text-gray-500 dark:border-dark-700 dark:text-dark-400">
            <img v-if="skin === 'drift'" :src="art.invite" class="pixel-icon" alt="" />
            <img v-else-if="themed" src="@/assets/velora/bolt-empty-tickets.svg" alt="" />
            {{ t('affiliate.invitees.empty') }}
          </div>
          <div v-else class="mt-4 overflow-x-auto">
            <table class="w-full min-w-[560px] text-left text-sm">
              <thead>
                <tr class="border-b border-gray-200 text-gray-500 dark:border-dark-700 dark:text-dark-400">
                  <th class="px-3 py-2 font-medium">{{ t('affiliate.invitees.columns.email') }}</th>
                  <th class="px-3 py-2 font-medium">{{ t('affiliate.invitees.columns.username') }}</th>
                  <th class="px-3 py-2 font-medium text-right">{{ t('affiliate.invitees.columns.rebate') }}</th>
                  <th class="px-3 py-2 font-medium">{{ t('affiliate.invitees.columns.joinedAt') }}</th>
                </tr>
              </thead>
              <tbody>
                <tr
                  v-for="item in detail.invitees"
                  :key="item.user_id"
                  class="border-b border-gray-100 last:border-b-0 dark:border-dark-800"
                >
                  <td :data-label="t('affiliate.invitees.columns.email')" class="px-3 py-3 text-gray-900 dark:text-white">{{ item.email || '-' }}</td>
                  <td :data-label="t('affiliate.invitees.columns.username')" class="px-3 py-3 text-gray-700 dark:text-gray-300">{{ item.username || '-' }}</td>
                  <td :data-label="t('affiliate.invitees.columns.rebate')" class="px-3 py-3 text-right font-medium text-emerald-600 dark:text-emerald-400">{{ formatCurrency(item.total_rebate) }}</td>
                  <td :data-label="t('affiliate.invitees.columns.joinedAt')" class="px-3 py-3 text-gray-700 dark:text-gray-300">{{ formatDateTime(item.created_at) || '-' }}</td>
                </tr>
              </tbody>
            </table>
          </div>
        </div>
      </template>
    </div>
  </AppLayout>
</template>

<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import { skin } from '@/composables/appearance'
import PixelHero from '@/components/user/drift/PixelHero.vue'
import { art } from '@/components/user/drift/pixelArt'
import AppLayout from '@/components/layout/AppLayout.vue'
import Icon from '@/components/icons/Icon.vue'
import userAPI from '@/api/user'
import type { UserAffiliateDetail } from '@/types'
import { useAppStore } from '@/stores/app'
import { useAuthStore } from '@/stores/auth'
import { useClipboard } from '@/composables/useClipboard'
import { formatCurrency, formatDateTime } from '@/utils/format'
import { extractApiErrorMessage } from '@/utils/apiError'

const { t } = useI18n()
const themed = computed(() => skin.value !== 'classic')
const appStore = useAppStore()
const authStore = useAuthStore()
const { copyToClipboard } = useClipboard()

const loading = ref(true)
const transferring = ref(false)
const detail = ref<UserAffiliateDetail | null>(null)

const inviteLink = computed(() => {
  if (!detail.value) return ''
  if (typeof window === 'undefined') return `/register?aff=${encodeURIComponent(detail.value.aff_code)}`
  return `${window.location.origin}/register?aff=${encodeURIComponent(detail.value.aff_code)}`
})

// Rebate rate is a percentage in the range [0, 100]; backend already clamps it.
// We trim trailing zeros (e.g. 20.00 → "20", 12.50 → "12.5") for a cleaner UI.
const formattedRebateRate = computed(() => {
  const v = detail.value?.effective_rebate_rate_percent ?? 0
  const rounded = Math.round(v * 100) / 100
  return Number.isInteger(rounded) ? String(rounded) : rounded.toString()
})

function formatCount(value: number): string {
  return value.toLocaleString()
}

async function loadAffiliateDetail(silent = false): Promise<void> {
  if (!silent) {
    loading.value = true
  }
  try {
    detail.value = await userAPI.getAffiliateDetail()
  } catch (error) {
    appStore.showError(extractApiErrorMessage(error, t('affiliate.loadFailed')))
  } finally {
    if (!silent) {
      loading.value = false
    }
  }
}

async function copyCode(): Promise<void> {
  if (!detail.value?.aff_code) return
  await copyToClipboard(detail.value.aff_code, t('affiliate.codeCopied'))
}

async function copyInviteLink(): Promise<void> {
  if (!inviteLink.value) return
  await copyToClipboard(inviteLink.value, t('affiliate.linkCopied'))
}

async function transferQuota(): Promise<void> {
  if (!detail.value || detail.value.aff_quota <= 0 || transferring.value) return
  transferring.value = true
  try {
    const resp = await userAPI.transferAffiliateQuota()
    appStore.showSuccess(t('affiliate.transfer.success', { amount: formatCurrency(resp.transferred_quota) }))
    await Promise.all([
      loadAffiliateDetail(true),
      authStore.refreshUser().catch(() => undefined),
    ])
  } catch (error) {
    appStore.showError(extractApiErrorMessage(error, t('affiliate.transferFailed')))
  } finally {
    transferring.value = false
  }
}

onMounted(() => {
  void loadAffiliateDetail()
})
</script>

<style scoped>
.invite-board {
  --gap: var(--px-gap, 20px);
  --quiet: var(--px-muted, color-mix(in srgb, var(--v-ink) 72%, var(--v-panel)));
  --rule: var(--px-rule, color-mix(in srgb, var(--v-line) 18%, var(--v-panel)));
  display: grid;
  grid-template-columns: minmax(0, 2fr) minmax(300px, 1fr);
  gap: var(--gap);
  font-variant-numeric: tabular-nums;
}
.invite-board > :not(.invite-share, .invite-transfer) { grid-column: 1 / -1; }
.invite-board .card { padding: clamp(16px, 1.6vw, 25px); min-width: 0; }
.invite-board h3 { display: flex; align-items: center; gap: 9px; color: var(--v-ink); font-size: 17px; font-weight: 750; }
.invite-board :is(h3 + p, .text-gray-500, .text-gray-400) { color: var(--quiet); }
.invite-board .invite-stats { gap: var(--gap); grid-template-columns: repeat(4, minmax(0, 1fr)); }
.invite-board .invite-stats > div { position: relative; overflow: hidden; isolation: isolate; }
.invite-board .invite-stats p:first-child { display: flex; gap: 8px; align-items: center; font-weight: 600; }
.invite-board .invite-stats p:nth-child(2) { font-size: clamp(23px, 2.1vw, 34px); font-weight: 750; letter-spacing: -.03em; line-height: 1.25; overflow-wrap: anywhere; }
.invite-board .invite-stats .text-gray-900, .invite-board code { color: var(--v-ink); }
.invite-drift .invite-stats > div::after {
  content: ''; position: absolute; z-index: -1; inset: 0; pointer-events: none;
  background: radial-gradient(circle at top right, var(--v-soft), transparent 50%),
    radial-gradient(var(--px-dot) 1px, transparent 1px) right top / 9px 9px;
  mask-image: linear-gradient(100deg, transparent 45%, black);
}
.invite-bolt .invite-stats > div { --tile: #c2a2ff; }
.invite-bolt .invite-stats > div:nth-child(2) { --tile: #ffca71; }
.invite-bolt .invite-stats > div:nth-child(3) { --tile: #a8edcc; }
.invite-bolt .invite-stats > div:nth-child(4) { --tile: #ffabcd; }
.invite-bolt .invite-stats svg {
  color: #201e28; background: var(--tile); width: 27px; height: 27px; flex: none;
  padding: 4px; border: 1.5px solid #201e28; border-radius: 8px; transform: rotate(-6deg);
}
.invite-board .invite-values { grid-template-columns: minmax(0, .85fr) minmax(0, 1.15fr); }
.invite-board .invite-values > div > div { border-color: var(--v-line); background: var(--px-wash, var(--v-paper)); border-radius: 10px; }
.invite-board .invite-values button { font-size: 13px; padding: 7px 10px; }
.invite-board .invite-values > div:first-child code { color: var(--v-focus); letter-spacing: .05em; font-size: 16px; }
.invite-board .invite-tips { background: var(--px-wash, var(--v-paper)); border-color: var(--rule); }
.invite-board .invite-tips ul { color: var(--quiet); font-size: 13px; }
.invite-board .invite-transfer {
  display: flex; flex-direction: column; text-align: center;
  background: radial-gradient(ellipse at 50% 0, var(--v-soft), transparent 72%), var(--v-panel);
}
.invite-board .invite-transfer > div { flex-direction: column; flex: 1; align-items: stretch; justify-content: center; gap: 20px; }
.invite-board .invite-transfer > div::before {
  content: ''; height: 74px; background: url('@/assets/velora/pixel/pig.png') center / contain no-repeat;
  image-rendering: pixelated; filter: drop-shadow(0 4px var(--px-rim, #25232822));
}
.invite-bolt .invite-transfer > div::before { background-image: url('@/assets/velora/bolt-redeem-coin.svg'); image-rendering: auto; }
.invite-board .invite-transfer h3 { justify-content: center; }
.invite-board .invite-transfer strong { display: block; font-size: clamp(25px, 2.4vw, 38px); font-weight: 800; margin-block: 8px; overflow-wrap: anywhere; }
.invite-board .invite-transfer button { min-height: 42px; }
.invite-bolt .invite-transfer button { background: #d6ff36; color: #19191d; border-color: #19191d; }
.invite-board .invite-history h3 span { font-size: 13px; color: var(--v-focus); background: var(--v-soft); padding: 2px 9px; border-radius: 6px; }
.invite-board .invite-history thead { background: var(--px-wash, var(--v-paper)); }
.invite-board .invite-history tr { border-color: var(--rule); }
.invite-board .invite-history tbody tr:hover { background: var(--px-wash, var(--v-paper)); }
.invite-board .invite-history td { overflow-wrap: anywhere; }
.invite-board .invite-history td:nth-child(n+3) { white-space: nowrap; }
.invite-board .invite-empty { border-color: var(--v-line); background: var(--px-wash, var(--v-paper)); }
.invite-board .invite-empty img { width: auto; height: 46px; margin: 0 auto 12px; }
@media (max-width: 1250px) {
  .invite-board .invite-values { grid-template-columns: minmax(0, 1fr); }
}
@media (max-width: 960px) {
  .invite-board { grid-template-columns: minmax(0, 1fr); }
  .invite-board .invite-stats { grid-template-columns: repeat(2, minmax(0, 1fr)); }
  .invite-board .invite-transfer > div::before { height: 55px; }
}
@media (max-width: 600px) {
  .invite-board .invite-history table { display: block; min-width: 0; font-size: 13px; }
  .invite-board .invite-history thead { position: absolute; width: 1px; height: 1px; overflow: hidden; clip-path: inset(50%); }
  .invite-board .invite-history tbody { display: grid; gap: 10px; grid-template-columns: minmax(0, 1fr); }
  .invite-board .invite-history tr { display: block; padding: 10px; border: 1px solid var(--rule); border-radius: 9px; background: var(--px-wash, var(--v-paper)); }
  .invite-board .invite-history tbody td { display: flex; justify-content: space-between; gap: 8px; padding: 4px 0; text-align: right; white-space: normal; }
  .invite-board .invite-history td::before { content: attr(data-label); flex: none; color: var(--quiet); }
  .invite-board .invite-stats .card { padding: 13px; }
  .invite-board .invite-stats p:first-child { font-size: 12px; gap: 6px; }
  .invite-board .invite-stats p:nth-child(2) { font-size: 21px; }
  .invite-board .invite-stats p:last-child.text-xs { font-size: 11px; }
}
</style>
