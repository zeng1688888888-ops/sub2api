<template>
  <AppLayout>
    <div class="checkin" :class="`checkin-${skin}`" :aria-busy="busy">
      <div v-if="!data" class="card retry" role="status">
        {{ t(loading ? 'common.loading' : 'checkin.loadError') }}
        <button v-if="!loading" type="button" class="btn btn-secondary" @click="load()">{{ t('common.refresh') }}</button>
      </div>
      <template v-else>
        <section class="hero" :class="{ closed: !data.rules.enabled, english: locale !== 'zh' }" :aria-label="t('nav.checkin')">
          <div class="hero-copy">
            <div class="ticket"><span><Icon name="bolt" size="sm" />{{ t('nav.checkin') }}</span></div>
            <h2 v-if="!data.rules.enabled" role="status">{{ t('checkin.disabled') }}</h2>
            <h2 v-else class="spin-title">
              {{ t('checkin.wheelLead') }}<em>{{ t('checkin.wheelEnd') }}</em>
              <svg viewBox="0 0 45 50" aria-hidden="true">
                <path d="M25 2Q27 17 43 20Q27 22 25 39Q23 22 7 20Q23 17 25 2Z" fill="#ffdf48" stroke="#211926" stroke-width="3" />
                <path d="M10 28Q11 36 20 38Q11 39 10 49Q9 39 0 38Q9 36 10 28Z" fill="#fff" />
              </svg>
            </h2>
            <p class="spin-summary" role="status">
              <template v-if="!data.rules.enabled">{{ t('checkin.disabledHint') }}</template>
              <template v-else-if="todayEntry && todayEntry.source !== 'legacy'">
                {{ t('checkin.earned', { amount: earned(todayEntry) }) }}
                <small v-if="todayEntry.limited">{{ t('checkin.limited') }}</small>
              </template>
              <template v-else-if="data.checked_today">{{ t('checkin.claimed') }}</template>
              <template v-else-if="rechargeLocked">
                {{ t('checkin.rechargeRule', { amount: rewardAmount(data.rules.min_recharge_cents) }) }}
                <small>{{ t('checkin.rechargeGap', { amount: rewardAmount(data.recharge_shortfall_cents) }) }}</small>
              </template>
              <template v-else>{{ t(fixed ? 'checkin.fixedSpin' : 'checkin.spin') }} <b>{{ dailyReward }}</b></template>
            </p>
            <div class="spin-actions">
              <button v-if="data.rules.enabled && !rechargeLocked" type="button" class="spin-btn claim" :disabled="data.checked_today || busy" @click="claim">
                <Icon :name="data.checked_today ? 'checkCircle' : 'bolt'" />
                {{ t(saving ? 'checkin.spinning' : data.checked_today ? 'checkin.claimed' : 'checkin.claim') }}
                <Icon v-if="!data.checked_today" name="arrowRight" :stroke-width="2.6" />
              </button>
              <button v-else type="button" class="spin-btn" :disabled="busy" @click="load(selectedMonth)">
                <Icon name="refresh" size="sm" :class="{ 'animate-spin': loading }" />{{ t(rechargeLocked ? 'checkin.refreshEligibility' : 'common.refresh') }}
              </button>
              <button v-if="data.rules.enabled && receipt?.date === data.today && receipt.total_reward_cents" type="button" class="rules-btn" @click="dialog = 'reward'">
                <Icon name="gift" size="sm" />{{ t('checkin.breakdown') }}
              </button>
              <button v-else-if="data.rules.enabled" type="button" class="rules-btn" :disabled="saving" @click="dialog = 'rules'">
                <Icon name="questionCircle" size="sm" />{{ t('checkin.rules') }}
              </button>
            </div>
            <p class="spin-note"><Icon name="clock" size="sm" />{{ t('checkin.resetTime') }}<span v-if="qqEnabled"> · {{ t('checkin.shared') }}</span></p>
          </div>
          <CheckinWheel v-if="data.rules.enabled" ref="wheel" class="spin-scene"
            :min="data.rules.min_cents" :max="data.rules.max_cents" :entry="todayEntry"
            :checked="data.checked_today" :locked="rechargeLocked" :disabled="busy" @claim="claim" />
          <img v-else :src="skin === 'drift' ? art.gift : reward4" class="closed-gift" alt="" />
        </section>
        <p v-if="failed" class="retry" role="alert">
          {{ t('checkin.loadError') }}
          <button type="button" class="underline" :disabled="busy" @click="load(selectedMonth)">{{ t('common.refresh') }}</button>
        </p>
        <div class="checkin-panels">
          <section class="card streak-panel">
            <div class="row">
              <h3><img :src="fire" alt="" />{{ t('checkin.extra') }}</h3>
              <p>{{ t('checkin.streak') }} <strong class="streak-days">{{ t('checkin.days', { count: data.streak }) }}</strong></p>
            </div>
            <ol v-if="data.rules.milestones.length">
              <li v-for="(item, index) in data.rules.milestones" :key="item.days"
                :class="{ reached: item.days <= data.streak, upcoming: item === next }">
                <div class="prize-art">
                  <img :src="gifts[Math.min(index, gifts.length - 1)]" alt="" />
                  <span v-if="item === next && data.rules.enabled && !rechargeLocked && !data.checked_today && item.days === data.streak + 1">{{ t('checkin.ready') }}</span>
                </div>
                <div class="checkpoint"><Icon :name="item.days <= data.streak ? 'check' : item === next ? 'bolt' : 'lock'" size="xs" :stroke-width="2.5" /></div>
                <span>{{ t('checkin.day', { count: item.days }) }}</span>
                <strong>+{{ rewardAmount(item.cents) }}</strong>
              </li>
            </ol>
            <p v-else class="no-tiers">{{ t('checkin.reset') }}</p>
            <div class="row stats">
              <p>{{ t('checkin.total') }} <strong>{{ rewardAmount(data.total_cents) }}</strong></p>
              <button type="button" aria-haspopup="dialog" :disabled="saving" @click="dialog = 'history'">{{ t('checkin.history') }}<Icon name="chevronRight" size="sm" /></button>
            </div>
          </section>
          <section class="card calendar">
            <div class="row">
              <h3><img :src="calIcon" alt="" />{{ t('checkin.calendar') }}</h3>
              <div class="months">
                <button type="button" :aria-label="t('checkin.previousMonth')" :disabled="busy || data.month <= '0001-01'" @click="changeMonth(-1)"><Icon name="chevronLeft" size="sm" /></button>
                <strong>{{ data.month }}</strong>
                <button type="button" :aria-label="t('checkin.nextMonth')" :disabled="busy || currentMonth" @click="changeMonth(1)"><Icon name="chevronRight" size="sm" /></button>
              </div>
            </div>
            <div class="grid-days">
              <span v-for="weekday in t('checkin.weekdays').split(' ')" :key="weekday" class="weekday">{{ weekday }}</span>
              <span v-for="n in month.blanks" :key="`pad-${n}`" />
              <div v-for="cell in cells" :key="cell.date" class="day" :class="{ signed: cell.entry, today: cell.date === data.today, future: cell.date > data.today }"
                :aria-current="cell.date === data.today ? 'date' : undefined">
                <time :datetime="cell.date">{{ cell.number }}</time>
                <small v-if="cell.entry" class="sr-only">{{ cell.entry.source === 'legacy' ? '✓' : earned(cell.entry) }}</small>
                <Icon v-if="cell.entry" name="check" size="xs" :stroke-width="3" />
              </div>
            </div>
            <div class="row foot">
              <p>{{ t('checkin.monthTotal', { count: data.entries.length, amount: rewardAmount(monthTotal) }) }}</p>
              <button v-if="!currentMonth" type="button" :disabled="busy" @click="load()">{{ t('checkin.thisMonth') }}</button>
            </div>
          </section>
        </div>
        <section class="card history">
          <div class="row">
            <h3><Icon name="clock" />{{ t('checkin.history') }} · {{ data.month }}</h3>
            <button type="button" :disabled="busy" @click="load(selectedMonth)">
              <Icon name="refresh" size="sm" :class="{ 'animate-spin': loading }" />{{ t('common.refresh') }}
            </button>
          </div>
          <p v-if="qqEnabled" class="qq">{{ t('checkin.shared') }} <RouterLink to="/qq-binding">{{ t('nav.qqBinding') }}</RouterLink></p>
          <CheckinLedger :entries="data.entries" />
        </section>
        <BaseDialog :show="dialog === 'history'" :title="`${t('checkin.history')} · ${data.month}`" :close-label="t('common.close')" width="wide" trap-focus close-on-click-outside @close="dialog = null">
          <div class="history-popup" :aria-busy="busy">
            <div class="row">
              <p role="status">{{ t('checkin.monthTotal', { count: data.entries.length, amount: rewardAmount(monthTotal) }) }}</p>
              <div class="months">
                <button type="button" class="btn btn-secondary btn-sm" :disabled="busy || data.month <= '0001-01'" @click="changeMonth(-1)">{{ t('checkin.previousMonth') }}</button>
                <button type="button" class="btn btn-secondary btn-sm" :disabled="busy || currentMonth" @click="changeMonth(1)">{{ t('checkin.nextMonth') }}</button>
                <button v-if="!currentMonth" type="button" class="btn btn-secondary btn-sm" :disabled="busy" @click="load()">{{ t('checkin.thisMonth') }}</button>
              </div>
            </div>
            <p v-if="failed" role="alert">{{ t('checkin.loadError') }} <button type="button" class="underline" :disabled="busy" @click="load(selectedMonth)">{{ t('common.refresh') }}</button></p>
            <CheckinLedger :entries="data.entries" />
          </div>
        </BaseDialog>
        <BaseDialog :show="dialog === 'rules'" :title="t('checkin.rules')" :close-label="t('common.close')" width="narrow" trap-focus close-on-click-outside @close="dialog = null">
          <div class="checkin-rules">
            <p v-if="data.rules.min_recharge_cents">{{ t('checkin.rechargeRule', { amount: rewardAmount(data.rules.min_recharge_cents) }) }}</p>
            <p>{{ t(fixed ? 'checkin.fixed' : 'checkin.reward', { amount: dailyReward, min: rewardAmount(data.rules.min_cents), max: rewardAmount(data.rules.max_cents) }) }}</p>
            <p v-if="!fixed">{{ t('checkin.equalDraw', { count: data.rules.max_cents - data.rules.min_cents + 1 }) }}</p>
            <p v-if="data.rules.max_cents - data.rules.min_cents >= 10">{{ t('checkin.grouped') }}</p>
            <p v-if="next">{{ t('checkin.next', { days: next.days - data.streak, amount: rewardAmount(next.cents) }) }}</p>
            <p v-if="data.rules.milestones.length">{{ t('checkin.bonusHint') }}</p>
            <p v-if="data.rules.monthly_cap_cents">{{ t('checkin.cap', { amount: rewardAmount(data.rules.monthly_cap_cents) }) }}</p>
            <p>{{ t('checkin.reset') }} <template v-if="qqEnabled">{{ t('checkin.shared') }}</template></p>
          </div>
        </BaseDialog>
        <BaseDialog :show="dialog === 'reward'" :title="t('checkin.success')" :close-label="t('common.close')" width="narrow" trap-focus close-on-click-outside @close="dialog = null">
          <div v-if="receipt" class="checkin-result">
            <img :src="receipt.bonus_cents ? reward4 : reward2" alt="" />
            <strong>+{{ rewardAmount(receipt.total_reward_cents) }}</strong>
            <p>{{ t('checkin.base') }} {{ rewardAmount(receipt.base_cents) }}
              <template v-if="receipt.bonus_cents"> + {{ t('checkin.bonus') }} {{ rewardAmount(receipt.bonus_cents) }}</template>
            </p>
            <p v-if="receipt.limited">{{ t('checkin.limited') }}</p>
            <button type="button" class="btn btn-primary" @click="dialog = null">{{ t('common.confirm') }}</button>
          </div>
        </BaseDialog>
      </template>
    </div>
  </AppLayout>
</template>

<script setup lang="ts">
import { computed, onMounted, onUnmounted, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import { claimToday, getCalendar, type CheckinCalendar, type CheckinReceipt } from '@/api/checkin'
import calIcon from '@/assets/velora/checkin/cal.svg'
import fire from '@/assets/velora/checkin/fire.svg'
import reward1 from '@/assets/velora/checkin/reward-1.svg'
import reward2 from '@/assets/velora/checkin/reward-2.svg'
import reward3 from '@/assets/velora/checkin/reward-3.svg'
import reward4 from '@/assets/velora/checkin/reward-4.svg'
import BaseDialog from '@/components/common/BaseDialog.vue'
import CheckinLedger from '@/components/common/CheckinLedger.vue'
import Icon from '@/components/icons/Icon.vue'
import AppLayout from '@/components/layout/AppLayout.vue'
import CheckinWheel from '@/components/user/CheckinWheel.vue'
import { art } from '@/components/user/drift/pixelArt'
import { skin } from '@/composables/appearance'
import { useAppStore } from '@/stores/app'
import { useAuthStore } from '@/stores/auth'
import { extractApiErrorCode } from '@/utils/apiError'
import { calendarMonth, earned, rewardAmount } from '@/utils/checkin'

const { t, locale } = useI18n()
const gifts = [reward1, reward2, reward3, reward4]
const wheel = ref<InstanceType<typeof CheckinWheel>>()
const dialog = ref<'reward' | 'rules' | 'history' | null>(null)
const receipt = ref<CheckinReceipt>()
const app = useAppStore()
const auth = useAuthStore()
const qqEnabled = computed(() => app.cachedPublicSettings?.qq_club_enabled)
const data = ref<CheckinCalendar>()
const saving = ref(false)
const loading = ref(false)
const failed = ref(false)
const busy = computed(() => loading.value || saving.value)
const rechargeLocked = computed(() => !!data.value?.rules.enabled && !data.value.checked_today && data.value.recharge_shortfall_cents > 0)
const currentMonth = computed(() => data.value?.month === data.value?.today.slice(0, 7))
const selectedMonth = computed(() => currentMonth.value ? undefined : data.value?.month)
const month = computed(() => calendarMonth(data.value!.month))
const todayEntry = computed(() => data.value?.entries.find(e => e.date === data.value?.today)
  ?? (receipt.value?.date === data.value?.today ? receipt.value : undefined))
const monthTotal = computed(() => data.value?.entries.reduce((sum, e) => sum + e.base_cents + e.bonus_cents, 0) ?? 0)
const next = computed(() => data.value?.rules.milestones.find(m => m.days > data.value!.streak))
const fixed = computed(() => data.value?.rules.min_cents === data.value?.rules.max_cents)
const dailyReward = computed(() => {
  const { min_cents: min, max_cents: max } = data.value!.rules
  return fixed.value ? rewardAmount(min) : `${rewardAmount(min)} ～ ${rewardAmount(max)}`
})
const cells = computed(() => {
  const byDate = new Map(data.value!.entries.map(entry => [entry.date, entry]))
  return Array.from({ length: month.value.days }, (_, i) => {
    const date = `${month.value.label}-${String(i + 1).padStart(2, '0')}`
    return { number: i + 1, date, entry: byDate.get(date) }
  })
})

let timer: ReturnType<typeof setInterval>
let disposed = false
async function load(target?: string) {
  if (loading.value || disposed) return
  loading.value = true
  try {
    const fresh = await getCalendar(target)
    if (disposed) return
    if (data.value ? data.value.total_cents !== fresh.total_cents : fresh.checked_today) void auth.refreshUser().catch(() => undefined)
    data.value = fresh
    failed.value = false
  } catch {
    failed.value = true
  } finally {
    loading.value = false
  }
}
function changeMonth(offset: number) {
  if (data.value && !busy.value) void load(calendarMonth(data.value.month, offset).label)
}
async function claim() {
  if (!data.value?.rules.enabled || data.value.checked_today || rechargeLocked.value || busy.value) return
  saving.value = true
  try {
    const result = await claimToday()
    if (disposed) return
    if (!result.already_checked_in && !result.limited) await wheel.value?.spin(result)
    if (disposed) return
    data.value.checked_today = true
    data.value.streak = result.streak
    if (result.already_checked_in) app.showInfo(t('checkin.claimed'))
    else {
      receipt.value = result
      if (result.total_reward_cents) dialog.value = 'reward'
      else app.showInfo(t('checkin.limited'))
    }
  } catch (error) {
    if (disposed) return
    const reason = extractApiErrorCode(error)
    if (reason === 'CHECKIN_DISABLED') {
      data.value.rules.enabled = false
      app.showInfo(t('checkin.disabled'))
    } else if (reason === 'CHECKIN_RECHARGE_REQUIRED') {
      app.showInfo(t('checkin.rechargeRequired'))
    } else app.showError(t('checkin.claimError'))
  } finally {
    await load()
    saving.value = false
  }
}
function refresh() {
  if (!busy.value && !document.hidden) void load(selectedMonth.value)
}
onMounted(() => {
  void load()
  timer = setInterval(refresh, 30000)
  document.addEventListener('visibilitychange', refresh)
})
onUnmounted(() => {
  disposed = true
  clearInterval(timer)
  document.removeEventListener('visibilitychange', refresh)
})
</script>

<style scoped>
.checkin {
  --quiet: var(--px-muted, color-mix(in srgb, var(--v-ink) 69%, var(--v-panel)));
  --line: var(--px-rule, color-mix(in srgb, var(--v-ink) 12%, var(--v-panel)));
  --night: #21192a; --lime: #d6ff36;
  container: checkin / inline-size;
  display: grid; grid-template-columns: minmax(0, 1fr); gap: clamp(16px, 1.6vw, 24px);
  margin: auto; width: 100%; max-width: 1280px; color: var(--v-ink); font-variant-numeric: tabular-nums;
}
.checkin-classic { max-width: 1120px; }
.checkin .card { min-width: 0; padding: clamp(15px, 2cqw, 26px) clamp(14px, 2.25cqw, 29px); }
.checkin-bolt .card { border-radius: 18px; border-width: 2px; }
.checkin h3, .checkin button, .months, .row, .retry, .spin-actions, .spin-note, .ticket, .ticket span { display: flex; align-items: center; gap: 8px; }
.row { justify-content: space-between; flex-wrap: wrap; }
.checkin h3 { font-size: clamp(16px, 1.78cqw, 23px); line-height: 1.4; font-weight: 800; }
h3 img { width: 1.32em; height: 1.36em; }
.checkin button:disabled { cursor: default; }
.checkin button:not(.spin-btn):disabled { opacity: .45; }
.retry { justify-content: center; flex-wrap: wrap; }
.hero {
  position: relative; isolation: isolate; overflow: hidden; min-height: max(272px, 33.1cqw);
  display: flex; align-items: center; color: #fffcf5; border-radius: 18px; border: 2px solid var(--night);
  box-shadow: var(--v-shadow); font-family: 'Noto Sans SC', 'PingFang SC', 'Microsoft YaHei', sans-serif;
  background: radial-gradient(ellipse at 72% 65%, #bba0ff, transparent 45%), linear-gradient(115deg,#6534d2,#7542ea 43%,#ae87fc);
}
.checkin-classic .hero { background: linear-gradient(115deg, #095755, #146667 45%, #42b29d); border-color: transparent; }
.checkin-drift .hero { border-radius: var(--v-radius); background: linear-gradient(115deg, #302561, #684bba 50%, #b388f8); }
.hero::before, .hero::after { content: ''; position: absolute; inset: 0; pointer-events: none; z-index: -1; }
.hero::before { background: repeating-conic-gradient(from 3deg at 66% 52%, #fefaff, transparent 8deg 18deg); opacity: .28; mask-image: linear-gradient(95deg, transparent 9%, #0003 27%, black 66%); }
.hero::after { background: radial-gradient(circle, #fff8 1.2px, transparent 1.6px) 0 0 / 8px 8px; opacity: .32; mask-image: radial-gradient(ellipse at 66% 40%, black 8%, transparent 60%); }
.hero-copy { position: relative; width: 42%; margin-left: 5.2%; padding-block: 17px; z-index: 1; }
.ticket { font-size: clamp(12px,1.26cqw,16px); font-weight: 850; color: var(--lime); letter-spacing: .16em; transform: skewX(-10deg); gap: 4px; }
.ticket span { background: var(--night); padding: .17em .54em; border-radius: 5px 0 0 5px; gap: .3em; }
.ticket svg, .claim:not(:disabled) svg:first-child { fill: currentColor; }
.ticket::after { content: ''; width: 4.6em; height: 1.6em; background: repeating-conic-gradient(#fff 0 25%,transparent 0 50%) 0 0/1.6em 1.6em; clip-path: polygon(0 0,100% 0,85% 100%,0 100%); }
.spin-title {
  font-size: 6.35cqw; line-height: 1.21; letter-spacing: .035em; font-weight: 1000; position: relative;
  width: fit-content; transform: skew(-9deg) rotate(-3deg); margin: .08em 0 .155em -.03em;
  -webkit-text-stroke: .078em var(--night); paint-order: stroke fill; filter: drop-shadow(.05em .058em 0 var(--night)); white-space: nowrap;
}
.spin-title em { color: var(--lime); font-style: normal; }
.spin-title svg { width: .63em; position: absolute; left: 101%; top: -.05em; }
.english .spin-title { font-size: 5.1cqw; letter-spacing: -.024em; }
.hero .spin-summary { font-size: clamp(14px, 1.65cqw, 21px); line-height: 1.4; margin: .45em 0 1.35em; font-weight: 560; }
.spin-summary b { display: inline-block; color: #ffef85; font: 900 1.15em/1.35 Arial,sans-serif; white-space: nowrap; }
.spin-summary small { display: block; margin-top: 4px; }
.spin-actions { gap: clamp(14px, 2cqw, 26px); flex-wrap: wrap; }
.checkin .spin-btn {
  min-height: clamp(45px,5.25cqw,67px); min-width: clamp(145px,18.5cqw,240px); justify-content: center;
  font-size: clamp(17px,1.84cqw,24px); font-weight: 850; background: var(--lime); color: var(--night); padding: .55em .95em;
  border: 2.5px solid var(--night); border-radius: .65em; box-shadow: 3px 5px 0 var(--night), inset 0 3px 0 #ffffff70;
  transition: transform .18s ease, box-shadow .18s ease; line-height: 1.32;
}
.spin-btn svg { width: 1.1em; height: 1.1em; }
.spin-btn svg + svg { margin-left: .45em; }
.spin-btn:enabled:hover { transform: translateY(-2px); box-shadow: 3px 7px 0 var(--night); }
.spin-btn:enabled:active { transform: translate(2px, 3px); box-shadow: 1px 2px 0 var(--night); }
.spin-btn:disabled { background: #ede2ff; }
.checkin .rules-btn { gap: 5px; font-weight: 600; padding: 9px 0; font-size: clamp(12px, 1.28cqw, 16px); }
.rules-btn:hover, .stats button:hover, .qq a { text-decoration: underline; text-underline-offset: 3px; }
.hero .spin-note { display: block; line-height: 1.5; color: #faf6ff; font-size: clamp(11px, 1.12cqw, 14px); margin-top: max(16px, 1.8cqw); }
.spin-note svg { display: inline; vertical-align: -.17em; width: 1.15em; height: 1.15em; margin-right: .42em; }
.hero .spin-scene { position: absolute; right: 0; top: 50%; transform: translateY(-50%); width: 60%; }
.hero.closed { min-height: 230px; padding-block: 1.5cqw; }
.closed h2 { font-size: clamp(22px, 3cqw, 40px); font-weight: 850; margin-top: 14px; }
.closed-gift { width: 20%; margin: 0 12% 0 auto; transform: rotate(6deg); }
.checkin-drift .closed-gift { image-rendering: pixelated; }
.checkin-panels { display: grid; grid-template-columns: minmax(0,1.29fr) minmax(0,1fr); gap: clamp(14px,1.8cqw,23px); }
.checkin-panels .card { display: flex; flex-direction: column; padding-bottom: 0; min-height: clamp(255px,26.5cqw,345px); }
.checkin-panels p, .history p, .retry { color: var(--quiet); font-size: clamp(12px,1.25cqw,16px); line-height: 1.5; }
.streak-days, .stats button, .foot button, .history button, .qq a, .upcoming strong { color: var(--v-focus); }
.streak-days { font-weight: 800; font-size: 1.25em; margin-left: .25em; }
.streak-panel ol { display: flex; flex: 1; align-items: center; overflow-x: auto; padding: 17px 0 12px; }
.streak-panel li { flex: 1 0 24%; min-width: max-content; display: grid; justify-items: center; gap: clamp(4px,.48cqw,6px); padding-top: 10px; line-height: 1.38; }
.streak-panel li > span { color: var(--quiet); font-size: clamp(12px, 1.17cqw, 15px); }
.streak-panel li strong { font: 900 clamp(15px,1.74cqw,23px)/1.15 Arial, sans-serif; letter-spacing: -.025em; padding-inline: 5px; }
.prize-art { width: clamp(60px,8.1cqw,103px); position: relative; }
.prize-art img { width: 100%; }
.prize-art span { position: absolute; right: -11%; top: -13%; white-space: nowrap; font-size: clamp(10px,.94cqw,12px); padding: 1px .55em; background: var(--lime); color: var(--night); border-radius: 6px; transform: rotate(5deg); border: 1.5px solid var(--night); font-weight: 800; box-shadow: 1px 1.5px 0 var(--night); }
.checkpoint { width: 100%; display: grid; place-items: center; position: relative; margin-bottom: 4px; }
.checkpoint::before { content: ''; position: absolute; left: 0; right: 0; height: 5px; background: var(--line); }
li:first-child .checkpoint::before { left: 50%; }
li:last-child .checkpoint::before { right: 50%; }
.reached .checkpoint::before { background: #b393fb; }
.upcoming .checkpoint::before { background: linear-gradient(90deg, #b393fb 0 25%, var(--line) 25%); }
li:first-child .checkpoint::before { background: var(--line); }
li.reached:first-child .checkpoint::before { background: #b393fb; }
.checkpoint svg { box-sizing: content-box; border-radius: 50%; padding: 4px; z-index: 1; background: var(--line); color: var(--quiet); }
.reached .checkpoint svg, .upcoming .checkpoint svg { background: #8150ed; color: #fff; }
.upcoming .checkpoint svg { fill: var(--lime); stroke: var(--lime); box-shadow: 0 0 0 4px #8650f63b; }
.streak-panel li.upcoming > span { color: var(--v-focus); font-weight: 700; }
.streak-panel .no-tiers { flex: 1; display: grid; place-items: center; }
.stats, .foot { border-top: 1px solid var(--line); padding: clamp(11px,1.25cqw,17px) 0; }
.stats strong { color: var(--v-ink); font: 900 1.3em/1.15 Arial,sans-serif; margin-left: .25em; }
.stats button, .foot button, .history button { font-weight: 630; font-size: clamp(12px,1.22cqw,16px); }
.months { gap: 3px; font-size: clamp(13px,1.25cqw,16px); }
.months button { padding: 6px; border-radius: 50%; }
.months button:enabled:hover { background: var(--v-soft); }
.grid-days { display: grid; flex: 1; grid-template-columns: repeat(7,minmax(0,1fr)); grid-auto-rows: minmax(32px,1fr); align-items: center; justify-items: center; padding: 1cqw 0; }
.weekday { font-size: clamp(12px,1.17cqw,15px); color: var(--quiet); }
.day { display: flex; flex-direction: column; align-items: center; justify-content: center; width: clamp(25px,2.62cqw,33px); aspect-ratio: 1; font: 650 clamp(13px,1.27cqw,16px)/1 Arial,sans-serif; border-radius: 50%; }
.day.future { opacity: .45; }
.day.signed { background: var(--v-soft); color: var(--v-focus); }
.day.today { background: var(--lime); color: var(--night); box-shadow: 0 0 0 1.6px var(--night),1px 1.5px 0 1.6px var(--night); }
.day svg { height: .65em; }
.history-popup { color: var(--v-ink); font-size: 14px; }
.history-popup .months { display: flex; flex-wrap: wrap; gap: 6px; }
.history-popup .months button { padding: 7px 10px; border-radius: 8px; }
.history-popup [role="alert"] { color: #dc2626; margin-top: 12px; }
.history .qq { margin-top: 10px; font-size: 14px; }
.checkin-rules, .checkin-result { display: grid; gap: 12px; font-size: 14px; line-height: 1.6; color: var(--v-ink); }
.checkin-result { justify-items: center; text-align: center; }
.checkin-result img { width: 105px; animation: prize-in .35s ease-out; }
.checkin-result strong { font: 900 44px/1.15 Arial, sans-serif; color: var(--v-focus); }
.checkin-result button { width: 100%; margin-top: 8px; }
@keyframes prize-in { from { transform: scale(.55) rotate(-15deg); } }
@media (prefers-reduced-motion: reduce) { .checkin-result img { animation: none; } }
@container checkin (max-width: 850px) {
  .hero-copy { margin-left: 3.7%; }
  .checkin .spin-btn { padding-inline: .65em; gap: 5px; }
  .spin-btn svg + svg { margin-left: .12em; }
  .checkin-panels { grid-template-columns: minmax(0,1.17fr) minmax(0,1fr); }
  .checkin .rules-btn { gap: 2px; }
  .english .spin-actions { gap: 8px; }
  .english .spin-btn { font-size: 15px; }
  .english .spin-btn svg + svg { display: none; }
}
@container checkin (max-width: 660px) {
  .hero { display: grid; grid-template-columns: minmax(0,1fr); justify-items: center; gap: 12px; padding: 22px 10px 16px; text-align: center; }
  .hero::before { background: repeating-conic-gradient(from 3deg at 48% 49%,#fff 0deg, transparent 8deg 19deg); mask-image: none; opacity: .21; }
  .hero-copy { display: contents; }
  .ticket { display: none; }
  .spin-title { font-size: clamp(31px,10cqw,48px); margin: 0; }
  .english .spin-title { font-size: clamp(28px,8.3cqw,44px); }
  .hero .spin-summary { grid-row: 2; font-size: clamp(13px,3.8cqw,17px); margin: 0; }
  .hero .spin-scene { grid-row: 3; position: relative; width: 103cqw; max-width: none; left: 2cqw; transform: none; top: auto; }
  .spin-actions { grid-row: 4; gap: 12px; justify-content: center; }
  .hero .spin-note { grid-row: 5; font-size: clamp(11px,3cqw,13px); margin-top: 6px; }
  .hero.closed { padding: 20px; }
  .closed h2 { margin-top: 0; }
  .closed-gift { grid-row: 3; width: 78px; margin: 0; }
  .checkin-panels { grid-template-columns: minmax(0,1fr); gap: 16px; }
  .checkin-panels .card { min-height: 0; }
  .streak-panel ol { padding: 22px 0 15px; }
  .prize-art { width: clamp(51px,17cqw,82px); }
  .streak-panel li { flex-basis: 25%; }
  .grid-days { grid-auto-rows: clamp(33px,9.5cqw,42px); font-size: 14px; }
  .day { width: clamp(26px,8cqw,32px); }
  .foot, .stats { padding: 6px 0; min-height: 48px; }
  .history button, .foot button, .stats button, .months button { min-height: 36px; }
  .streak-panel .no-tiers { padding: 30px 0; }
}
</style>
