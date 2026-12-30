<template>
  <AppLayout>
    <template v-if="bolt" #heading>
      <div class="redeem-heading">
        <h2>
          <span class="stamp" aria-hidden="true">
            <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-linejoin="round" stroke-width="2">
              <path d="M3 5h18v4c-4 0-4 6 0 6v4H3v-4c4 0 4-6 0-6z" />
              <path d="M14.2 7.8 9 13h3l-1 3.4 4.4-5h-2.7z" fill="currentColor" stroke-width="1" />
            </svg>
          </span>
          {{ t('redeem.center') }}
          <svg class="strokes" viewBox="0 0 24 24" aria-hidden="true">
            <path d="m3 12 5-10m1 13L19 6m-6 14 9-2" fill="none" stroke="currentColor" stroke-width="2.8" stroke-linecap="round" />
          </svg>
        </h2>
        <RedeemRules popover :contact-info="contactInfo" />
      </div>
    </template>
    <div :class="bolt ? 'bolt-redeem' : pixel ? 'pixel-redeem' : 'mx-auto max-w-2xl space-y-6'">
      <div :class="bolt ? 'card redeem-ticket' : pixel ? 'pixel-redeem-row' : 'space-y-6'">
        <BoltRedeemBalance v-if="bolt" :balance="user?.balance ?? 0" :concurrency="user?.concurrency ?? 0" />
        <PixelHero v-else-if="pixel" kind="gift">
          <button class="pixel-row" :aria-label="t(balanceMasked ? 'velora.reveal' : 'velora.hide')" @click="balanceMasked = !balanceMasked"><img class="pixel-icon" :src="art.money" alt="" />{{ t('dashboard.availableBalance') }}<Icon :name="balanceMasked ? 'eyeOff' : 'eye'" size="xs" /></button>
          <h2>{{ balanceMasked ? '••••••' : '$' + (user?.balance ?? 0).toFixed(2) }}</h2>
          <span class="text-sm">{{ t('redeem.concurrency') }} · {{ user?.concurrency ?? 0 }}</span>
        </PixelHero>
        <div v-else class="card overflow-hidden">
          <div class="bg-gradient-to-br from-primary-500 to-primary-600 px-6 py-8 text-center">
            <div
              class="mb-4 inline-flex h-16 w-16 items-center justify-center rounded-2xl bg-white/20 backdrop-blur-sm"
            >
              <Icon name="creditCard" size="xl" class="text-white" />
            </div>
            <p class="text-sm font-medium text-primary-100">{{ t('redeem.currentBalance') }}</p>
            <p class="mt-2 text-4xl font-bold text-white">
              ${{ user?.balance?.toFixed(2) || '0.00' }}
            </p>
            <p class="mt-2 text-sm text-primary-100">
              {{ t('redeem.concurrency') }}: {{ user?.concurrency || 0 }} {{ t('redeem.requests') }}
            </p>
          </div>
        </div>
        <div v-if="bolt" class="perforation" aria-hidden="true"><i /><i /></div>

        <div :class="bolt ? 'ticket-form' : pixel ? 'pixel-redeem-form' : 'space-y-6'">
          <form :class="{ 'card space-y-5 p-6': !bolt }" @submit.prevent="handleRedeem">
            <div>
              <div :class="{ 'ticket-label': bolt, 'pixel-row justify-between': pixel }">
                <a v-if="pixel" class="pixel-link order-last" href="#redeem-rules">{{ t('redeem.instructions') }} ⓘ</a>
                <label for="code" :class="{ 'input-label': !bolt }">{{ t('redeem.redeemCodeLabel') }}</label>
                <span v-if="bolt" id="case-hint"><b aria-hidden="true">Aa</b> {{ t('redeem.caseSensitive') }}</span>
              </div>
              <div :class="bolt ? 'code-entry' : 'relative mt-1'">
                <div :class="bolt ? 'gift' : 'pointer-events-none absolute inset-y-0 left-0 flex items-center pl-4'">
                  <Icon name="gift" size="md" :class="{ 'text-gray-400 dark:text-dark-500': !bolt }" aria-hidden="true" />
                </div>
                <input
                  id="code"
                  ref="codeInput"
                  v-model="redeemCode"
                  type="text"
                  required
                  :placeholder="t('redeem.redeemCodePlaceholder')"
                  :disabled="submitting"
                  :class="{ 'input py-3 pl-12 text-lg': !bolt }"
                  :aria-describedby="bolt && !redeemResult && !errorMessage ? 'case-hint redeem-tip' : 'case-hint'"
                />
                <button
                  v-if="bolt && redeemCode"
                  type="button"
                  class="clear-code"
                  :disabled="submitting"
                  :aria-label="t('redeem.clearCode')"
                  @click="clearCode"
                >
                  <Icon name="x" size="sm" :stroke-width="2.5" aria-hidden="true" />
                </button>
              </div>
              <p v-if="!bolt" id="case-hint" class="input-hint">{{ t('redeem.redeemCodeHint') }}</p>
            </div>

            <button
              type="submit"
              :disabled="!redeemCode || submitting"
              :class="bolt ? ['redeem-now', { redeemed: showSuccessButton }] : 'btn btn-primary w-full py-3'"
            >
              <svg
                v-if="submitting"
                class="-ml-1 mr-2 h-5 w-5 animate-spin"
                fill="none"
                viewBox="0 0 24 24"
              >
                <circle
                  class="opacity-25"
                  cx="12"
                  cy="12"
                  r="10"
                  stroke="currentColor"
                  stroke-width="4"
                ></circle>
                <path
                  class="opacity-75"
                  fill="currentColor"
                  d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4zm2 5.291A7.962 7.962 0 014 12H0c0 3.042 1.135 5.824 3 7.938l3-2.647z"
                ></path>
              </svg>
              <Icon v-else-if="showSuccessButton" name="check" :stroke-width="2" aria-hidden="true" />
              <Icon v-else-if="bolt" name="bolt" class="fill-current" aria-hidden="true" />
              <Icon v-else name="checkCircle" size="md" class="mr-2" />
              <span v-if="submitting">{{ t('redeem.redeeming') }}</span>
              <span v-else-if="showSuccessButton">{{ t('redeem.redeemSuccess') }}</span>
              <span v-else>{{ t(bolt ? 'redeem.redeemNow' : 'redeem.redeemButton') }}</span>
            </button>
            <p v-if="bolt && !redeemResult && !errorMessage" id="redeem-tip" class="redeem-tip">
              <Icon name="shield" size="sm" class="shrink-0" aria-hidden="true" />
              {{ t('redeem.instantHint') }}
            </p>
          </form>
          <transition name="fade">
            <div
              v-if="redeemResult"
              role="status"
              :class="bolt
                ? 'ticket-feedback text-emerald-700 dark:text-emerald-400'
                : 'card flex items-start gap-4 border-emerald-200 bg-emerald-50 p-6 dark:border-emerald-800/50 dark:bg-emerald-900/20'"
            >
              <div v-if="!bolt" class="flex h-10 w-10 flex-shrink-0 items-center justify-center rounded-xl bg-emerald-100 dark:bg-emerald-900/30">
                <Icon name="checkCircle" size="md" class="text-emerald-600 dark:text-emerald-400" />
              </div>
              <div class="flex-1">
                <h3 :class="bolt ? 'sr-only' : 'text-sm font-semibold text-emerald-800 dark:text-emerald-300'">
                  {{ t('redeem.redeemSuccess') }}
                </h3>
                <div :class="bolt ? 'result-details' : 'mt-2 text-sm text-emerald-700 dark:text-emerald-400'">
                  <p>{{ redeemResult.message }}</p>
                  <RouterLink v-if="showBoxes" class="font-semibold underline" to="/stardrop">{{ t('stardrop.myBoxes') }} →</RouterLink>
                  <div :class="bolt ? 'contents' : 'mt-3 space-y-1'">
                    <p v-if="redeemResult.type === 'balance'" class="font-medium">
                      {{ t('redeem.added') }}: ${{ redeemResult.value.toFixed(2) }}
                    </p>
                    <p v-else-if="redeemResult.type === 'concurrency'" class="font-medium">
                      {{ t('redeem.added') }}: {{ redeemResult.value }}
                      {{ t('redeem.concurrentRequests') }}
                    </p>
                    <p v-else-if="redeemResult.type === 'subscription'" class="font-medium">
                      {{ t('redeem.subscriptionAssigned') }}
                      <span v-if="redeemResult.group_name"> - {{ redeemResult.group_name }}</span>
                      <span v-if="redeemResult.validity_days">
                        ({{
                          t('redeem.subscriptionDays', { days: redeemResult.validity_days })
                        }})</span
                      >
                    </p>
                    <p v-if="redeemResult.new_balance !== undefined">
                      {{ t('redeem.newBalance') }}:
                      <span class="font-semibold">${{ bolt && balanceMasked ? '••••••' : redeemResult.new_balance.toFixed(2) }}</span>
                    </p>
                    <p v-if="redeemResult.new_concurrency !== undefined">
                      {{ t('redeem.newConcurrency') }}:
                      <span class="font-semibold"
                        >{{ redeemResult.new_concurrency }} {{ t('redeem.requests') }}</span
                      >
                    </p>
                  </div>
                </div>
              </div>
            </div>
          </transition>
          <transition name="fade">
            <div
              v-if="errorMessage"
              role="alert"
              :class="bolt
                ? 'ticket-feedback text-red-700 dark:text-red-400'
                : 'card flex items-start gap-4 border-red-200 bg-red-50 p-6 dark:border-red-800/50 dark:bg-red-900/20'"
            >
              <div v-if="!bolt" class="flex h-10 w-10 flex-shrink-0 items-center justify-center rounded-xl bg-red-100 dark:bg-red-900/30">
                <Icon name="exclamationCircle" size="md" class="text-red-600 dark:text-red-400" />
              </div>
              <div class="flex-1">
                <h3 :class="bolt ? 'inline font-semibold' : 'text-sm font-semibold text-red-800 dark:text-red-300'">
                  {{ t('redeem.redeemFailed') }}
                </h3>
                <p :class="bolt ? 'ml-2 inline' : 'mt-2 text-sm text-red-700 dark:text-red-400'">
                  {{ errorMessage }}
                </p>
              </div>
            </div>
          </transition>
        </div>
      </div>

      <BoltRedeemContact v-if="bolt" :contact-info="contactInfo" />
      <RedeemRules v-else :contact-info="contactInfo" />
      <RedeemActivity
        v-model:page-size="historyPageSize"
        :bolt="bolt || pixel"
        :history="history"
        :history-total="historyTotal"
        :history-page="historyPage"
        :loading-history="loadingHistory"
        :submitting="submitting"
        @page="fetchHistory"
      />
    </div>
  </AppLayout>
</template>

<script setup lang="ts">
import { ref, computed, onMounted } from 'vue'
import { useI18n } from 'vue-i18n'
import { useAuthStore } from '@/stores/auth'
import { useAppStore } from '@/stores/app'
import { useSubscriptionStore } from '@/stores/subscriptions'
import { redeemAPI, authAPI, type RedeemHistoryItem } from '@/api'
import { wallet } from '@/api/stardrop'
import AppLayout from '@/components/layout/AppLayout.vue'
import Icon from '@/components/icons/Icon.vue'
import BoltRedeemBalance from '@/components/user/redeem/BoltRedeemBalance.vue'
import BoltRedeemContact from '@/components/user/redeem/BoltRedeemContact.vue'
import RedeemActivity from '@/components/user/redeem/RedeemActivity.vue'
import RedeemRules from '@/components/user/redeem/RedeemRules.vue'
import { balanceMasked, skin } from '@/composables/appearance'

const { t } = useI18n()
const authStore = useAuthStore()
const appStore = useAppStore()
const subscriptionStore = useSubscriptionStore()

import PixelHero from '@/components/user/drift/PixelHero.vue'
import { art } from '@/components/user/drift/pixelArt'
const pixel = computed(() => skin.value === 'drift')
const bolt = computed(() => skin.value === 'bolt')
const codeInput = ref<HTMLInputElement>()
const user = computed(() => authStore.user)

const redeemCode = ref('')
const submitting = ref(false)
const redeemResult = ref<{
  message: string
  type: string
  value: number
  new_balance?: number
  new_concurrency?: number
  group_name?: string
  validity_days?: number
} | null>(null)
const errorMessage = ref('')
const showBoxes = ref(false)
const showSuccessButton = computed(() =>
  bolt.value && !!redeemResult.value && !submitting.value && !redeemCode.value
)

// History data
const history = ref<RedeemHistoryItem[]>([])
const loadingHistory = ref(false)
const historyPage = ref(1)
const historyPageSize = ref(20)
const historyTotal = ref(0)
let historyRequest = 0
let loadedHistoryPageSize = 20
const contactInfo = ref('')

function clearCode() {
  redeemCode.value = ''
  codeInput.value?.focus()
}

const fetchHistory = async (page = 1) => {
  const request = ++historyRequest
  const pageSize = historyPageSize.value
  loadingHistory.value = true
  try {
    const result = await redeemAPI.getHistory(page, pageSize)
    if (request !== historyRequest) return
    history.value = result.items
    historyTotal.value = result.total
    historyPage.value = page
    historyPageSize.value = pageSize
    loadedHistoryPageSize = pageSize
  } catch (error) {
    if (request !== historyRequest) return
    historyPageSize.value = loadedHistoryPageSize
    appStore.showError(t('redeem.historyLoadFailed'))
    console.error('Failed to fetch history:', error)
  } finally {
    if (request === historyRequest) loadingHistory.value = false
  }
}

const handleRedeem = async () => {
  if (!redeemCode.value.trim()) {
    appStore.showError(t('redeem.pleaseEnterCode'))
    return
  }

  submitting.value = true
  errorMessage.value = ''
  redeemResult.value = null
  showBoxes.value = false

  try {
    const result = await redeemAPI.redeem(redeemCode.value.trim())

    redeemResult.value = result
    if (result.type === 'balance' && result.value > 0 && !authStore.isAdmin) {
      // Never delay redemption or change its success state for a promotion.
      void wallet().then(w => {
        showBoxes.value = w.pending || w.boxes.some(b => !b.opened_at) || (w.enabled && Number(w.progress) > 0)
      }).catch(() => undefined)
    }

    // Refresh user data to get updated balance/concurrency
    try {
      await authStore.refreshUser()
    } catch (error) {
      console.error('Failed to refresh user after redeem:', error)
      appStore.showWarning(t('redeem.userRefreshFailed'))
    }

    // If subscription type, immediately refresh subscription status
    if (result.type === 'subscription') {
      try {
        await subscriptionStore.fetchActiveSubscriptions(true) // force refresh
      } catch (error) {
        console.error('Failed to refresh subscriptions after redeem:', error)
        appStore.showWarning(t('redeem.subscriptionRefreshFailed'))
      }
    }

    // Clear the input
    redeemCode.value = ''

    // Refresh history
    await fetchHistory()

    // Show success toast
    appStore.showSuccess(t('redeem.codeRedeemSuccess'))
  } catch (error: any) {
    errorMessage.value = error.response?.data?.detail || t('redeem.failedToRedeem')

    appStore.showError(t('redeem.redeemFailed'))
  } finally {
    submitting.value = false
  }
}

onMounted(async () => {
  fetchHistory()
  try {
    const settings = await authAPI.getPublicSettings()
    contactInfo.value = settings.contact_info?.trim() ?? ''
  } catch (error) {
    console.error('Failed to load contact info:', error)
  }
})
</script>

<style scoped>
.redeem-heading, .bolt-redeem { width: 100%; max-width: 1200px; margin-inline: auto; }
.redeem-heading {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  margin-block: clamp(0px, 2vw - 16px, 13px) 7px;
}
.redeem-heading h2 {
  display: flex;
  align-items: center;
  gap: .46em;
  font-size: clamp(22px, 2.55vw, 32px);
  font-weight: 800;
  letter-spacing: -.02em;
  line-height: 1.4;
}
.redeem-heading .stamp, .bolt-redeem :deep(.stamp) {
  display: grid;
  place-items: center;
  flex: none;
  transform: rotate(-8deg);
  color: #19191d;
  background: linear-gradient(145deg, #edff98 1%, var(--v-pop) 50%, #beef26);
  border: var(--v-edge) solid;
  box-shadow: inset 0 1.5px 0 #ffffffe0, inset 0 -2px 0 #779d1340, 1.5px 2px, 1px 5px 9px #23194112;
}
.redeem-heading .stamp { width: 1.39em; height: 1.39em; border-radius: .35em; }
.redeem-heading .stamp svg { width: 1em; }
.strokes { width: .82em; align-self: flex-start; margin-left: -.25em; }
.bolt-redeem {
  --v-radius: 19px;
  --muted: #605e71;
  --separator: #e6e3ee;
  --tint: #f1ecff;
  --input-bg: #faf9fd;
  --input-line: #d3cede;
  --shadow: #232128;
  --lift: #34204a13;
  --highlight: #ffffffeb;
  --v-shadow: 1.5px 3px 0 var(--shadow), 0 12px 25px -8px var(--lift);
  container: redeem / inline-size;
}
.dark .bolt-redeem {
  --muted: #bdb9cb;
  --separator: #494650;
  --tint: #3a3050;
  --input-bg: #201e26;
  --input-line: #55515d;
  --shadow: #100e15;
  --lift: #05020a69;
  --highlight: #ffffff0f;
}
.bolt-redeem > * + * { margin-top: clamp(16px, 2.35cqw, 28px); }
.redeem-ticket {
  --cut: 47.5%;
  --notch: clamp(11px, 1.35cqw, 16px);
  position: relative;
  isolation: isolate;
  display: grid;
  grid-template-columns: var(--cut) minmax(0, 1fr);
}
.perforation { position: absolute; inset: 0 auto 0 var(--cut); z-index: 1; pointer-events: none; }
.perforation::before {
  content: '';
  position: absolute;
  inset: calc(var(--notch) + 8px) auto calc(var(--notch) + 8px) -9px;
  width: 2px;
  background: repeating-linear-gradient(to bottom, #ffffffaa 0 5px, transparent 5px 11px);
  filter: drop-shadow(0 1px 0 #15053255);
}
.perforation i {
  position: absolute;
  top: -3px;
  left: calc(-1 * var(--notch));
  width: calc(2 * var(--notch));
  height: calc(var(--notch) + 3px);
  border: var(--v-edge) solid var(--v-line);
  border-top: 0;
  border-radius: 0 0 100% 100% / 0 0 175% 175%;
  background: var(--v-paper);
}
.perforation i + i {
  top: auto;
  bottom: -3px;
  transform: rotate(180deg);
  box-shadow: inset -1px -3px var(--shadow), 0 -4px var(--v-paper);
}
.ticket-form {
  position: relative;
  isolation: isolate;
  border-radius: 0 17px 17px 0;
  background:
    radial-gradient(ellipse at 100% 0, color-mix(in srgb, var(--v-soft) 28%, transparent), transparent 49%),
    linear-gradient(115deg, color-mix(in srgb, var(--tint) 35%, transparent), transparent 42%);
  box-shadow: inset 0 1px var(--highlight), inset 5px 0 12px -10px #24113c55;
  display: grid;
  align-content: center;
  grid-template-columns: minmax(0, 1fr);
  padding: clamp(24px, 3cqw, 38px) clamp(20px, 4.1cqw, 50px);
  min-height: clamp(234px, 28.5cqw, 326px);
}
.ticket-form::before {
  content: '';
  position: absolute;
  z-index: -1;
  inset: 0;
  border-radius: inherit;
  pointer-events: none;
  background: repeating-radial-gradient(ellipse at 104% -38%, transparent 0 6px, #a788e83d 6.5px 7px, transparent 7.5px 9px);
  mask-image: radial-gradient(ellipse 52% 55% at 101% -12%, #000, transparent 93%);
}
.ticket-label {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  margin-bottom: clamp(10px, 1.35cqw, 16px);
}
.ticket-label label { font-size: clamp(18px, 2.05cqw, 24px); font-weight: 750; }
.ticket-label span { display: flex; align-items: center; gap: 6px; color: var(--muted); font-size: clamp(12px, 1.12cqw, 13px); }
.ticket-label b {
  padding: 2px 4px;
  font: 600 .97em/1.1 Arial, sans-serif;
  color: var(--v-focus);
  background: var(--tint);
  border-radius: 5px;
  border: 1px solid color-mix(in srgb, var(--v-focus) 15%, transparent);
  box-shadow: 0 1px color-mix(in srgb, var(--v-focus) 27%, transparent);
}
.code-entry {
  display: flex;
  align-items: center;
  gap: clamp(8px, 1cqw, 12px);
  height: clamp(48px, 5.8cqw, 62px);
  padding: 0 5px 0 clamp(10px, 1.45cqw, 15px);
  border-radius: 13px;
  border: var(--v-edge) solid var(--input-line);
  background: linear-gradient(var(--input-bg), var(--v-panel));
  box-shadow: inset 0 2px 5px #251d390b, 0 1px var(--highlight);
}
.gift { display: flex; align-items: center; gap: clamp(9px, 1.25cqw, 15px); }
.gift::after { content: ''; width: 1px; height: 1.35em; background: var(--input-line); }
.gift svg { color: var(--v-focus); width: 23px; height: 23px; stroke-width: 1.8; }
.code-entry:focus-within {
  background: var(--v-panel);
  border-color: var(--v-focus);
  box-shadow: 0 0 0 4px color-mix(in srgb, var(--v-focus) 12%, transparent), 0 5px 14px #652cb810;
}
.code-entry input {
  flex: 1;
  min-width: 0;
  height: 95%;
  padding: 0;
  background: transparent;
  outline: none;
  border: 0;
  box-shadow: none;
  font: 600 clamp(16px, 1.7cqw, 20px) / 1.25 var(--mono);
  letter-spacing: .045em;
  caret-color: var(--v-focus);
}
.code-entry input::placeholder { font: 400 .9em system-ui, sans-serif; letter-spacing: 0; color: var(--muted); }
.clear-code { display: grid; place-items: center; width: 36px; height: 100%; color: var(--muted); }
.clear-code svg { width: 20px; height: 20px; padding: 4px; background: var(--separator); border-radius: 50%; }
.clear-code:hover { color: var(--v-focus); }
.redeem-now, .redeem-tip {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 6px;
  margin-top: clamp(14px, 1.75cqw, 21px);
}
.redeem-now {
  position: relative;
  isolation: isolate;
  overflow: hidden;
  width: 100%;
  height: clamp(45px, 5.1cqw, 56px);
  color: #19191d;
  border: var(--v-edge) solid currentColor;
  border-radius: 13px;
  background: linear-gradient(180deg, #e1ff66, var(--v-pop) 46%, #c6f124);
  box-shadow: inset 0 2px 0 #ffffffa6, inset 0 -3px 0 #8eaf2240, 1px 3px 0 currentColor, 0 7px 12px #6475171f;
  font-size: clamp(15px, 1.6cqw, 18px);
  font-weight: 750;
  letter-spacing: .03em;
}
.redeem-now::before {
  content: '';
  position: absolute;
  inset: 0;
  z-index: -1;
  background: linear-gradient(118deg, transparent 70%, #ffffff40 70% 76%, transparent 76% 78%, #fff4 78% 79%, transparent 79%);
  pointer-events: none;
}
.redeem-now svg { width: 1.25em; height: 1.25em; }
.redeem-now:enabled:hover {
  transform: translateY(-1px);
  box-shadow: inset 0 2px #fff9, inset 0 -3px #8eaf2240, 1px 4px currentColor, 0 8px 18px #98bf2944;
}
.redeem-now:enabled:hover::before { transform: translateX(12%); }
.redeem-now:enabled:active { box-shadow: inset 0 2px 5px #51651538; transform: translate(1px, 3px); }
.redeem-now:disabled {
  background: linear-gradient(180deg, #f1ffb6, #e4fa8b);
  color: #586231;
  border-color: #727953;
  box-shadow: inset 0 2px #fff9, inset 0 -2px #889d2426, 1px 2px #757a61;
  cursor: not-allowed;
}
.dark .redeem-now:disabled {
  color: #dfe4c8;
  background: linear-gradient(#50563b, #424734);
  box-shadow: inset 0 1px #fff2, 1px 2px var(--shadow);
}
.dark .redeem-now:disabled::before { opacity: .24; }
.redeem-now.redeemed:disabled {
  background: #a7f5cb;
  color: #19191d;
  border-color: currentColor;
  box-shadow: 2px 3px;
  cursor: default;
}
.ticket-feedback {
  margin-top: clamp(14px, 1.75cqw, 21px);
  text-align: center;
  overflow-wrap: anywhere;
  font-size: clamp(12px, 1.2cqw, 14px);
}
.result-details { display: flex; flex-wrap: wrap; justify-content: center; gap: 4px 12px; }
.redeem-tip { color: var(--muted); font-size: clamp(11.5px, 1.2cqw, 14px); text-wrap: pretty; }
@media (prefers-reduced-motion: no-preference) {
  .redeem-now { transition: transform .16s, background .18s, box-shadow .18s; }
  .redeem-now::before { transition: transform .42s ease; }
  .code-entry { transition: box-shadow .16s, border-color .16s; }
}
@container redeem (width < 760px) {
  .ticket-form { padding-inline: 19px; }
}
@container redeem (width < 660px) {
  .redeem-ticket {
    --banner-height: clamp(173px, 53.5cqw, 232px);
    grid-template-columns: minmax(0, 1fr);
    grid-template-rows: var(--banner-height) auto;
  }
  .perforation { inset: var(--banner-height) 0 auto; }
  .perforation::before {
    inset: -8px 20px auto;
    height: 1.5px;
    width: auto;
    background: repeating-linear-gradient(to right, #ffffff98 0 5px, transparent 5px 11px);
  }
  .perforation i {
    top: calc(-1 * var(--notch));
    left: -3px;
    width: calc(var(--notch) + 3px);
    height: calc(var(--notch) * 2);
    border: var(--v-edge) solid var(--v-line);
    border-left: 0;
    border-radius: 0 100% 100% 0 / 0 50% 50% 0;
  }
  .perforation i + i { left: auto; right: -3px; bottom: auto; box-shadow: inset -2px -1px var(--shadow), -4px 0 var(--v-paper); }
  .ticket-form { min-height: 0; padding: 19px clamp(16px, 5.5cqw, 26px) 18px; border-radius: 0 0 17px 17px; }
  .gift svg { width: 20px; height: 20px; }
  .ticket-label { flex-wrap: wrap; }
  .code-entry { height: 46px; }
  .redeem-tip { font-size: clamp(11px, 3.4cqw, 12px); }
}
@media (max-width: 700px) {
  .redeem-heading { margin-block: 0 -6px; }
}
@media (max-width: 360px) {
  .redeem-heading h2 { font-size: 20px; }
  .strokes { display: none; }
}

.fade-enter-active,
.fade-leave-active {
  transition: all 0.3s ease;
}

.fade-enter-from,
.fade-leave-to {
  opacity: 0;
  transform: translateY(-8px);
}
</style>
