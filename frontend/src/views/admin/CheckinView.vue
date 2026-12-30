<template>
  <AppLayout>
    <div class="admin-checkin" :aria-busy="loading || saving">
      <div v-if="!report || !form" class="card flex items-center justify-center gap-4 p-10" role="status">
        {{ t(loading ? 'common.loading' : 'checkin.loadError') }}
        <button v-if="!loading" class="btn btn-secondary" type="button" @click="load(1)">{{ t('common.refresh') }}</button>
      </div>
      <template v-else>
        <p v-if="outdated" role="alert" class="version-notice">{{ t('checkin.upgradeRequired') }}</p>
        <form class="card settings" @submit.prevent="save">
          <fieldset :disabled="saving || loading || outdated">
            <div class="row">
              <h3><Icon name="calendar" />{{ t('checkin.rules') }}</h3>
              <span class="rule-state" :class="{ active: report.rules.enabled }">{{ t(report.rules.enabled ? 'checkin.active' : 'checkin.inactive') }}</span>
            </div>
            <div class="row checkin-switch">
              <strong id="checkin-label">{{ t('checkin.enabled') }}</strong>
              <Toggle v-model="form.enabled" aria-labelledby="checkin-label" />
            </div>
            <p>{{ t('checkin.sync') }}</p>
            <label class="threshold">
              {{ t('checkin.minRecharge') }}
              <input v-model="form.recharge" class="input" name="min_recharge" type="number" min="0" max="10000000" step="0.01" required aria-describedby="recharge-hint" />
            </label>
            <p id="recharge-hint">{{ t('checkin.rechargeHint') }}</p>
            <div class="fields">
              <label>{{ t('checkin.min') }}<input v-model="form.min" class="input" name="min_reward" type="number" min="0.01" max="10000" step="0.01" required /></label>
              <label>{{ t('checkin.max') }}<input v-model="form.max" class="input" name="max_reward" type="number" min="0.01" max="10000" step="0.01" required /></label>
            </div>
            <p>{{ t('checkin.randomHint') }}</p>
            <div v-if="preview" class="wheel-preview" aria-live="polite">
              <strong>{{ t('checkin.wheelPreview', { count: preview.sectors.length }) }}</strong>
              <div class="wheel-values">
                <span v-for="(sector, i) in preview.sectors" :key="i">
                  {{ rewardAmount(sector.low) }}<template v-if="sector.low !== sector.high"> – {{ rewardAmount(sector.high) }}</template>
                </span>
              </div>
              <p>{{ preview.hint }} <template v-if="preview.grouped">{{ t('checkin.grouped') }}</template></p>
            </div>
            <div class="row section-break">
              <h3><Icon name="gift" />{{ t('checkin.extra') }}</h3>
              <button type="button" class="btn btn-secondary btn-sm" :disabled="form.milestones.length >= 30" @click="addMilestone">
                <Icon name="plus" size="sm" />{{ t('checkin.add') }}
              </button>
            </div>
            <p>{{ t('checkin.bonusHint') }}</p>
            <div v-if="form.milestones.length" class="tiers">
              <span>{{ t('checkin.milestoneDays') }}</span><span>{{ t('checkin.milestoneAmount') }}</span><span />
              <template v-for="(item, index) in form.milestones" :key="index">
                <input v-model="item.days" class="input" type="number" min="2" max="3650" step="1" required :aria-label="t('checkin.milestoneDays')" />
                <input v-model="item.amount" class="input" type="number" min="0.01" max="10000" step="0.01" required :aria-label="t('checkin.milestoneAmount')" />
                <button type="button" class="remove" :aria-label="t('common.delete')" @click="form.milestones.splice(index, 1)">
                  <Icon name="trash" size="sm" />
                </button>
              </template>
            </div>
            <h3 class="section-break"><Icon name="dollar" />{{ t('checkin.limits') }}</h3>
            <div class="fields">
              <label>{{ t('checkin.monthlyCap') }}<input v-model="form.monthly" class="input" type="number" min="0" max="10000000" step="0.01" required /></label>
              <label>{{ t('checkin.dailyBudget') }}<input v-model="form.budget" class="input" name="daily_budget" type="number" min="0" max="10000000" step="0.01" required /></label>
            </div>
            <p>{{ t('checkin.limitHint') }}</p>
            <p v-if="invalid" class="error" role="alert">{{ t('checkin.invalid') }}</p>
            <button type="submit" class="btn btn-primary mt-5 w-full" :disabled="saving || loading">
              {{ t(saving ? 'common.submitting' : 'common.save') }}
            </button>
          </fieldset>
        </form>
        <div class="report">
          <section class="card summary" aria-live="polite">
            <div class="row">
              <h3><Icon name="clock" />{{ report.date || report.today }} · UTC+8</h3>
              <button type="button" class="refresh" :disabled="saving || loading" @click="load(page)">
                <Icon name="refresh" size="sm" :class="{ 'animate-spin': loading }" />{{ t('common.refresh') }}
              </button>
            </div>
            <p v-if="applied.user" class="active-filter">{{ t('checkin.user') }}：{{ applied.user }}</p>
            <div class="fields">
              <div><p>{{ t(todayOnly ? 'checkin.todayCount' : 'checkin.filteredCount') }}</p><strong>{{ report.count }}</strong></div>
              <div><p>{{ t(todayOnly ? 'checkin.todayAmount' : 'checkin.filteredAmount') }}</p><strong>{{ rewardAmount(report.spent_cents) }}</strong></div>
            </div>
          </section>
          <section class="card">
            <div class="row">
              <h3><Icon name="gift" />{{ t('checkin.ledger') }}</h3>
              <RouterLink class="btn btn-secondary btn-sm" to="/admin/stardrop?tab=checkin">{{ t('stardrop.checkin') }}</RouterLink>
            </div>
            <form class="report-filters" role="search" @submit.prevent="applyFilters">
              <fieldset :disabled="loading || saving || outdated">
                <label>{{ t('checkin.date') }}
                  <input v-model="filterDate" class="input" name="date" type="date" min="0001-01-01" :max="report.today" />
                </label>
                <label>{{ t('checkin.user') }}
                  <input v-model="filterUser" class="input" name="user" type="search" :placeholder="t('checkin.userSearch')" maxlength="255" autocomplete="off" />
                </label>
                <div class="filter-actions">
                  <button type="submit" class="btn btn-primary"><Icon name="search" size="sm" />{{ t('common.search') }}</button>
                  <button type="button" class="btn btn-secondary" @click="load(1, {})">{{ t('common.reset') }}</button>
                </div>
              </fieldset>
            </form>
            <CheckinLedger :entries="report.entries" admin />
            <div v-if="page > 1 || report.more" class="row mt-4">
              <button type="button" class="btn btn-secondary btn-sm" :disabled="loading || saving || page === 1" @click="load(page - 1)">{{ t('checkin.prev') }}</button>
              <span>{{ t('checkin.page', { page }) }}</span>
              <button type="button" class="btn btn-secondary btn-sm" :disabled="loading || saving || !report.more" @click="load(page + 1)">{{ t('checkin.nextPage') }}</button>
            </div>
          </section>
        </div>
      </template>
    </div>
    <TotpStepUpDialog :controller="stepUp" />
  </AppLayout>
</template>

<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import { getCheckinReport, saveCheckinRules, type CheckinReport, type CheckinReportFilter, type CheckinRules } from '@/api/checkin'
import TotpStepUpDialog from '@/components/auth/TotpStepUpDialog.vue'
import CheckinLedger from '@/components/common/CheckinLedger.vue'
import Toggle from '@/components/common/Toggle.vue'
import Icon from '@/components/icons/Icon.vue'
import AppLayout from '@/components/layout/AppLayout.vue'
import { isStepUpBlocked, isStepUpCancelled, useStepUp } from '@/composables/useStepUp'
import { useAppStore } from '@/stores/app'
import { rewardAmount, wheelSectors } from '@/utils/checkin'

const { t } = useI18n()
const app = useAppStore()
const stepUp = useStepUp()
const report = ref<CheckinReport>()
const filterDate = ref('')
const filterUser = ref('')
const applied = ref<CheckinReportFilter>({})
// A hot-reloaded admin page can still be connected to the previous server.
const outdated = computed(() => !!report.value && (!report.value.date || report.value.rules.min_recharge_cents == null))
const todayOnly = computed(() => (outdated.value || report.value?.date === report.value?.today) && !applied.value.user)
const form = ref<ReturnType<typeof toForm>>()
const page = ref(1)
const loading = ref(false)
const saving = ref(false)
const invalid = ref(false)

function toForm(r: CheckinRules) {
  return {
    enabled: r.enabled,
    recharge: (r.min_recharge_cents ?? 0) / 100,
    min: r.min_cents / 100,
    max: r.max_cents / 100,
    monthly: r.monthly_cap_cents / 100,
    budget: r.daily_budget_cents / 100,
    milestones: r.milestones.map(m => ({ days: m.days, amount: m.cents / 100 })),
  }
}
function cents(value: number) {
  if (!Number.isFinite(value) || value < 0 || !/^\d+(\.\d{1,2})?$/.test(String(value))) return -1
  return Math.round(value * 100)
}
const preview = computed(() => {
  if (!form.value) return null
  const min = cents(form.value.min), max = cents(form.value.max)
  const sectors = wheelSectors(min, max)
  if (!sectors.length) return null
  const count = max - min + 1
  const hint = count === 1 ? t('checkin.fixed', { amount: rewardAmount(min) })
    : 100 % count === 0 ? t('checkin.equalOdds', { count, odds: 100 / count }) : t('checkin.equalDraw', { count })
  return { sectors, hint, grouped: count > 10 }
})
function addMilestone() {
  if (!form.value || form.value.milestones.length >= 30) return
  const days = Math.max(1, ...form.value.milestones.map(m => m.days)) + 1
  form.value.milestones.push({ days, amount: 0.1 })
}
function applyFilters() {
  // Let the server resolve "today" in Beijing, including after midnight.
  const date = filterDate.value === report.value?.today ? undefined : filterDate.value || undefined
  void load(1, { date, user: filterUser.value.trim() || undefined })
}
async function load(target: number, filters: CheckinReportFilter = applied.value) {
  if (loading.value || saving.value) return
  loading.value = true
  try {
    const fresh = await getCheckinReport(target, filters)
    // Refreshing the ledger should not overwrite edits in progress.
    if (!form.value || !report.value || JSON.stringify(form.value) === JSON.stringify(toForm(report.value.rules))) {
      form.value = toForm(fresh.rules)
    }
    report.value = fresh
    applied.value = filters
    filterDate.value = fresh.date || fresh.today
    filterUser.value = filters.user ?? ''
    page.value = target
  } catch {
    app.showError(t('checkin.loadError'))
  } finally {
    loading.value = false
  }
}
async function save() {
  const f = form.value
  if (!f || !report.value || outdated.value || loading.value || saving.value) return
  const rules: CheckinRules = {
    enabled: f.enabled, min_cents: cents(f.min), max_cents: cents(f.max),
    min_recharge_cents: cents(f.recharge),
    monthly_cap_cents: cents(f.monthly), daily_budget_cents: cents(f.budget),
    milestones: f.milestones.map(m => ({ days: m.days, cents: cents(m.amount) })),
  }
  invalid.value = rules.min_cents < 1 || rules.max_cents < rules.min_cents || rules.max_cents > 1000000 ||
    rules.min_recharge_cents < 0 || rules.min_recharge_cents > 1000000000 ||
    rules.monthly_cap_cents < 0 || rules.daily_budget_cents < 0 ||
    rules.monthly_cap_cents > 1000000000 || rules.daily_budget_cents > 1000000000 ||
    rules.milestones.some(m => !Number.isInteger(m.days) || m.days < 2 || m.days > 3650 || m.cents < 1 || m.cents > 1000000) ||
    new Set(rules.milestones.map(m => m.days)).size !== rules.milestones.length
  if (invalid.value) return
  saving.value = true
  try {
    const saved = await stepUp.run(() => saveCheckinRules(rules))
    report.value.rules = saved
    form.value = toForm(saved)
    app.showSuccess(t('checkin.saved'))
  } catch (error) {
    if (!isStepUpCancelled(error)) app.showError(t(isStepUpBlocked(error) ? 'stepUp.notEnabled' : 'checkin.saveError'))
  } finally {
    saving.value = false
  }
}
onMounted(() => void load(1))
</script>

<style scoped>
.admin-checkin { display: grid; grid-template-columns: minmax(320px, .8fr) minmax(0, 1.4fr); gap: 20px; align-items: start; color: var(--v-ink); font-variant-numeric: tabular-nums; }
.admin-checkin > :only-child { grid-column: 1 / -1; }
.admin-checkin .version-notice { grid-column: 1 / -1; margin: 0; padding: 12px 16px; border-radius: 12px; background: var(--v-soft); opacity: 1; }
.card { min-width: 0; padding: clamp(16px, 1.7vw, 26px); }
fieldset, .report, label, .input { min-width: 0; }
.report { display: grid; gap: 20px; grid-template-columns: minmax(0, 1fr); }
h3, .row, .refresh { display: flex; align-items: center; gap: 8px; }
h3 { font-size: 17px; font-weight: 700; }
h3 svg, .refresh { color: var(--v-focus); }
.row { justify-content: space-between; flex-wrap: wrap; font-size: 14px; }
.checkin-switch { margin-top: 20px; }
.threshold { margin-top: 18px; font-weight: 600; font-size: 13px; }
.rule-state { padding: 4px 12px; font-size: 13px; border-radius: 20px; background: color-mix(in srgb, currentColor 8%, transparent); }
.rule-state.active { background: var(--v-soft); color: var(--v-focus); }
.wheel-preview { margin-top: 12px; background: var(--v-soft); padding: 12px; border-radius: 12px; font-size: 13px; }
.wheel-values { display: flex; flex-wrap: wrap; gap: 5px; margin-top: 9px; }
.wheel-values span { border-radius: 6px; padding: 4px 7px; background: var(--v-panel); font-weight: 650; font-variant-numeric: tabular-nums; }
.wheel-values span:nth-child(odd) { color: var(--v-focus); }
.fields, .tiers { display: grid; grid-template-columns: repeat(2, minmax(0,1fr)); gap: 12px; margin-top: 16px; font-size: 13px; font-weight: 600; }
.tiers { grid-template-columns: 1fr 1fr 32px; align-items: center; gap: 8px; }
.remove { padding: 8px; opacity: .7; }
.remove:hover, .error { color: #dc2626; opacity: 1; }
.input { width: 100%; font-weight: 500; font-variant-numeric: tabular-nums; }
label { display: flex; flex-direction: column; justify-content: space-between; gap: 8px; }
p { font-size: 13px; line-height: 1.65; margin-top: 8px; opacity: .72; font-weight: 400; }
.section-break { border-top: 1px solid color-mix(in srgb, currentColor 12%, transparent); padding-top: 18px; margin-top: 20px; }
.summary strong { font-size: clamp(21px, 2vw, 29px); overflow-wrap: anywhere; }
.active-filter { overflow-wrap: anywhere; }
.report-filters fieldset { display: flex; flex-wrap: wrap; align-items: flex-end; gap: 12px; margin: 18px 0 4px; }
.report-filters label { flex: 1 1 168px; font-size: 13px; font-weight: 600; }
.report-filters label:nth-child(2) { flex: 2 1 208px; }
.report-filters .input { width: 100%; height: 40px; }
.filter-actions { display: flex; gap: 8px; }
.filter-actions .btn { height: 40px; white-space: nowrap; }
@media (max-width: 620px) {
  .filter-actions { width: 100%; }
  .filter-actions .btn { flex: 1; }
}
@media (max-width: 1040px) { .admin-checkin { grid-template-columns: minmax(0,1fr); } }
</style>
