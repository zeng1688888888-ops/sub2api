<template>
  <section class="card" :class="{ 'bolt-activity': bolt }" aria-labelledby="activity-title">
    <div :class="{ 'border-b border-gray-100 px-6 py-4 dark:border-dark-700': !bolt }">
      <h2 id="activity-title" :class="bolt ? 'activity-title' : 'text-lg font-semibold text-gray-900 dark:text-white'">
        <span v-if="bolt" class="stamp" aria-hidden="true">
          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
            <path d="M3 11a9 9 0 1 1 2.3 7m-2-12L3 11h5M12 7v5l3.4 2" />
          </svg>
        </span>
        {{ t('redeem.recentActivity') }}
        <span v-if="bolt" class="total">{{ historyTotal }}</span>
      </h2>
    </div>
    <div :class="bolt ? 'contents' : 'p-6'">
      <table v-if="bolt" class="ledger" aria-labelledby="activity-title" :aria-busy="loadingHistory">
        <thead>
          <tr>
            <th scope="col">
              <span><Icon name="grid" size="sm" :stroke-width="1.9" aria-hidden="true" />{{ t('redeem.activityType') }}</span>
            </th>
            <th scope="col">
              <span><Icon name="document" size="sm" :stroke-width="1.9" aria-hidden="true" />{{ t('redeem.codeOrNotes') }}</span>
            </th>
            <th scope="col">
              <span><Icon name="swap" size="sm" :stroke-width="1.9" aria-hidden="true" />{{ t('redeem.change') }}</span>
            </th>
            <th scope="col">
              <span><Icon name="clock" size="sm" :stroke-width="1.9" aria-hidden="true" />{{ t('redeem.activityTime') }}</span>
            </th>
          </tr>
        </thead>
        <tbody v-if="loadingHistory || !history.length">
          <tr>
            <td colspan="4" class="status">
              <div role="status">
                <Icon v-if="loadingHistory" name="refresh" class="animate-spin" aria-hidden="true" />
                <img v-else class="empty-tickets" src="@/assets/velora/bolt-empty-tickets.svg" alt="" />
                {{ t(loadingHistory ? 'common.loading' : 'redeem.historyWillAppear') }}
              </div>
            </td>
          </tr>
        </tbody>
        <tbody v-else>
          <tr
            v-for="item in history"
            :key="item.id"
            class="record"
            :class="{
              money: isBalanceType(item.type),
              subscription: isSubscriptionType(item.type),
              debit: item.value < 0
            }"
          >
            <td class="type" :title="getHistoryItemTitle(item)">
              <div class="flex items-center">
                <span class="type-icon" aria-hidden="true">
                  <svg v-if="isSubscriptionType(item.type)" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linejoin="round">
                    <path d="m2 5 5.5 5 4.5-7 4.5 7L22 5l-3 12H5zM6 20.5h12" />
                  </svg>
                  <Icon v-else-if="isBalanceType(item.type)" :name="isAdminAdjustment(item.type) ? 'creditCard' : 'dollar'" :stroke-width="2" />
                  <Icon v-else name="bolt" class="fill-current" />
                </span>
                {{ activityLabels[item.type] ? t(activityLabels[item.type]) : getHistoryItemTitle(item) }}
              </div>
            </td>
            <td class="reference">
              <span :class="{ 'font-mono': !isAdminAdjustment(item.type) }">{{ historyReference(item) }}</span>
              <span v-if="item.notes" class="note">{{ item.notes }}</span>
            </td>
            <td class="change">
              <strong>{{ formatHistoryValue(item) }}</strong>
              <span v-if="isSubscriptionType(item.type) && item.group?.name" class="group-tag">{{ item.group.name }}</span>
            </td>
            <td class="date"><time :datetime="item.used_at">{{ formatDateTime(item.used_at) }}</time></td>
          </tr>
        </tbody>
      </table>
      <template v-else>
        <!-- Loading State -->
        <div v-if="loadingHistory" class="flex items-center justify-center py-8">
          <svg class="h-6 w-6 animate-spin text-primary-500" fill="none" viewBox="0 0 24 24">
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
        </div>

        <!-- History List -->
        <div v-else-if="history.length > 0" class="space-y-3">
          <div
            v-for="item in history"
            :key="item.id"
            class="flex items-center justify-between rounded-xl bg-gray-50 p-4 dark:bg-dark-800"
          >
            <div class="flex items-center gap-4">
              <div
                :class="[
                  'flex h-10 w-10 items-center justify-center rounded-xl',
                  isBalanceType(item.type)
                    ? item.value >= 0
                      ? 'bg-emerald-100 dark:bg-emerald-900/30'
                      : 'bg-red-100 dark:bg-red-900/30'
                    : isSubscriptionType(item.type)
                      ? 'bg-purple-100 dark:bg-purple-900/30'
                      : item.value >= 0
                        ? 'bg-blue-100 dark:bg-blue-900/30'
                        : 'bg-orange-100 dark:bg-orange-900/30'
                ]"
              >
                <!-- 余额类型图标 -->
                <Icon
                  v-if="isBalanceType(item.type)"
                  name="dollar"
                  size="md"
                  :class="
                    item.value >= 0
                      ? 'text-emerald-600 dark:text-emerald-400'
                      : 'text-red-600 dark:text-red-400'
                  "
                />
                <!-- 订阅类型图标 -->
                <Icon
                  v-else-if="isSubscriptionType(item.type)"
                  name="badge"
                  size="md"
                  class="text-purple-600 dark:text-purple-400"
                />
                <!-- 并发类型图标 -->
                <Icon
                  v-else
                  name="bolt"
                  size="md"
                  :class="
                    item.value >= 0
                      ? 'text-blue-600 dark:text-blue-400'
                      : 'text-orange-600 dark:text-orange-400'
                  "
                />
              </div>
              <div>
                <p class="text-sm font-medium text-gray-900 dark:text-white">
                  {{ getHistoryItemTitle(item) }}
                </p>
                <p class="text-xs text-gray-500 dark:text-dark-400">
                  {{ formatDateTime(item.used_at) }}
                </p>
              </div>
            </div>
            <div class="text-right">
              <p
                :class="[
                  'text-sm font-semibold',
                  isBalanceType(item.type)
                    ? item.value >= 0
                      ? 'text-emerald-600 dark:text-emerald-400'
                      : 'text-red-600 dark:text-red-400'
                    : isSubscriptionType(item.type)
                      ? 'text-purple-600 dark:text-purple-400'
                      : item.value >= 0
                        ? 'text-blue-600 dark:text-blue-400'
                        : 'text-orange-600 dark:text-orange-400'
                ]"
              >
                {{ formatHistoryValue(item) }}
              </p>
              <p
                class="text-xs text-gray-400 dark:text-dark-500"
                :class="{ 'font-mono': !isAdminAdjustment(item.type) }"
              >
                {{ historyReference(item) }}
              </p>
              <!-- Display notes for admin adjustments -->
              <p
                v-if="item.notes"
                class="mt-1 text-xs text-gray-500 dark:text-dark-400 italic max-w-[200px] truncate"
                :title="item.notes"
              >
                {{ item.notes }}
              </p>
            </div>
          </div>
        </div>

        <!-- Empty State -->
        <div v-else class="empty-state py-8">
          <div
            class="mb-4 flex h-16 w-16 items-center justify-center rounded-2xl bg-gray-100 dark:bg-dark-800"
          >
            <Icon name="clock" size="xl" class="text-gray-400 dark:text-dark-500" />
          </div>
          <p class="text-sm text-gray-500 dark:text-dark-400">
            {{ t('redeem.historyWillAppear') }}
          </p>
        </div>
      </template>
      <div :class="bolt ? 'pager' : 'mt-4 flex flex-wrap items-center justify-between gap-3 text-sm'">
        <span :class="{ 'sr-only': bolt }">{{ t('common.total') }}: {{ historyTotal }} {{ t('pagination.results') }}</span>
        <label :class="{ 'page-size': bolt }">
          <span :class="{ 'sr-only': bolt }">{{ t('pagination.perPage') }}</span>
          <span v-if="bolt" aria-hidden="true">{{ t('redeem.pageSize', { count: historyPageSize }) }}</span>
          <Icon v-if="bolt" name="chevronDown" size="xs" aria-hidden="true" />
          <select
            v-model="historyPageSize"
            :class="{ 'input w-20': !bolt }"
            :disabled="loadingHistory || submitting"
            @change="emit('page', 1)"
          >
            <option v-for="size in [20, 50, 100]" :key="size" :value="size">{{ size }}</option>
          </select>
        </label>
        <div :class="bolt ? 'page-controls' : 'contents'" :data-single="historyTotal <= historyPageSize && historyPage === 1">
          <button
            type="button"
            :class="{ 'btn btn-secondary': !bolt }"
            :disabled="loadingHistory || submitting || historyPage <= 1"
            @click="emit('page', historyPage - 1)"
          >
            <Icon v-if="bolt" name="chevronLeft" size="xs" aria-hidden="true" />
            <span :class="{ 'sr-only': bolt }">{{ t('pagination.previous') }}</span>
          </button>
          <b v-if="bolt" aria-current="page">{{ historyPage }}</b>
          <button
            type="button"
            :class="{ 'btn btn-secondary': !bolt }"
            :disabled="loadingHistory || submitting || historyPage * historyPageSize >= historyTotal"
            @click="emit('page', historyPage + 1)"
          >
            <Icon v-if="bolt" name="chevronRight" size="xs" aria-hidden="true" />
            <span :class="{ 'sr-only': bolt }">{{ t('pagination.next') }}</span>
          </button>
        </div>
      </div>
    </div>
  </section>
</template>

<script setup lang="ts">
import { useI18n } from 'vue-i18n'
import type { RedeemHistoryItem } from '@/api'
import Icon from '@/components/icons/Icon.vue'
import { formatDateTime } from '@/utils/format'

const props = defineProps<{
  bolt: boolean
  history: RedeemHistoryItem[]
  loadingHistory: boolean
  historyPage: number
  historyTotal: number
  submitting: boolean
}>()
const historyPageSize = defineModel<number>('pageSize', { required: true })
const emit = defineEmits<{ page: [page: number] }>()
const { t } = useI18n()

const activityLabels: Record<string, string> = {
  balance: 'redeem.balanceRedeemed',
  concurrency: 'redeem.concurrencyRedeemed',
  subscription: 'redeem.subscriptionRedeemed',
  admin_balance: 'redeem.balanceAdjusted',
  admin_concurrency: 'redeem.concurrencyAdjusted'
}

const isBalanceType = (type: string) => {
  return type === 'balance' || type === 'admin_balance'
}

const isSubscriptionType = (type: string) => {
  return type === 'subscription'
}

const isAdminAdjustment = (type: string) => {
  return type === 'admin_balance' || type === 'admin_concurrency'
}

const historyReference = (item: RedeemHistoryItem) => {
  return isAdminAdjustment(item.type) ? t('redeem.adminAdjustment') : `${item.code.slice(0, 8)}...`
}

const getHistoryItemTitle = (item: RedeemHistoryItem) => {
  if (item.type === 'balance') {
    return t('redeem.balanceAddedRedeem')
  } else if (item.type === 'admin_balance') {
    return item.value >= 0 ? t('redeem.balanceAddedAdmin') : t('redeem.balanceDeductedAdmin')
  } else if (item.type === 'concurrency') {
    return t('redeem.concurrencyAddedRedeem')
  } else if (item.type === 'admin_concurrency') {
    return item.value >= 0 ? t('redeem.concurrencyAddedAdmin') : t('redeem.concurrencyReducedAdmin')
  } else if (item.type === 'subscription') {
    return t('redeem.subscriptionAssigned')
  }
  return t('common.unknown')
}

const formatHistoryValue = (item: RedeemHistoryItem) => {
  if (isBalanceType(item.type)) {
    const sign = item.value >= 0 ? '+' : ''
    return `${sign}$${item.value.toFixed(2)}`
  } else if (isSubscriptionType(item.type)) {
    // 订阅类型显示有效天数和分组名称
    const days = item.validity_days || Math.round(item.value)
    if (props.bolt) return `${days >= 0 ? '+' : ''}${t('redeem.subscriptionDays', { days })}`
    const groupName = item.group?.name || ''
    return groupName ? `${days}${t('redeem.days')} - ${groupName}` : `${days}${t('redeem.days')}`
  } else {
    const sign = item.value >= 0 ? '+' : ''
    return `${sign}${item.value} ${t('redeem.requests')}`
  }
}
</script>

<style scoped>
.bolt-activity {
  display: grid;
  grid-template-columns: minmax(0, 1fr) auto;
  align-items: center;
  row-gap: clamp(14px, 1.75cqw, 21px);
  padding: clamp(16px, 2.4cqw, 28px) clamp(16px, 2.4cqw, 28px) 7px;
}
.activity-title {
  display: flex;
  align-items: center;
  gap: .56em;
  font-size: clamp(17px, 1.95cqw, 22px);
  font-weight: 750;
  line-height: 1.45;
}
.stamp { width: 1.59em; height: 1.59em; border-radius: .42em; }
.stamp svg { width: 1.06em; }
.total {
  font: 700 13px / 1 Arial, sans-serif;
  color: var(--v-focus);
  background: var(--tint);
  min-width: 25px;
  padding: 5px 7px;
  border-radius: 8px;
  text-align: center;
  border: 1px solid color-mix(in srgb, var(--v-focus) 13%, transparent);
}
.pager, .page-controls, .page-size { display: flex; align-items: center; }
.pager { grid-area: 1 / 2; gap: 10px; font-size: clamp(12px, 1.18cqw, 14px); }
.page-size {
  position: relative;
  gap: 12px;
  padding: 0 9px 0 11px;
  height: 33px;
  background: linear-gradient(var(--v-panel), var(--input-bg));
  border: 1px solid var(--input-line);
  box-shadow: inset 0 1px var(--highlight), 0 1px 2px var(--lift);
  border-radius: 9px;
  font-weight: 500;
}
.page-size select { position: absolute; inset: 0; width: 100%; opacity: 0; cursor: pointer; }
.page-size:focus-within { outline: 2px solid var(--v-focus); outline-offset: 1px; }
.page-size:has(select:disabled) { opacity: .6; }
.page-controls { gap: 5px; }
.page-controls :is(button, b) {
  display: grid;
  place-items: center;
  height: 31px;
  min-width: 31px;
  padding-inline: 5px;
  border: 1px solid var(--separator);
  border-radius: 8px;
  color: var(--muted);
}
.page-controls b {
  color: #19191d;
  background: linear-gradient(150deg, #edff8e, var(--v-pop) 54%, #c3f327);
  border-color: currentColor;
  box-shadow: inset 0 1px #fff9, 1px 1.5px currentColor;
}
.page-controls button:disabled { opacity: .6; }
.page-controls button:enabled:hover { background: var(--tint); color: var(--v-focus); }
.ledger {
  grid-area: 2 / 1 / auto / -1;
  width: 100%;
  color: inherit;
  border-collapse: separate;
  border-spacing: 0;
  table-layout: fixed;
  font-size: clamp(13px, 1.32cqw, 15px);
  font-variant-numeric: tabular-nums;
  overflow-wrap: anywhere;
}
.ledger :is(td, th) { padding: 8px clamp(9px, 1.5cqw, 18px); text-align: left; vertical-align: middle; }
.ledger th {
  color: color-mix(in srgb, var(--v-ink) 72%, var(--v-soft));
  font-weight: 650;
  background: linear-gradient(color-mix(in srgb, var(--tint) 62%, var(--v-panel)), var(--tint));
  box-shadow: inset 0 -1px color-mix(in srgb, var(--v-focus) 9%, transparent);
  font-size: .94em;
  height: clamp(36px, 3.8cqw, 43px);
}
.ledger th span { display: inline-flex; gap: .5em; align-items: center; vertical-align: middle; }
.ledger th svg { color: var(--v-focus); opacity: .8; }
.ledger th:first-child { width: 24%; border-radius: 9px 0 0 9px; }
.ledger th:nth-child(2) { width: 27%; }
.ledger th:nth-child(3) { width: 22%; }
.ledger th:last-child { border-radius: 0 9px 9px 0; text-align: right; }
.record { --tone: #3264cc; }
.record.money { --tone: #00825b; }
.dark .record { --tone: #8cbaff; }
.dark .record.money { --tone: #63e4b8; }
.record.subscription { --tone: var(--v-focus); }
.record.debit { --tone: #b82f49; }
.dark .record.debit { --tone: #ff98ae; }
.record td { height: clamp(54px, 6.15cqw, 69px); }
@container redeem (width >= 660px) {
  .record + .record td { border-top: 1px solid var(--separator); }
  .record:hover { background: color-mix(in srgb, var(--tone) 4%, var(--v-panel)); }
}
.record .date { color: var(--muted); text-align: right; }
.reference { color: var(--muted); }
.reference .font-mono { font-family: var(--mono); letter-spacing: .025em; }
.note { display: block; font-size: .9em; }
.type > div { gap: clamp(7px, 1.08cqw, 14px); font-weight: 600; }
.type-icon {
  display: grid;
  place-items: center;
  background: color-mix(in srgb, var(--tone) 11%, var(--v-panel));
  color: var(--tone);
  width: clamp(29px, 3.2cqw, 38px);
  flex-shrink: 0;
  aspect-ratio: 1;
  border-radius: 30%;
}
.type-icon svg { width: 1.38em; height: 1.38em; }
.change strong { color: var(--tone); font-weight: 700; font-size: 1.06em; }
.group-tag {
  display: inline-block;
  max-width: calc(100% - 6px);
  text-align: left;
  vertical-align: middle;
  color: var(--v-focus);
  margin-left: 6px;
  font-size: .84em;
  background: var(--tint);
  border-radius: 5px;
  padding: 2px 6px;
}
.status > div {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 10px;
  padding-block: clamp(19px, 2.45cqw, 29px);
  background: radial-gradient(ellipse 42% 70% at 50% 50%, color-mix(in srgb, var(--tint) 46%, transparent), transparent);
  text-align: center;
  color: var(--muted);
  font-size: 14px;
}
.empty-tickets { width: clamp(148px, 16.5cqw, 198px); height: auto; }
.status svg {
  padding: 11px;
  width: 50px;
  height: 50px;
  color: var(--v-focus);
  border-radius: 16px;
  background: var(--tint);
}
@container redeem (width < 920px) {
  .ledger th svg { display: none; }
  .date, .reference .font-mono { font-size: 12px; }
}
@container redeem (width < 660px) {
  .bolt-activity { padding: 15px 15px 4px; row-gap: 12px; }
  .ledger, .ledger tbody { display: block; }
  .ledger thead { position: absolute; width: 1px; height: 1px; overflow: hidden; clip-path: inset(50%); }
  .ledger tr {
    display: grid;
    grid-template-columns: minmax(0, 1fr) fit-content(49%);
    row-gap: 4px;
    column-gap: 6px;
    padding: 13px 0;
    border-top: 1px solid var(--separator);
  }
  .ledger tr td { height: auto; padding: 0; }
  .ledger .status { grid-column: 1 / -1; }
  .ledger .type, .ledger .reference { padding-left: 42px; }
  .type { position: relative; grid-area: 1 / 1; }
  .type-icon { width: 32px; position: absolute; left: 0; top: 3px; }
  .reference { grid-area: 2 / 1; font-size: 12px; }
  .ledger .change { grid-area: 1 / 2; text-align: right; }
  .date { grid-area: 2 / 2; font-size: 11.5px; }
  .pager { display: contents; }
  .page-size { grid-area: 1 / 2; height: 30px; }
  .page-controls { grid-area: 3 / 1 / auto / -1; justify-content: center; padding-bottom: 12px; }
  .page-controls[data-single='true'] { display: none; }
}
@container redeem (width < 345px) {
  .bolt-activity { padding-inline: 11px; }
  .activity-title { gap: 6px; font-size: 15px; }
  .page-size { gap: 5px; padding-inline: 6px; }
  .type, .reference, .change { font-size: 12px; }
  .ledger .type, .ledger .reference { padding-left: 33px; }
  .type-icon { width: 27px; top: 6px; }
  .date { max-width: 88px; justify-self: end; }
}
</style>
