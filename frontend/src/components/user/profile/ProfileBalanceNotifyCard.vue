<template>
  <div class="card" :class="{ 'account-panel account-alerts': compact }">
    <div v-if="!compact" class="border-b border-gray-100 px-6 py-4 dark:border-dark-700">
      <h2 class="text-lg font-medium text-gray-900 dark:text-white">
        {{ t('profile.balanceNotify.title') }}
      </h2>
      <p class="mt-1 text-sm text-gray-500 dark:text-gray-400">
        {{ t('profile.balanceNotify.description') }}
      </p>
    </div>
    <div :class="compact ? '' : 'px-6 py-6 space-y-6'">
      <!-- Enable toggle -->
      <div class="flex items-center justify-between">
        <h3 v-if="compact">
          <slot name="icon"><img class="pixel-icon" :src="art.money" alt="" /></slot>
          {{ t('profile.summary.alerts') }}
        </h3>
        <label v-else class="input-label mb-0">{{ t('profile.balanceNotify.enabled') }}</label>
        <label class="relative inline-flex items-center cursor-pointer">
          <input type="checkbox" v-model="notifyEnabled" :aria-label="t('profile.balanceNotify.enabled')" @change="handleToggle" class="sr-only peer" />
          <div class="w-11 h-6 bg-gray-200 peer-focus:outline-none peer-focus:ring-4 peer-focus:ring-primary-300 dark:peer-focus:ring-primary-800 rounded-full peer dark:bg-gray-700 peer-checked:after:translate-x-full peer-checked:after:border-white after:content-[''] after:absolute after:top-[2px] after:left-[2px] after:bg-white after:border-gray-300 after:border after:rounded-full after:h-5 after:w-5 after:transition-all dark:after:border-gray-600 peer-checked:bg-primary-600"></div>
        </label>
      </div>

      <template v-if="compact">
        <div class="account-setting">
          <div>
            <strong v-if="!expanded || !notifyEnabled">{{ t('profile.summary.threshold') }}</strong>
            <p v-if="!notifyEnabled">{{ t('profile.summary.alertsOff') }}</p>
            <p v-else-if="effectiveThreshold > 0">{{ t(percentage ? 'profile.summary.alertAtPercent' : 'profile.summary.alertAt', { amount: effectiveThreshold }) }}</p>
            <p v-else>{{ t('profile.summary.noThreshold') }}</p>
          </div>
          <button v-if="notifyEnabled" type="button" :class="actionClass" :aria-expanded="expanded" @click="expanded = !expanded">
            {{ t(expanded ? 'common.collapse' : 'common.edit') }} <Icon :name="expanded ? 'chevronUp' : 'edit'" size="sm" />
          </button>
        </div>
        <div v-if="notifyEnabled && !expanded" class="account-detail">
          <span>{{ t('profile.balanceNotify.extraEmails') }}</span>
          <b v-if="recipients.length">{{ recipients.join(', ') }}</b>
          <button v-else type="button" :class="actionClass" @click="openEmailSettings">
            {{ t('profile.summary.configureEmail') }} <Icon name="chevronRight" size="xs" />
          </button>
        </div>
      </template>

      <div v-if="notifyEnabled && (!compact || expanded)" :class="compact ? 'account-notify-form' : 'space-y-6'">
        <!-- Custom threshold with save button -->
        <div>
          <label for="balance-notify-threshold" class="input-label">
            <Icon v-if="compact" name="bell" size="sm" aria-hidden="true" />
            {{ t('profile.balanceNotify.threshold') }}
            <span v-if="!compact" class="text-xs text-gray-400 ml-2">{{ t('profile.balanceNotify.thresholdHint') }}</span>
          </label>
          <p v-if="compact" id="balance-notify-threshold-hint" class="mb-2 text-xs">{{ t('profile.balanceNotify.thresholdHint') }}</p>
          <div class="relative flex items-center gap-2">
            <span class="text-gray-500" :class="{ 'threshold-unit': compact }">{{ percentage ? '%' : '$' }}</span>
            <input
              id="balance-notify-threshold"
              v-model.number="customThreshold"
              type="number"
              min="0"
              step="0.01"
              :aria-describedby="compact ? 'balance-notify-threshold-hint' : undefined"
              class="input flex-1"
              :placeholder="thresholdPlaceholder"
            />
            <button
              @click="handleThresholdUpdate"
              :disabled="savingThreshold"
              class="btn btn-primary btn-sm whitespace-nowrap"
            >
              {{ savingThreshold ? t('common.saving') : t('common.save') }}
            </button>
          </div>
        </div>

        <!-- Email list with toggles -->
        <div>
          <label class="input-label" :for="canAddMore ? 'balance-notify-email' : undefined">
            <Icon v-if="compact" name="mail" size="sm" aria-hidden="true" />
            {{ t('profile.balanceNotify.extraEmails') }}
          </label>
          <p id="balance-notify-email-hint" class="mb-2 text-xs dark:text-yellow-400" :class="compact ? 'text-amber-800' : 'text-yellow-600'">
            {{ t('profile.balanceNotify.extraEmailsHint') }}
          </p>

          <!-- Saved email entries -->
          <div v-if="emailEntries.length > 0" class="space-y-2 mb-3">
            <div v-for="(entry, idx) in emailEntries" :key="idx"
              class="notify-address flex items-center justify-between px-3 py-2 bg-gray-50 dark:bg-dark-700 rounded-lg">
              <div class="flex items-center gap-2 min-w-0 flex-1">
                <label class="relative inline-flex items-center cursor-pointer shrink-0">
                  <input type="checkbox" :checked="!entry.disabled" :aria-label="entry.email" @change="handleEmailToggle(entry)" class="sr-only peer" />
                  <div class="w-9 h-5 bg-gray-200 peer-focus:outline-none rounded-full peer dark:bg-gray-600 peer-checked:after:translate-x-full peer-checked:after:border-white after:content-[''] after:absolute after:top-[2px] after:left-[2px] after:bg-white after:border-gray-300 after:border after:rounded-full after:h-4 after:w-4 after:transition-all dark:after:border-gray-500 peer-checked:bg-primary-600"></div>
                </label>
                <span class="text-sm text-gray-700 dark:text-gray-300 truncate">{{ entry.email }}</span>
              </div>
              <div class="flex items-center gap-2 shrink-0">
                <template v-if="!entry.verified">
                  <!-- Inline verify flow for saved unverified emails -->
                  <template v-if="verifyingEmail === entry.email">
                    <input
                      v-model="verifyCode"
                      type="text"
                      maxlength="6"
                      class="w-20 rounded border border-gray-300 px-2 py-1 text-xs dark:border-dark-500 dark:bg-dark-700"
                      :placeholder="t('profile.balanceNotify.codePlaceholder')"
                    />
                    <button @click="verifySavedEmail(entry.email)" :disabled="!verifyCode || verifyCode.length !== 6 || verifyingSaved" class="text-xs text-primary-600 hover:text-primary-700">
                      {{ t('profile.balanceNotify.verify') }}
                    </button>
                    <span v-if="verifyCountdown > 0" class="text-xs text-gray-400">{{ verifyCountdown }}s</span>
                    <button v-else @click="sendCodeForSaved(entry.email)" :disabled="sendingSavedCode" class="text-xs text-gray-500 hover:text-gray-700">
                      {{ t('profile.balanceNotify.resend') }}
                    </button>
                    <button @click="verifyingEmail = ''" class="text-xs text-gray-400 hover:text-gray-600">
                      {{ t('common.cancel') }}
                    </button>
                  </template>
                  <template v-else>
                    <button @click="sendCodeForSaved(entry.email)" :disabled="sendingSavedCode" class="text-xs text-primary-600 hover:text-primary-700">
                      {{ t('profile.balanceNotify.verify') }}
                    </button>
                    <span class="text-xs text-yellow-500">{{ t('profile.balanceNotify.unverified') }}</span>
                  </template>
                </template>
                <span v-else class="text-xs text-green-500">{{ t('profile.balanceNotify.verified') }}</span>
                <button @click="handleRemoveEmail(entry.email)" class="text-red-500 hover:text-red-700 text-xs">
                  {{ t('profile.balanceNotify.removeEmail') }}
                </button>
              </div>
            </div>
          </div>

          <!-- Pending (unverified) emails in verification flow -->
          <div v-if="pendingEmails.length > 0" class="space-y-2 mb-3">
            <div v-for="(pe, idx) in pendingEmails" :key="pe.email"
              class="flex items-center gap-2 px-3 py-2 bg-yellow-50 dark:bg-yellow-900/10 rounded-lg border border-yellow-200 dark:border-yellow-800">
              <span class="flex-1 text-sm text-gray-700 dark:text-gray-300">{{ pe.email }}</span>
              <div v-if="!pe.codeSent" class="flex items-center gap-1">
                <button @click="sendCodeFor(idx)" :disabled="pe.sending" class="text-xs text-primary-600 hover:text-primary-700">
                  {{ t('profile.balanceNotify.sendCode') }}
                </button>
                <button @click="pendingEmails.splice(idx, 1)" class="text-xs text-red-500 hover:text-red-700 ml-1">
                  {{ t('profile.balanceNotify.removeEmail') }}
                </button>
              </div>
              <div v-else class="flex items-center gap-1">
                <input
                  v-model="pe.code"
                  type="text"
                  maxlength="6"
                  class="w-20 rounded border border-gray-300 px-2 py-1 text-xs dark:border-dark-500 dark:bg-dark-700"
                  :placeholder="t('profile.balanceNotify.codePlaceholder')"
                />
                <button @click="verifyPending(idx)" :disabled="!pe.code || pe.code.length !== 6 || pe.verifying" class="text-xs text-primary-600 hover:text-primary-700">
                  {{ t('profile.balanceNotify.verify') }}
                </button>
                <span v-if="pe.countdown > 0" class="text-xs text-gray-400">{{ pe.countdown }}s</span>
                <button v-else @click="sendCodeFor(idx)" :disabled="pe.sending" class="text-xs text-gray-500 hover:text-gray-700">
                  {{ t('profile.balanceNotify.resend') }}
                </button>
              </div>
            </div>
          </div>

          <!-- Add new email input (hidden when at limit) -->
          <div v-if="canAddMore" class="flex gap-2">
            <input
              id="balance-notify-email"
              ref="emailInput"
              v-model="newEmail"
              type="email"
              aria-describedby="balance-notify-email-hint"
              class="input flex-1"
              :placeholder="t('profile.balanceNotify.emailPlaceholder')"
              @keyup.enter="addPendingEmail"
            />
            <button
              @click="addPendingEmail"
              :disabled="!newEmail"
              class="btn btn-secondary whitespace-nowrap"
            >
              {{ t('common.add') }}
            </button>
          </div>
          <p v-else class="text-xs text-gray-400">
            {{ t('profile.balanceNotify.maxEmailsReached') }}
          </p>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { ref, computed, nextTick, watch, onMounted, onUnmounted } from 'vue'
import { useI18n } from 'vue-i18n'
import { useAuthStore } from '@/stores/auth'
import { useAppStore } from '@/stores/app'
import { userAPI } from '@/api'
import { extractApiErrorMessage } from '@/utils/apiError'
import type { NotifyEmailEntry } from '@/types'
import { Icon } from '@/components/icons'
import { art } from '../drift/pixelArt'
import { maskEmail } from './maskEmail'

const maxTotalEmails = 3

interface PendingEmail {
  email: string
  codeSent: boolean
  code: string
  sending: boolean
  verifying: boolean
  countdown: number
  timer: ReturnType<typeof setInterval> | null
}

const props = defineProps<{
  compact?: boolean
  actionClass?: string
  percentage?: boolean
  enabled: boolean
  threshold: number | null
  extraEmails: NotifyEmailEntry[]
  systemDefaultThreshold: number
  userEmail: string
}>()

const { t } = useI18n()
const authStore = useAuthStore()
const appStore = useAppStore()

const notifyEnabled = ref(props.enabled)
const customThreshold = ref<number | null>(props.threshold)
const emailEntries = ref<NotifyEmailEntry[]>([...props.extraEmails])
const expanded = ref(false)
const effectiveThreshold = computed(() => props.threshold ?? props.systemDefaultThreshold)
const thresholdPlaceholder = computed(() => {
  const amount = props.systemDefaultThreshold
  if (amount <= 0) return t('profile.balanceNotify.thresholdPlaceholder')
  return `${t('profile.balanceNotify.systemDefault')} ${props.percentage ? `${amount}%` : `$${amount}`}`
})
// Only verified, enabled addresses receive alerts. The login email is just a form suggestion.
const recipients = computed(() => emailEntries.value
  .filter(entry => entry.verified && !entry.disabled)
  .map(entry => maskEmail(entry.email)))
const pendingEmails = ref<PendingEmail[]>([])
const newEmail = ref('')
const emailInput = ref<HTMLInputElement | null>(null)
const savingThreshold = ref(false)

// State for verifying saved unverified emails
const verifyingEmail = ref('')
const verifyCode = ref('')
const verifyingSaved = ref(false)
const sendingSavedCode = ref(false)
const verifyCountdown = ref(0)
let verifyTimer: ReturnType<typeof setInterval> | null = null
let disposed = false

const canAddMore = computed(() => {
  return emailEntries.value.length + pendingEmails.value.length < maxTotalEmails
})

async function openEmailSettings() {
  expanded.value = true
  await nextTick()
  emailInput.value?.focus()
}

watch(() => props.enabled, (val) => { notifyEnabled.value = val })
watch(() => props.threshold, (val) => { customThreshold.value = val })
watch(() => props.extraEmails, (val) => { emailEntries.value = [...val] })

// When list is empty on mount, pre-fill the add input with user's email
onMounted(() => {
  if (emailEntries.value.length === 0 && props.userEmail) {
    newEmail.value = props.userEmail
  }
})

onUnmounted(() => {
  disposed = true
  for (const pe of pendingEmails.value) {
    if (pe.timer) clearInterval(pe.timer)
  }
  if (verifyTimer) clearInterval(verifyTimer)
})

const handleToggle = async () => {
  try {
    const updated = await userAPI.updateProfile({ balance_notify_enabled: notifyEnabled.value })
    authStore.user = updated
  } catch (err: unknown) {
    appStore.showError(extractApiErrorMessage(err, t('common.error')))
    notifyEnabled.value = !notifyEnabled.value
  }
}

const handleThresholdUpdate = async () => {
  savingThreshold.value = true
  try {
    const threshold = customThreshold.value && customThreshold.value > 0 ? customThreshold.value : 0
    const updated = await userAPI.updateProfile({ balance_notify_threshold: threshold })
    authStore.user = updated
    appStore.showSuccess(t('common.saved'))
  } catch (err: unknown) {
    appStore.showError(extractApiErrorMessage(err, t('common.error')))
  } finally {
    savingThreshold.value = false
  }
}

async function handleEmailToggle(entry: NotifyEmailEntry) {
  const newDisabled = !entry.disabled
  try {
    const updated = await userAPI.toggleNotifyEmail(entry.email, newDisabled)
    authStore.user = updated
    emailEntries.value = [...updated.balance_notify_extra_emails]
  } catch (err: unknown) {
    appStore.showError(extractApiErrorMessage(err, t('common.error')))
  }
}

function addPendingEmail() {
  const email = newEmail.value.trim()
  if (!email) return
  // Check duplicates
  const isDuplicate = emailEntries.value.some(e => e.email.toLowerCase() === email.toLowerCase())
    || pendingEmails.value.some(p => p.email.toLowerCase() === email.toLowerCase())
  if (isDuplicate) {
    appStore.showError(t('profile.balanceNotify.emailDuplicate'))
    return
  }
  pendingEmails.value.push({ email, codeSent: false, code: '', sending: false, verifying: false, countdown: 0, timer: null })
  newEmail.value = ''
}

async function sendCodeFor(idx: number) {
  const pe = pendingEmails.value[idx]
  if (!pe) return
  pe.sending = true
  try {
    await userAPI.sendNotifyEmailCode(pe.email)
    if (disposed || !pendingEmails.value.includes(pe)) return
    pe.codeSent = true
    pe.countdown = 60
    pe.timer = setInterval(() => {
      pe.countdown--
      if (pe.countdown <= 0 && pe.timer) {
        clearInterval(pe.timer)
        pe.timer = null
      }
    }, 1000)
    appStore.showSuccess(t('profile.balanceNotify.codeSent'))
  } catch (err: unknown) {
    appStore.showError(extractApiErrorMessage(err, t('common.error')))
  } finally {
    pe.sending = false
  }
}

async function verifyPending(idx: number) {
  const pe = pendingEmails.value[idx]
  if (!pe || !pe.code || pe.code.length !== 6) return
  pe.verifying = true
  try {
    await userAPI.verifyNotifyEmail(pe.email, pe.code)
    if (pe.timer) clearInterval(pe.timer)
    pendingEmails.value = pendingEmails.value.filter(entry => entry !== pe)
    appStore.showSuccess(t('profile.balanceNotify.verifySuccess'))
    const updated = await userAPI.getProfile()
    authStore.user = updated
    emailEntries.value = [...updated.balance_notify_extra_emails]
  } catch (err: unknown) {
    appStore.showError(extractApiErrorMessage(err, t('common.error')))
  } finally {
    pe.verifying = false
  }
}

const handleRemoveEmail = async (email: string) => {
  try {
    await userAPI.removeNotifyEmail(email)
    appStore.showSuccess(t('profile.balanceNotify.removeSuccess'))
    const updated = await userAPI.getProfile()
    authStore.user = updated
    emailEntries.value = [...updated.balance_notify_extra_emails]
  } catch (err: unknown) {
    appStore.showError(extractApiErrorMessage(err, t('common.error')))
  }
}

// Verify saved unverified emails
async function sendCodeForSaved(email: string) {
  sendingSavedCode.value = true
  try {
    await userAPI.sendNotifyEmailCode(email)
    if (disposed) return
    verifyingEmail.value = email
    verifyCode.value = ''
    verifyCountdown.value = 60
    if (verifyTimer) clearInterval(verifyTimer)
    verifyTimer = setInterval(() => {
      verifyCountdown.value--
      if (verifyCountdown.value <= 0 && verifyTimer) {
        clearInterval(verifyTimer)
        verifyTimer = null
      }
    }, 1000)
    appStore.showSuccess(t('profile.balanceNotify.codeSent'))
  } catch (err: unknown) {
    appStore.showError(extractApiErrorMessage(err, t('common.error')))
  } finally {
    sendingSavedCode.value = false
  }
}

async function verifySavedEmail(email: string) {
  if (!verifyCode.value || verifyCode.value.length !== 6) return
  verifyingSaved.value = true
  try {
    await userAPI.verifyNotifyEmail(email, verifyCode.value)
    verifyingEmail.value = ''
    verifyCode.value = ''
    if (verifyTimer) { clearInterval(verifyTimer); verifyTimer = null }
    appStore.showSuccess(t('profile.balanceNotify.verifySuccess'))
    const updated = await userAPI.getProfile()
    authStore.user = updated
    emailEntries.value = [...updated.balance_notify_extra_emails]
  } catch (err: unknown) {
    appStore.showError(extractApiErrorMessage(err, t('common.error')))
  } finally {
    verifyingSaved.value = false
  }
}
</script>

<style scoped>
.account-notify-form {
  container-type: inline-size;
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(min(100%, 360px), 1fr));
  gap: 14px;
  align-items: start;
  color: var(--profile-muted, var(--px-muted));
}
.account-notify-form > div {
  min-width: 0;
  padding: clamp(12px, 1.2vw, 18px);
  background: color-mix(in srgb, var(--v-soft) 25%, var(--v-panel));
  border: 1px solid color-mix(in srgb, var(--v-focus) 17%, var(--v-panel));
  border-radius: var(--v-radius);
}
.account-notify-form .input-label {
  display: flex;
  align-items: center;
  gap: 7px;
  margin-bottom: 5px;
  font-size: 14px;
  font-weight: 700;
  color: var(--v-ink);
}
.account-notify-form .input-label svg { color: var(--v-focus); }
.account-notify-form .threshold-unit {
  position: absolute;
  left: 12px;
  color: var(--v-focus);
  font-weight: 700;
  pointer-events: none;
}
.account-notify-form .input[type=number] { padding-left: 32px; }
.account-notify-form .input { min-width: 0; }
.account-notify-form .btn { min-height: 40px; padding-inline: 15px; font-size: 14px; }
.account-notify-form .notify-address { background: var(--v-panel); }
.account-notify-form .notify-address .truncate { white-space: normal; }
.account-notify-form .text-primary-600 { color: var(--v-focus); }
.account-notify-form .text-green-500 { color: color-mix(in srgb, #10b981 48%, var(--v-ink)); }
.account-notify-form .text-yellow-500 { color: color-mix(in srgb, #e09209 50%, var(--v-ink)); }
.account-notify-form .text-red-500 { color: color-mix(in srgb, #f43f5e 64%, var(--v-ink)); }
.account-notify-form .space-y-2 button:hover:not(:disabled) { text-decoration: underline; }
.account-notify-form .space-y-2 > div { flex-wrap: wrap; gap: 8px; }
.account-notify-form .space-y-2 > div > :first-child { min-width: min(210px, 100%); }
.account-notify-form .space-y-2 > div > :last-child { flex-wrap: wrap; max-width: 100%; }
@container (max-width: 310px) {
  .account-notify-form .input { font-size: 13px; padding-inline: 9px; }
  .account-notify-form .input[type=number] { padding-left: 25px; }
  .account-notify-form .threshold-unit { left: 9px; }
  .account-notify-form .btn { padding-inline: 9px; }
}
</style>
