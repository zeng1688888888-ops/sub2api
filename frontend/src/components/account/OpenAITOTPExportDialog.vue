<template>
  <button v-if="authStore.isAdmin" type="button" class="link-btn" data-testid="totp-export-open" :disabled="!configured || disabled" :title="!configured ? t('tokenGuardV2.totpExport.requiresConfiguration') : undefined" @click="open">{{ t('tokenGuardV2.totpExport.title') }}</button>
  <BaseDialog :show="opened" :title="t('tokenGuardV2.totpExport.title') + ' · ' + accountName" width="normal" @close="close">
    <div class="space-y-4">
      <p class="text-sm text-gray-600 dark:text-gray-300">{{ t('tokenGuardV2.totpExport.hint') }}</p>
      <p v-if="error" role="alert" class="text-sm text-red-600">{{ error }}</p>
      <label class="flex items-center gap-2 text-sm"><input v-model="includePassword" type="checkbox" :disabled="busy" @change="clearExport" />{{ t('tokenGuardV2.totpExport.includePassword') }}</label>
      <button type="button" class="btn btn-primary" data-testid="totp-export" :disabled="busy" @click="reveal">{{ t(busy ? 'tokenGuardV2.totpExport.loading' : 'tokenGuardV2.totpExport.reveal') }}</button>
      <div v-if="exported" class="space-y-3" data-testid="totp-export-result">
        <img v-if="qr" :src="qr" :alt="t('tokenGuardV2.totpExport.qr')" class="h-48 w-48 rounded bg-white" />
        <label class="block text-sm">{{ t('tokenGuardV2.totpExport.secret') }}<input :value="exported.secret" readonly class="input mt-1 w-full font-mono" autocomplete="off" /></label>
        <div class="flex flex-wrap gap-2">
          <button type="button" class="btn btn-secondary" data-testid="totp-download-json" @click="download('json')">{{ t('tokenGuardV2.totpExport.downloadJSON') }}</button>
          <button type="button" class="btn btn-secondary" data-testid="totp-download-txt" @click="download('txt')">{{ t(includePassword ? 'tokenGuardV2.totpExport.downloadCombo' : 'tokenGuardV2.totpExport.downloadSecret') }}</button>
        </div>
      </div>
    </div>
    <template #footer><button type="button" class="btn btn-secondary" @click="close">{{ t('common.close') }}</button></template>
  </BaseDialog>
</template>

<script setup lang="ts">
import { onBeforeUnmount, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import QRCode from 'qrcode'
import BaseDialog from '@/components/common/BaseDialog.vue'
import { exportTOTP, type TOTPExport } from '@/api/admin/openaiTotp'
import { useAuthStore } from '@/stores/auth'

const props = defineProps<{ accountId: number; accountName: string; configured: boolean; disabled?: boolean }>()
const authStore = useAuthStore()
const { t } = useI18n()
const opened = ref(false), busy = ref(false), includePassword = ref(false)
const exported = ref<TOTPExport | null>(null)
const error = ref(''), qr = ref('')
let generation = 0
let controller: AbortController | undefined

function clearExport() { exported.value = null; qr.value = ''; error.value = '' }
function close() {
  generation++
  controller?.abort()
  controller = undefined
  opened.value = false; busy.value = false; includePassword.value = false
  clearExport()
}
function open() {
  if (!authStore.isAdmin || !props.configured || props.disabled || opened.value) return
  close()
  opened.value = true
}
async function reveal() {
  if (!authStore.isAdmin || !props.configured || !opened.value || busy.value) return
  clearExport()
  const current = ++generation
  const withPassword = includePassword.value
  const requestController = new AbortController()
  controller = requestController
  busy.value = true
  try {
    const data = await exportTOTP(props.accountId, 'current', withPassword, requestController.signal)
    if (!opened.value || current !== generation) return
    exported.value = {
      email: data.email, secret: data.secret, otpauth_uri: data.otpauth_uri,
      source: data.source, state: data.state,
      ...(withPassword ? { password: data.password } : {})
    }
    const image = await QRCode.toDataURL(data.otpauth_uri, { width: 192, margin: 2 })
    if (opened.value && current === generation) qr.value = image
  } catch (value) {
    if (opened.value && current === generation) {
      clearExport()
      const reason = (value as { reason?: unknown })?.reason
      const messages: Record<string, string> = {
        TOTP_CONFIG_REQUIRED: 'notConfigured', TOTP_PASSWORD_REQUIRED: 'passwordMissing',
        TOTP_IDENTITY_MISMATCH: 'identityMismatch'
      }
      error.value = typeof reason === 'string' && Object.prototype.hasOwnProperty.call(messages, reason)
        ? t(`tokenGuardV2.bulkExport2fa.${messages[reason]}`)
        : t('tokenGuardV2.totpExport.failed')
    }
  } finally {
    if (current === generation) { busy.value = false; controller = undefined }
  }
}
function download(format: 'json' | 'txt') {
  if (!authStore.isAdmin || !opened.value || busy.value || !exported.value) return
  const data = exported.value
  const fields = includePassword.value ? [data.email, data.password, data.secret] : [data.email, data.secret]
  if (format === 'txt' && fields.some(value => !value || /[\r\n]|----/.test(value))) {
    error.value = t('tokenGuardV2.totpExport.useJSON')
    return
  }
  const content = format === 'json' ? JSON.stringify(data, null, 2) : fields.join('----') + '\n'
  const blob = new Blob([content], { type: format === 'json' ? 'application/json' : 'text/plain;charset=utf-8' })
  const url = URL.createObjectURL(blob)
  const anchor = document.createElement('a')
  anchor.href = url
  anchor.download = `openai-2fa-${props.accountId}.${format}`
  document.body.appendChild(anchor); anchor.click(); anchor.remove()
  setTimeout(() => URL.revokeObjectURL(url), 0)
}
watch(() => [props.accountId, props.configured, authStore.isAdmin], close)
onBeforeUnmount(close)
</script>
