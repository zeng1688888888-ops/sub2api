<template>
  <AppLayout>
    <template v-if="status" #heading>
      <QQClubBanner :group-id="status.group_id" />
    </template>
    <div class="club" :class="`club-${skin}`" :aria-busy="loading || saving">
      <div v-if="!status" class="card space-y-4 p-10 text-center" role="status">
        <p>{{ t(loading ? 'common.loading' : 'qqClub.loadError') }}</p>
        <button v-if="!loading" class="btn btn-secondary" type="button" @click="load()">
          <Icon name="refresh" size="sm" /> {{ t('common.refresh') }}
        </button>
      </div>
      <template v-else>
        <div class="club-grid">
          <section class="card binding">
            <h3>
              <img v-if="skin === 'drift'" class="pixel-icon" :src="art.keys" alt="" />
              <Icon v-else :name="status.bound && !replacing ? 'checkCircle' : 'link'" />
              {{ t(replacing ? 'qqClub.replace' : status.bound ? 'qqClub.linked' : 'qqClub.title') }}
              <button v-if="status.bound && !replacing" type="button" class="refresh" :disabled="loading || saving" @click="load()">
                <Icon name="refresh" size="sm" :class="{ 'animate-spin': loading }" /> {{ t('common.refresh') }}
              </button>
            </h3>
            <template v-if="status.bound && !replacing">
              <strong class="masked">{{ status.masked_qq }}</strong>
              <div class="attendance" role="status">
                <span><Icon :name="status.checked_today ? 'checkCircle' : 'calendar'" />{{ t(status.checked_today ? 'qqClub.today' : 'qqClub.pending') }}</span>
                <strong>{{ t('qqClub.streak', { count: status.streak }) }}</strong>
              </div>
              <p>{{ t('qqClub.attendance') }} <RouterLink class="font-semibold underline" to="/checkin">{{ t('nav.checkin') }}</RouterLink></p>
              <div class="actions">
                <button type="button" class="btn btn-secondary replace" :disabled="saving || loading" @click="replacing = true">
                  <Icon name="refresh" size="sm" />{{ t('qqClub.replace') }}
                </button>
                <button class="unlink" type="button" :disabled="saving || loading" @click="confirming = true">
                  {{ t('qqClub.unbind') }}
                </button>
              </div>
            </template>
            <template v-else>
              <p v-if="replacing" class="preserved">{{ t('qqClub.preserved', { qq: status.masked_qq }) }}</p>
              <div v-if="status.bot_id" class="pair">
                <p>{{ t('qqClub.intro') }}</p>
                <div class="bot-row">
                  <span>{{ t('qqClub.bot') }}</span>
                  <button type="button" class="copy-bot" :title="t('qqClub.copyBot')" @click="copyToClipboard(status.bot_id)">
                    {{ status.bot_id }} <Icon name="copy" size="sm" />
                  </button>
                  <a class="open-chat" :href="qqChatHref(status.bot_id, mobile)">{{ t('qqClub.chat') }} <Icon name="externalLink" size="sm" /></a>
                </div>
                <template v-if="pending">
                  <div class="pending-panel">
                    <div class="pair-progress"><span>{{ t('qqClub.waiting') }}</span><time>{{ countdown }}</time></div>
                    <code v-if="instruction" class="instruction" dir="ltr">{{ instruction }}</code>
                    <p v-else>{{ t('qqClub.hidden') }}</p>
                    <div class="actions">
                      <button v-if="instruction" type="button" class="btn btn-primary copy-instruction" @click="copyToClipboard(instruction)">
                        <Icon name="copy" size="sm" />{{ t('qqClub.copyCommand') }}
                      </button>
                      <button v-else type="button" class="btn btn-primary generate" :disabled="saving || loading" @click="startPair">
                        {{ t('qqClub.regenerate') }}
                      </button>
                      <button type="button" class="btn btn-secondary check" :disabled="saving || loading || checking" @click="load('manual')">
                        {{ t('qqClub.checkResult') }}
                      </button>
                    </div>
                  </div>
                  <p v-if="pollError" role="alert">{{ t('qqClub.pollError') }}</p>
                </template>
                <template v-else>
                  <p v-if="feedback" role="status" class="feedback">{{ t(feedback) }}</p>
                  <button type="button" class="btn btn-primary generate" :disabled="saving || loading" @click="startPair">
                    {{ t(saving ? 'common.loading' : 'qqClub.generate') }}
                  </button>
                </template>
                <p class="privacy"><Icon name="shield" size="sm" />{{ t('qqClub.privateWarning') }}</p>
              </div>
              <button v-if="pending || replacing" type="button" class="cancel-pair" :disabled="saving || loading" @click="cancelPair">
                {{ t(replacing ? 'qqClub.cancelReplace' : 'qqClub.cancel') }}
              </button>
              <component :is="status.bot_id ? 'details' : 'div'" class="alternative">
                <summary v-if="status.bot_id">{{ t('qqClub.alternative') }}</summary>
                <form autocomplete="off" @submit.prevent="changeBinding(true)">
                  <p>{{ t('qqClub.how') }}</p>
                  <div class="fields">
                    <label>
                      {{ t('qqClub.account') }}
                      <input v-model.trim="qq" class="input" type="text" inputmode="numeric" maxlength="12"
                        required autocomplete="off" :disabled="saving" />
                    </label>
                    <label>
                      {{ t('qqClub.code') }}
                      <input v-model.trim="code" class="input uppercase" type="text" maxlength="12"
                        :placeholder="t('qqClub.codeHint')" :spellcheck="false" autocapitalize="characters"
                        required autocomplete="off" aria-describedby="qq-warning" :disabled="saving" />
                    </label>
                  </div>
                  <p id="qq-warning" class="privacy"><Icon name="shield" size="sm" />{{ t('qqClub.warning') }}</p>
                  <button class="btn btn-primary" type="submit" :disabled="!valid || saving || loading">
                    {{ t(saving ? 'common.loading' : replacing ? 'qqClub.confirmReplace' : 'qqClub.confirm') }}
                  </button>
                </form>
              </component>
            </template>
          </section>
          <section class="card commands">
            <h3>
              <img v-if="skin === 'drift'" class="pixel-icon" :src="art.star" alt="" />
              <Icon v-else name="chat" /> {{ t('qqClub.commands') }}
            </h3>
            <p>{{ t('qqClub.hint') }}</p>
            <dl>
              <div v-for="item in commands" :key="item.key">
                <dt>
                  <button type="button" @click="copyToClipboard(item.command)">
                    {{ item.command }} <Icon name="copy" size="sm" />
                  </button>
                </dt>
                <dd>
                  {{ t(`qqClub.${item.key}`) }}
                  <RouterLink v-if="item.key === 'balance'" to="/dashboard">{{ t('qqClub.webBalance') }}</RouterLink>
                  <RouterLink v-else-if="item.key === 'checkin'" to="/checkin">{{ t('nav.checkin') }}</RouterLink>
                  <RouterLink v-else-if="item.key === 'invite'" to="/affiliate">{{ t('qqClub.webInvites') }}</RouterLink>
                </dd>
              </div>
            </dl>
          </section>
        </div>
      </template>
    </div>
    <ConfirmDialog :show="confirming" :title="t('qqClub.unbind')" :message="t('qqClub.confirmUnbind')"
      :confirm-text="t('qqClub.unbind')" danger @confirm="changeBinding(false)" @cancel="confirming = false" />
    <TotpStepUpDialog :controller="stepUp" />
  </AppLayout>
</template>

<script setup lang="ts">
import { computed, onMounted, onUnmounted, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import { bindQQ, cancelQQPairing, getQQBinding, startQQPairing, unbindQQ, type QQBindingStatus } from '@/api/qqClub'
import { qqChatHref } from '@/utils/siteContact'
import { isMobileDevice } from '@/utils/device'
import TotpStepUpDialog from '@/components/auth/TotpStepUpDialog.vue'
import ConfirmDialog from '@/components/common/ConfirmDialog.vue'
import Icon from '@/components/icons/Icon.vue'
import AppLayout from '@/components/layout/AppLayout.vue'
import QQClubBanner from '@/components/user/QQClubBanner.vue'
import { art } from '@/components/user/drift/pixelArt'
import { skin } from '@/composables/appearance'
import { useClipboard } from '@/composables/useClipboard'
import { isStepUpBlocked, isStepUpCancelled, useStepUp } from '@/composables/useStepUp'
import { useAppStore } from '@/stores/app'

const { t } = useI18n()
const app = useAppStore()
const { copyToClipboard } = useClipboard()
const stepUp = useStepUp()
const mobile = isMobileDevice()
const status = ref<QQBindingStatus | null>(null)
const replacing = ref(false)
const checking = ref(false)
const feedback = ref('')
const pollError = ref(false)
const instruction = ref('')
const seconds = ref(0)
const pending = computed(() => status.value?.pairing?.state === 'pending' && seconds.value > 0)
const countdown = computed(() => [Math.floor(seconds.value / 60), seconds.value % 60]
  .map(n => String(n).padStart(2, '0')).join(':'))
const loading = ref(false)
const saving = ref(false)
const confirming = ref(false)
const qq = ref('')
const code = ref('')
const valid = computed(() => /^[1-9][0-9]{4,11}$/.test(qq.value) && /^[A-Za-z2-7]{12}$/.test(code.value))
// These are the literal group commands, even when the website is displayed in English.
const commands = computed(() => [
  ...(!status.value?.bound && !status.value?.bot_id ? [{ command: '绑定', key: 'requestCode' }] : []),
  { command: '签到', key: 'checkin' },
  { command: '我的余额', key: 'balance' },
  ...(app.cachedPublicSettings?.affiliate_enabled ? [{ command: '我的邀请', key: 'invite' }] : []),
  { command: '帮助', key: 'help' },
])

let timer: ReturnType<typeof setInterval> | undefined
let deadline = 0
let nextPoll = 0
let revision = 0
let disposed = false

function stopWaiting() {
  clearInterval(timer)
  timer = undefined
  instruction.value = ''
  seconds.value = 0
  pollError.value = false
}

function tick() {
  seconds.value = Math.max(0, Math.ceil((deadline - Date.now()) / 1000))
  if (seconds.value === 0) {
    stopWaiting()
    feedback.value = 'qqClub.expired'
    if (!document.hidden) void load('auto')
  } else if (!document.hidden && Date.now() >= nextPoll) {
    nextPoll = Date.now() + 3000
    void load('auto')
  }
}

function sync(next: QQBindingStatus, issuedCode?: string) {
  const last = status.value?.pairing
  const pair = next.pairing
  status.value = next
  pollError.value = false
  if (pair?.state === 'pending' && pair.expires_in > 0 && next.bot_id) {
    replacing.value = next.bound
    if (pair.id !== last?.id || !timer) {
      stopWaiting()
      feedback.value = ''
      // The command only lives in this tab; GET and browser storage never contain the code.
      instruction.value = issuedCode ? `绑定码 ${issuedCode}` : ''
      seconds.value = pair.expires_in
      deadline = Date.now() + seconds.value * 1000
      nextPoll = Date.now() + 3000
      timer = setInterval(tick, 1000)
    }
    return
  }
  stopWaiting()
  if (pair?.state === 'conflict') {
    replacing.value = next.bound
    feedback.value = 'qqClub.conflict'
  } else if (next.bound && pair?.state === 'linked' && last?.state === 'pending' && pair.id === last.id) {
    app.showSuccess(t('qqClub.done'))
    replacing.value = false
    qq.value = code.value = ''
    feedback.value = ''
  } else {
    // After a long background pause the server may have already dropped the
    // result ID. A confirmed link takes precedence over the local countdown.
    const expired = !next.bound && last?.state === 'pending' && !pair && Date.now() >= deadline && !!next.bot_id
    feedback.value = expired ? 'qqClub.expired' : ''
    replacing.value = false
    if (next.bound) qq.value = code.value = ''
  }
}

async function load(mode: 'normal' | 'manual' | 'auto' = 'normal') {
  if (disposed || loading.value || (mode !== 'normal' && (checking.value || saving.value))) return
  const current = ++revision
  if (mode === 'normal') loading.value = true
  else checking.value = true
  try {
    const next = await getQQBinding()
    if (current !== revision || disposed) return
    sync(next)
    if (mode === 'manual' && pending.value) app.showInfo(t('qqClub.stillWaiting'))
  } catch {
    if (current !== revision || disposed) return
    if (mode === 'normal') status.value = null
    else pollError.value = true
  } finally {
    if (current === revision) loading.value = checking.value = false
  }
}

// Invalidate any in-flight poll before a mutation, including while the 2FA prompt is open.
async function mutate(action: () => Promise<void>) {
  if (saving.value || loading.value || disposed) return
  revision++
  checking.value = false
  saving.value = true
  try {
    await action()
  } catch (error) {
    if (isStepUpCancelled(error) || disposed) return
    const reason = (error as { reason?: string })?.reason
    if (isStepUpBlocked(error)) app.showError(t('stepUp.notEnabled'))
    else if (reason === 'QQ_CODE_INVALID') app.showError(t('qqClub.invalid'))
    else if (reason === 'QQ_WAIT') app.showError(t('qqClub.cooldown'))
    else {
      app.showError(t(reason === 'QQ_ALREADY_BOUND' ? 'qqClub.conflict' : 'qqClub.failed'))
      await load()
    }
    code.value = ''
  } finally {
    saving.value = false
  }
}

async function startPair() {
  const current = status.value
  if (!current?.bot_id || current.bound !== replacing.value) return
  await mutate(async () => {
    const { code: secret, ...pairing } = await stepUp.run(() => startQQPairing(current.bound))
    if (!disposed) sync({ ...current, pairing }, secret)
  })
}

async function cancelPair() {
  const pair = status.value?.pairing
  await mutate(async () => {
    const cancelRequest = pair && (pair.state === 'pending' || pair.state === 'conflict')
    if (cancelRequest) await stepUp.run(() => cancelQQPairing(pair.id))
    stopWaiting()
    feedback.value = ''
    replacing.value = false
    qq.value = code.value = ''
    // A newer request may have been created in a different tab during cancellation.
    if (cancelRequest) await load()
  })
}

async function changeBinding(link: boolean) {
  if (!status.value || (!link && !status.value.bound) || (link && (!valid.value || status.value.bound !== replacing.value))) return
  confirming.value = false
  await mutate(async () => {
    const number = qq.value
    const pin = code.value.toUpperCase()
    const replace = replacing.value
    await stepUp.run(link ? () => bindQQ(number, pin, replace) : unbindQQ)
    stopWaiting()
    replacing.value = false
    feedback.value = ''
    qq.value = code.value = ''
    app.showSuccess(t(link ? 'qqClub.done' : 'qqClub.removed'))
    await load()
  })
}

function onVisible() {
  if (!document.hidden && status.value?.pairing?.state === 'pending') void load('auto')
}

onMounted(() => {
  document.addEventListener('visibilitychange', onVisible)
  void load()
})
onUnmounted(() => {
  disposed = true
  stopWaiting()
  document.removeEventListener('visibilitychange', onVisible)
})
</script>

<style scoped>
.club { max-width: 1650px; margin: auto; color: var(--v-ink); }
.club-classic { max-width: 1080px; margin: auto; }
.club-grid { display: grid; grid-template-columns: minmax(0, 1.06fr) minmax(0, 1fr); gap: 20px; }
.club section { min-width: 0; padding: clamp(20px, 2.2vw, 32px); }
.club h3, .attendance span, .refresh, .privacy { display: flex; gap: 9px; align-items: center; }
.club h3 { font-size: 18px; font-weight: 750; line-height: 1.45; flex-wrap: wrap; }
.club h3 > svg, .refresh { color: var(--v-focus); }
.club p, .club dd { color: color-mix(in srgb, currentColor 76%, transparent); font-size: 14px; line-height: 1.75; }
.club p { margin-top: 9px; }
.club button { gap: 7px; }
.club-bolt h3 { font-size: clamp(19px, 1.6vw, 24px); gap: 12px; font-weight: 800; }
.club-bolt h3 > svg { width: 31px; height: 31px; padding: 5px; color: #1a1921; border: 1.5px solid; border-radius: 8px; background: var(--v-pop); box-shadow: 1px 2px 0; transform: rotate(-6deg); }
.club-bolt .commands h3 > svg { background: #c8afff; transform: rotate(6deg); }
.binding { display: flex; flex-direction: column; align-items: flex-start; }
.binding h3, .binding form { width: 100%; }
.fields { display: grid; grid-template-columns: 1fr 1fr; gap: 16px; margin-top: 21px; }
.fields label { font-size: 14px; font-weight: 650; min-width: 0; }
.fields input { margin-top: 8px; width: 100%; font-weight: 500; font-family: var(--mono, monospace); }
.fields input::placeholder { text-transform: none; }
.privacy { align-items: flex-start; font-size: 13px; margin: 15px 0 21px; }
.privacy svg { flex-shrink: 0; margin-top: 3px; color: var(--v-focus); }
.binding .btn-primary { min-width: 140px; }
.refresh { margin-left: auto; font-size: 13px; }
.masked { margin: 16px 0; font: 800 32px/1.25 var(--mono, monospace); letter-spacing: -.035em; }
.attendance { display: flex; gap: 10px; flex-wrap: wrap; align-items: center; justify-content: space-between; width: 100%; padding: 14px; border-radius: var(--v-radius); color: var(--v-focus); background: var(--v-soft); font-size: 14px; }
.binding .unlink { color: var(--v-ink); opacity: .76; font-size: 14px; }
.actions, .bot-row, .copy-bot, .open-chat, .pair-progress { display: flex; gap: 8px; align-items: center; flex-wrap: wrap; }
.actions { gap: 12px 18px; margin-top: 18px; }
.pair, .alternative { width: 100%; min-width: 0; }
.bot-row { font-size: 14px; margin-top: 17px; gap: 8px 12px; }
.copy-bot { font-family: var(--mono, monospace); font-size: 16px; font-weight: 750; }
.open-chat, .cancel-pair { color: var(--v-focus); font-weight: 600; font-size: 14px; }
.open-chat { margin-left: auto; gap: 5px; }
.open-chat:hover, .copy-bot:hover, .cancel-pair:hover, .unlink:hover { text-decoration: underline; }
.pair > .generate { margin-top: 19px; }
.pending-panel { background: var(--v-soft); border-radius: var(--v-radius); padding: 16px; margin-top: 16px; }
.pair-progress { justify-content: space-between; font-weight: 650; color: var(--v-focus); font-size: 13px; }
.pair-progress time { font-variant-numeric: tabular-nums; }
.instruction { display: block; margin-top: 12px; font-size: clamp(14px, 1.25vw, 18px); font-weight: 700; user-select: all; overflow-wrap: anywhere; }
.pair .privacy { margin-bottom: 0; }
.cancel-pair { margin-top: 14px; }
.alternative:has(summary) { margin-top: 18px; border-top: 1px solid var(--v-line); padding-top: 16px; }
.alternative summary { cursor: pointer; font-weight: 650; font-size: 14px; }
.club .feedback, .club .preserved { color: var(--v-focus); font-weight: 600; }
.club-drift .pending-panel { border-radius: 4px; }
.commands dl { display: grid; gap: 12px; margin-top: 20px; }
.commands dl > div { display: grid; grid-template-columns: 116px 1fr; align-items: center; gap: 16px; }
.commands button { display: flex; align-items: center; justify-content: space-between; width: 100%; padding: 8px 13px; border-radius: 8px; font-weight: 650; font-size: 14px; background: color-mix(in srgb, var(--v-soft) 56%, var(--v-panel)); }
.commands dd a { display: inline-block; margin-inline-start: 6px; font-weight: 600; color: var(--v-focus); }
.commands dd a:hover { text-decoration: underline; }
.commands button svg { color: var(--v-focus); }
.commands button:hover { background: var(--v-soft); }
.club-drift .commands button { border-radius: 4px; box-shadow: 0 2px 0 var(--v-line); }
@media (max-width: 1100px) {
  .club-grid { grid-template-columns: 1fr; }
}
@media (max-width: 560px) {
  .club-grid { gap: 14px; }
  .fields { grid-template-columns: 1fr; }
  .binding :is(.btn-primary, .btn-secondary) { width: 100%; }
  .pending-panel { padding: 12px; }
  .actions { justify-content: center; }
  .open-chat { margin-left: 0; }
  .club h3 { font-size: 17px; }
  .commands dl > div { grid-template-columns: 94px 1fr; gap: 10px; }
  .commands button { font-size: 13px; padding-inline: 9px; }
  .commands dd { font-size: 13px; }
}
</style>
