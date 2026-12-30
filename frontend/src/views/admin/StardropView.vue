<template>
  <AppLayout>
    <main class="promotion" :aria-busy="loading || saving">
      <form v-if="kind === 'boxes' && form && saved" class="card config" @submit.prevent="save">
        <fieldset :disabled="saving || loadingRules">
          <div class="line">
            <h3><Icon name="gift" />{{ title(saved) }}<span class="badge" :class="{ active: saved.enabled }">{{ status(saved) }}</span></h3>
            <button v-if="saved.ended_at" type="button" class="btn btn-primary" data-test="new-period" :disabled="loading || !!supply?.pending || !supply" @click="showNext">{{ t('stardrop.newPeriod') }}</button>
            <button v-else-if="saved.started_at" type="button" class="btn btn-secondary btn-sm end-period" data-test="end-period" :disabled="loading" @click="dialog = 'end'">{{ t('stardrop.endPeriod') }}</button>
          </div>
          <p class="timeline">
            <span v-if="saved.started_at">{{ t('stardrop.startedAt') }} {{ stamp(saved.started_at) }}</span>
            <span v-if="saved.ended_at">{{ t('stardrop.endedAt') }} {{ stamp(saved.ended_at) }}</span>
            <span v-else-if="saved.paused_at">{{ t('stardrop.pausedAt') }} {{ stamp(saved.paused_at) }}</span>
            <span v-if="saved.period_id > 1">{{ t(saved.inherit ? 'stardrop.inherited' : 'stardrop.fresh') }}</span>
          </p>
          <button v-if="supply?.pending" type="button" class="warn pending" data-test="pending" :disabled="loading" @click="reviewPeriod(supply, true)">{{ t('stardrop.pendingBlock', { n: supply.pending }) }} →</button>
          <div v-if="saved.ended_at" class="ended">
            <b>{{ t('stardrop.closed') }}</b>
            <p>{{ t('stardrop.closedNote') }}</p>
          </div>
          <template v-else>
            <div class="switches">
              <label><Toggle v-model="form.enabled" :aria-label="t('stardrop.master')" />{{ t('stardrop.master') }}</label>
              <label><Toggle v-model="form.codes_enabled" name="codes_enabled" :aria-label="t('stardrop.codes')" />{{ t('stardrop.codes') }}</label>
              <label><Toggle v-model="form.admin_enabled" name="admin_enabled" :aria-label="t('stardrop.deposits')" />{{ t('stardrop.deposits') }}</label>
              <label class="campaign-name">{{ t('stardrop.periodName') }}<input v-model.trim="form.name" name="name" class="input" maxlength="40" :placeholder="t('stardrop.optional')" /></label>
            </div>
            <p>{{ t('stardrop.pauseHint') }}</p>
            <div class="fields">
              <label>{{ t('stardrop.step') }}<input v-model.number="form.step" name="threshold" class="input" type="number" min="0.01" max="10000000" step="0.01" required /></label>
              <label>{{ t('stardrop.low') }}<input v-model.number="form.low" name="low" class="input" type="number" min="0.01" max="10000" step="0.01" required /></label>
              <label>{{ t('stardrop.high') }}<input v-model.number="form.high" name="high" class="input" type="number" min="0.01" max="10000" step="0.01" required /></label>
              <label>{{ t('stardrop.userLimit') }}<input v-model.number="form.user_limit" name="user_limit" class="input" type="number" min="1" max="100" required /></label>
              <label>{{ t('stardrop.totalLimit') }}<input v-model.number="form.total_limit" name="total_limit" class="input" type="number" min="1" max="1000000" required /></label>
            </div>
            <p>{{ t('stardrop.terms') }}</p>
            <div class="line save">
              <span v-if="!rules" class="warn" role="alert">{{ t('stardrop.invalid') }}</span>
              <span v-else-if="supply" class="estimate">{{ t('stardrop.cost', { avg: mean, max: money(Math.max(0, rules.total_limit - supply.issued) * rules.max_cents) }) }}</span>
              <button class="btn btn-primary" type="submit" :disabled="!rules || saving || loading">{{ saveLabel }}</button>
            </div>
          </template>
        </fieldset>
        <aside v-if="supply">
          <img :src="star" alt="" />
          <span>{{ t('stardrop.issued') }}</span>
          <strong>{{ supply.issued }} <small>/ {{ saved.total_limit }}</small></strong>
          <span>{{ t('stardrop.periodPaid') }}</span><b>{{ money(supply.paid_cents) }}</b>
          <span>{{ t('stardrop.reserved') }}</span><b>{{ money(supply.reserved_cents) }}</b>
        </aside>
      </form>
      <div v-else-if="kind === 'boxes'" class="card line p-5"><p>{{ t(loadingRules ? 'common.loading' : 'stardrop.error') }}</p><button v-if="!loadingRules" class="btn btn-secondary" @click="getRules">{{ t('common.refresh') }}</button></div>
      <details v-if="kind === 'boxes' && periods.length" class="card period-list" :open="periods.length > 1">
        <summary>{{ t('stardrop.periodHistory') }} <span class="badge">{{ periods.length }}</span></summary>
        <p>{{ t('stardrop.periodNote') }}</p>
        <div class="table-wrap">
          <table>
            <thead><tr>
              <th>{{ t('stardrop.periodColumn') }}</th><th>{{ t('stardrop.periodDates') }}</th>
              <th>{{ t('stardrop.periodRules') }}</th><th>{{ t('stardrop.periodStock') }}</th>
              <th>{{ t('stardrop.periodPaid') }}</th><th>{{ t('stardrop.reserved') }}</th><th>{{ t('stardrop.boxes') }}</th>
            </tr></thead>
            <tbody>
              <tr v-for="p in periods" :key="p.period_id">
                <td><b>{{ title(p) }}</b><small>{{ status(p) }}<template v-if="p.period_id > 1"> · {{ t(p.inherit ? 'stardrop.inherited' : 'stardrop.fresh') }}</template></small></td>
                <td>{{ stamp(p.started_at) }}<small>{{ stamp(p.ended_at) }}</small></td>
                <td>{{ money(p.threshold_cents) }}/{{ t('stardrop.unit') }} · {{ t('stardrop.perPerson', { n: p.user_limit }) }}<small>{{ money(p.min_cents) }} – {{ money(p.max_cents) }}</small></td>
                <td :class="{ warn: p.supply_mismatch }">{{ p.issued }} / {{ p.total_limit }}<small>{{ t('stardrop.openCount', { n: p.opened }) }}</small></td>
                <td class="paid">{{ money(p.paid_cents) }}</td><td>{{ money(p.reserved_cents) }}</td>
                <td><button type="button" class="btn btn-secondary btn-sm" data-test="period-records" :disabled="loading || saving" @click="reviewPeriod(p)">{{ t('stardrop.viewRows') }}</button></td>
              </tr>
            </tbody>
          </table>
        </div>
      </details>
      <section ref="ledger" class="card ledger">
        <div class="line">
          <h3>{{ t('stardrop.history') }}</h3>
          <div class="tabs">
            <button v-for="tab in tabs" :key="tab" type="button" :aria-pressed="kind === tab" :disabled="loading || saving" @click="switchTab(tab)">{{ t(`stardrop.${tab}`) }}</button>
          </div>
        </div>
        <p>{{ t(kind === 'boxes' ? 'stardrop.auditNote' : 'stardrop.checkNote') }}</p>
        <form @submit.prevent="search">
          <fieldset class="filters" :disabled="loading || saving">
            <select v-if="kind === 'boxes'" v-model="draft.period_id" class="input" name="period_id" :aria-label="t('stardrop.periodColumn')">
              <option :value="undefined">{{ t('stardrop.allPeriods') }}</option>
              <option v-for="p in periods" :key="p.period_id" :value="p.period_id">{{ title(p) }}</option>
            </select>
            <input v-model="draft.start" class="input" type="date" name="start" :aria-label="t('stardrop.start')" :max="result?.today" />
            <input v-model="draft.end" class="input" type="date" name="end" :aria-label="t('stardrop.end')" :min="draft.start" :max="result?.today" />
            <input v-model.trim="draft.user" class="input" name="user" type="search" :placeholder="t('stardrop.user')" :aria-label="t('stardrop.user')" maxlength="255" />
            <input v-if="kind === 'boxes'" v-model.number="draft.id" class="input" type="number" min="1" :placeholder="t('stardrop.id')" :aria-label="t('stardrop.id')" />
            <select v-model="draft.source" class="input" :aria-label="t('stardrop.allSources')">
              <option value="">{{ t('stardrop.allSources') }}</option>
              <option v-for="v in sources" :key="v" :value="v">{{ t(`stardrop.source.${v}`) }}</option>
            </select>
            <select v-model="draft.state" class="input" :aria-label="t('stardrop.allStates')">
              <option value="">{{ t('stardrop.allStates') }}</option>
              <option v-for="v in states" :key="v" :value="v">{{ t(`stardrop.state.${v}`) }}</option>
            </select>
            <label><input v-model="draft.issues" type="checkbox" />{{ t('stardrop.onlyIssues') }}</label>
            <div class="flex gap-2">
              <button class="btn btn-primary" type="submit">{{ t('stardrop.search') }}</button>
              <button type="button" class="btn btn-secondary" @click="switchTab(kind)">{{ t('common.reset') }}</button>
            </div>
          </fieldset>
        </form>
        <div v-if="failed" role="alert" class="warn">{{ t('stardrop.error') }}</div>
        <p v-if="loading" role="status">{{ t('common.loading') }}</p>
        <template v-if="result">
          <div class="summary">
            <b>{{ t('stardrop.records', { n: result.total }) }}</b>
            <span>{{ t('stardrop.paid') }} <b>{{ money(result.cents) }}</b></span>
            <span :class="{ warn: result.issues > 0 }">{{ t('stardrop.issues') }} <b>{{ result.issues }}</b></span>
          </div>
          <p v-if="result.unverified">{{ t('stardrop.legacy', { n: result.unverified }) }}</p>
          <p v-if="result.supply_mismatch" class="warn" role="alert">{{ t('stardrop.supplyAlert') }}</p>
          <p v-if="result.spend_mismatch.length" class="warn" role="alert">{{ t('stardrop.spendAlert', { dates: result.spend_mismatch.join(', ') }) }}</p>
          <div class="table-wrap">
            <table>
              <thead><tr>
                <th>{{ t('stardrop.account') }}</th><th>{{ t('stardrop.credit') }}</th>
                <th v-if="kind === 'boxes'">{{ t('stardrop.progress') }}</th>
                <th v-if="kind === 'boxes'">{{ t('stardrop.time') }}</th>
                <th>{{ t('stardrop.receipt') }}</th><th>{{ t('stardrop.status') }}</th>
              </tr></thead>
              <tbody>
                <tr v-for="x in result.rows" :key="`${x.user_id}-${x.date}-${x.event_id}-${x.box_id}`">
                  <td><b>#{{ x.user_id }} {{ x.username }}</b><small>{{ x.email }}</small></td>
                  <td><span v-if="x.period_id" class="period-tag">{{ t('stardrop.period', { n: x.period_id }) }}</span>{{ t(`stardrop.source.${x.source}`) }} <template v-if="x.code_id">#{{ x.code_id }}</template>
                    <small v-if="x.event_id">{{ stamp(x.created_at) }} · E{{ x.event_id }}</small>
                    <small v-else>{{ x.date }} · {{ t('stardrop.streak', { n: x.streak }) }}</small>
                  </td>
                  <td v-if="kind === 'boxes'">
                    <b>+${{ Number(x.amount) }}</b><template v-if="x.count"> · × {{ x.count }}</template>
                    <small v-if="x.step_cents">${{ Number(x.prior) }} → ${{ Number(x.remainder) }} · {{ money(x.step_cents) }}/{{ t('stardrop.unit') }}</small>
                  </td>
                  <td v-if="kind === 'boxes'">{{ stamp(x.issued_at) }}<small>{{ stamp(x.opened_at) }}</small></td>
                  <td><template v-if="x.box_id">#{{ x.box_id }} · </template>{{ t(`stardrop.state.${x.state}`) }}<small v-if="x.cents">+{{ money(x.cents) }}</small></td>
                  <td>
                    <span v-if="x.issue" class="warn">{{ t(`stardrop.reason.${x.issue}`) }}</span>
                    <span v-else-if="x.state === 'unverified'">—</span>
                    <span v-else class="badge active">{{ t('stardrop.ok') }}</span>
                    <button v-if="x.issue === 'pending' && x.event_id" class="btn btn-secondary btn-sm block" :title="t('stardrop.retryHint')" :disabled="saving || loading" @click="retry(x.event_id)">{{ t('stardrop.retry') }}</button>
                  </td>
                </tr>
              </tbody>
            </table>
            <p v-if="!result.rows.length" class="empty">{{ t('stardrop.empty') }}</p>
          </div>
          <div class="line">
            <p>{{ t('stardrop.reviewNote') }}</p>
            <div class="flex items-center gap-2"><button class="btn btn-secondary btn-sm" :disabled="page < 2 || loading" @click="load(page - 1)">{{ t('stardrop.prev') }}</button>{{ page }}<button class="btn btn-secondary btn-sm" :disabled="page * 20 >= result.total || loading" @click="load(page + 1)">{{ t('stardrop.next') }}</button></div>
          </div>
        </template>
      </section>
    </main>
    <BaseDialog v-if="saved" :show="!!dialog" :title="t(dialog === 'end' ? 'stardrop.endPeriod' : 'stardrop.newPeriod')" width="narrow" @close="dialog = undefined">
      <div v-if="dialog === 'end'" class="period-dialog">
        <b>{{ title(saved) }}</b>
        <p>{{ t('stardrop.endConfirm') }}</p>
        <p class="warn">{{ t('stardrop.endWarning') }}</p>
      </div>
      <div v-else-if="dialog === 'next'" class="period-dialog">
        <label>{{ t('stardrop.periodName') }}<input v-model.trim="newName" name="next_name" class="input mt-2" maxlength="40" :placeholder="t('stardrop.period', { n: saved.period_id + 1 })" /></label>
        <p>{{ t('stardrop.newNote') }}</p>
        <label class="carry"><input v-model="inherit" type="checkbox" name="inherit" />{{ t('stardrop.carry') }}</label>
        <p :class="{ warn: !inherit }">{{ t(inherit ? 'stardrop.carryNote' : 'stardrop.resetWarning') }}</p>
      </div>
      <template #footer>
        <div class="flex justify-end gap-3">
          <button type="button" class="btn btn-secondary" @click="dialog = undefined">{{ t('common.cancel') }}</button>
          <button type="button" class="btn" :class="dialog === 'end' ? 'confirm-end' : 'btn-primary'" data-test="confirm-period" :disabled="saving || loading" @click="confirmPeriod">{{ t(dialog === 'end' ? 'stardrop.confirmEnd' : 'stardrop.createDraft') }}</button>
        </div>
      </template>
    </BaseDialog>
    <TotpStepUpDialog :controller="stepUp" />
  </AppLayout>
</template>

<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import { useRoute } from 'vue-router'
import AppLayout from '@/components/layout/AppLayout.vue'
import BaseDialog from '@/components/common/BaseDialog.vue'
import Toggle from '@/components/common/Toggle.vue'
import Icon from '@/components/icons/Icon.vue'
import TotpStepUpDialog from '@/components/auth/TotpStepUpDialog.vue'
import { useStepUp, isStepUpCancelled, isStepUpBlocked } from '@/composables/useStepUp'
import { useAppStore } from '@/stores/app'
import { report, settings, saveSettings, settle, endPeriod, nextPeriod, type StarPeriod, type StarRules, type StarReport, type StarFilter } from '@/api/stardrop'
import { rewardAmount as money } from '@/utils/checkin'
import star from '@/assets/velora/stardrop/star.webp'

const stepUp = useStepUp()
const { t } = useI18n()
const app = useAppStore()
const tabs = ['boxes', 'checkin'] as const
type Tab = StarFilter['kind']
const kind = ref<Tab>(useRoute().query.tab === 'checkin' ? 'checkin' : 'boxes')
const saved = ref<StarRules>()
const form = ref<ReturnType<typeof toForm>>()
const loadingRules = ref(false)
const loading = ref(false)
const saving = ref(false)
const failed = ref(false)
const result = ref<StarReport>()
const periods = computed(() => result.value?.periods ?? [])
const supply = computed(() => periods.value.find(p => p.period_id === saved.value?.period_id))
const ledger = ref<HTMLElement>()
const dialog = ref<'end' | 'next'>()
const newName = ref('')
const inherit = ref(true)
const title = (p: StarRules) => [t('stardrop.period', { n: p.period_id }), p.name].filter(Boolean).join(' · ')
const status = (p: StarRules) => t(`stardrop.${p.ended_at ? 'ended' : p.enabled ? 'on' : p.started_at ? 'off' : 'draft'}`)
const saveLabel = computed(() => {
  if (saving.value) return t('common.saving')
  if (form.value?.enabled === saved.value?.enabled) return t('common.save')
  if (!form.value?.enabled) return t('stardrop.savePause')
  return t(saved.value?.started_at ? 'stardrop.saveResume' : 'stardrop.saveStart')
})
const page = ref(1)
const draft = ref<StarFilter>(filters(kind.value))
const applied = ref<StarFilter>(filters(kind.value))
const sources = computed(() => kind.value === 'boxes' ? ['balance', 'admin_balance'] : ['web', 'qq'])
const states = computed(() => kind.value === 'boxes' ? ['progress', 'ready', 'opened', 'capped', 'pending'] : ['checked', 'limited', 'unverified'])
const clock = new Intl.DateTimeFormat('sv-SE', { timeZone: 'Asia/Shanghai', dateStyle: 'short', timeStyle: 'medium' })
const stamp = (s?: string) => s ? clock.format(new Date(s)) : '—'
function filters(tab: Tab): StarFilter { return { kind: tab, source: '', state: '', issues: false } }
function toForm(r: StarRules) { return { ...r, step: r.threshold_cents / 100, low: r.min_cents / 100, high: r.max_cents / 100 } }
function cents(n: number) { return Number.isFinite(n) && /^\d+(\.\d{1,2})?$/.test(String(n)) ? Math.round(n * 100) : 0 }
const rules = computed<StarRules | undefined>(() => {
  if (!form.value) return
  const { step, low, high, ...r } = form.value
  r.min_cents = cents(low)
  r.max_cents = cents(high)
  r.threshold_cents = cents(step)
  if (r.min_cents < 1 || r.max_cents < r.min_cents || r.max_cents > 1_000_000 || r.threshold_cents < 1 || r.threshold_cents > 1_000_000_000 ||
      !Number.isInteger(r.user_limit) || r.user_limit < 1 || r.user_limit > 100 || !Number.isInteger(r.total_limit) || r.total_limit < 1 || r.total_limit > 1_000_000 ||
      (r.enabled && !r.codes_enabled && !r.admin_enabled)) return
  return r
})
const mean = computed(() => {
  const sum = rules.value ? rules.value.min_cents + rules.value.max_cents : 0
  return `$${(sum / 200).toFixed(sum % 2 ? 3 : 2)}`
})
async function getRules() {
  loadingRules.value = true
  try { saved.value = await settings(); form.value = toForm(saved.value) }
  catch { app.showError(t('stardrop.error')) } finally { loadingRules.value = false }
}
function writeError(error: unknown) {
  if (isStepUpCancelled(error)) return
  const conflict = (error as { status?: number })?.status === 409
  app.showError(t(isStepUpBlocked(error) ? 'stepUp.notEnabled' : conflict ? 'stardrop.changed' : 'stardrop.failed'))
  if (conflict) { void getRules(); void load(1) }
}
async function save() {
  const next = rules.value
  if (!next || saved.value?.ended_at || saving.value || loading.value) return
  saving.value = true
  try {
    saved.value = await stepUp.run(() => saveSettings(next))
    form.value = toForm(saved.value)
    app.showSuccess(t('common.success'))
    await load(1)
  } catch (error) { writeError(error) } finally { saving.value = false }
}
function showNext() {
  newName.value = ''
  inherit.value = true
  dialog.value = 'next'
}
async function confirmPeriod() {
  if (saving.value || loading.value || !saved.value || !dialog.value) return
  const { period_id, version } = saved.value
  const action = dialog.value
  const name = newName.value
  const carry = inherit.value
  dialog.value = undefined
  saving.value = true
  try {
    saved.value = await stepUp.run(() => action === 'end'
      ? endPeriod(period_id, version)
      : nextPeriod(period_id, version, name, carry))
    form.value = toForm(saved.value)
    app.showSuccess(t(action === 'end' ? 'stardrop.ended' : 'stardrop.draftCreated'))
    applied.value = filters('boxes')
    draft.value = filters('boxes')
    await load(1)
  } catch (error) { writeError(error) } finally { saving.value = false }
}
function reviewPeriod(p: StarPeriod, pending = false) {
  if (loading.value || saving.value || !result.value) return
  // Filter on Beijing calendar labels. Keep the most recent 31 days of long
  // periods; pending receipts jump straight to the earliest unresolved day.
  const end = pending && p.first_pending ? p.first_pending : p.ended_at ? stamp(p.ended_at).slice(0, 10) : result.value.today
  const earliest = new Date(Date.parse(`${end}T00:00:00Z`) - 30 * 86400000).toISOString().slice(0, 10)
  const start = p.started_at ? stamp(p.started_at).slice(0, 10) : end
  draft.value = { ...filters('boxes'), period_id: p.period_id, start: pending ? end : start < earliest ? earliest : start, end, state: pending ? 'pending' : '' }
  search()
  ledger.value?.scrollIntoView?.({ block: 'start' })
}
async function retry(id: number) {
  if (saving.value || loading.value) return
  saving.value = true
  try {
    await stepUp.run(() => settle(id))
    app.showSuccess(t('common.success'))
    await load(1)
  } catch (error) { writeError(error) } finally { saving.value = false }
}
async function load(target: number) {
  if (loading.value) return
  loading.value = true
  failed.value = false
  try {
    const r = await report(applied.value, target)
    result.value = r
    page.value = target
    draft.value = { ...applied.value, start: r.start, end: r.end }
  } catch { result.value = undefined; failed.value = true } finally { loading.value = false }
}
function switchTab(tab: Tab) {
  if (loading.value || saving.value) return
  kind.value = tab
  result.value = undefined
  draft.value = filters(tab)
  applied.value = filters(tab)
  void load(1)
}
function search() {
  if (loading.value) return
  applied.value = { ...draft.value, id: draft.value.id || undefined }
  void load(1)
}
onMounted(() => { void getRules(); void load(1) })
</script>

<style scoped>
.promotion{display:grid;grid-template-columns:minmax(0,1fr);gap:20px;max-width:1520px;margin:auto;font-size:14px}
.config,.ledger,.period-list{padding:clamp(16px,2vw,26px)}.config{display:flex;gap:24px}.config fieldset{flex:1;min-width:0}
.line,.switches,.summary,.filters,.switches label,.filters label,h3{display:flex;align-items:center;flex-wrap:wrap;gap:10px}
.line{justify-content:space-between}h3{font-size:17px;font-weight:700}.badge{border-radius:20px;background:#9292a518;padding:4px 10px;font-size:12px;white-space:nowrap}
.active{color:#119873;background:#13b58b18}.switches{gap:16px 24px;margin:18px 0 6px}.switches label,.filters label{cursor:pointer;font-weight:600}
p,small{color:#87899f;font-size:12px;line-height:1.7}small{display:block}p{margin-top:6px}
.fields{display:grid;grid-template-columns:repeat(auto-fit,minmax(140px,1fr));gap:14px;margin:18px 0 9px}.fields label{font-size:13px;font-weight:600}.fields input{margin-top:7px}.save{margin-top:20px}.save button{margin-left:auto}
.estimate{color:#8660da;font-weight:600;font-size:13px}.warn{color:#d58521;font-weight:600}
aside{position:relative;overflow:hidden;min-width:185px;display:grid;align-content:center;gap:6px;background:radial-gradient(ellipse at 88% 12%,#8455e8,#453193 55%,#261a5a);border-radius:18px;padding:21px;color:#eae4ff;font-size:13px}
aside img{width:83px;filter:drop-shadow(0 0 18px #ffb64855);transform:rotate(9deg);margin-bottom:8px}aside strong{font-size:25px;color:white;margin-bottom:16px}aside small{display:inline;color:#cbc1eb;font-size:15px}aside b{color:#ffe790;font-size:20px}
.tabs{display:flex;border-radius:11px;background:#9184b51a;padding:4px}.tabs button{padding:7px 14px;font-size:13px;font-weight:600;border-radius:8px}.tabs [aria-pressed=true]{background:#7351cd;color:#fff}
.filters{margin:17px 0 12px}.filters .input{flex:1 1 145px;min-width:0}.filters [name=user]{flex-basis:190px}.filters .btn{white-space:nowrap}.filters label{font-size:13px}
.summary{gap:14px 24px;padding:14px 16px;background:#8776cb0d;border-radius:11px;font-size:13px}.summary b{font-variant-numeric:tabular-nums}
.table-wrap{overflow:auto;margin:14px 0}table{width:100%;text-align:left;white-space:nowrap;font-size:13px}th,td{padding:13px;border-bottom:1px solid #8c82a320}th{font-weight:600;color:#87899f}td:first-child{max-width:250px;white-space:normal;overflow-wrap:anywhere}td small{margin-top:4px}.empty{text-align:center;padding:34px 0}
.config h3{overflow-wrap:anywhere;min-width:0}.timeline{display:flex;flex-wrap:wrap;gap:4px 16px;font-variant-numeric:tabular-nums}
.campaign-name{flex:1 1 205px;max-width:320px;white-space:nowrap}.campaign-name input{min-width:0;flex:1;padding:7px 10px;font-size:13px}
.end-period{color:#cf5762}.confirm-end{background:#c73e50;color:white}.confirm-end:hover{background:#ad3042}
.ended,.carry{border-radius:12px;padding:16px;background:#9072d70f}.ended{margin-top:20px}.carry{display:flex;gap:10px;align-items:center;cursor:pointer}
.period-dialog{display:grid;gap:14px;font-size:14px;overflow-wrap:anywhere}.period-dialog p{font-size:13px;margin-top:0}.period-dialog label,.period-list summary{font-weight:600}
.period-list summary{cursor:pointer;font-size:16px}.period-list summary .badge{vertical-align:middle}.period-list .table-wrap{margin-bottom:0;max-height:355px}.period-list td{font-variant-numeric:tabular-nums}.paid{color:#119873;font-weight:700}
.period-tag{display:inline-block;padding:2px 6px;background:#9064ee14;color:#8c67dc;border-radius:5px;margin-right:6px;font-size:12px}.pending{margin-top:10px;font-size:13px;text-align:left}.ledger{scroll-margin-top:80px}
@media(max-width:900px){.config{display:grid;grid-template-columns:minmax(0,1fr);gap:14px}aside{grid-template-columns:auto 1fr auto;align-items:center;gap:4px 12px;padding:14px}aside img{grid-row:1/4;width:50px;margin:0}aside strong,aside b{font-size:16px;margin:0}.filters .input{flex-basis:130px}.line p{max-width:100%}}
@media(max-width:460px){aside{grid-template-columns:1fr 1fr}aside img{display:none}.fields{grid-template-columns:repeat(2,minmax(0,1fr))}.fields label:first-child{grid-column:1/-1}.filters [name=user]{flex-basis:100%}.filters .input{font-size:13px;padding:8px}}
</style>
