<template>
  <div class="history-table">
    <table :aria-label="t('usage.history.details')" :aria-busy="loading">
      <thead>
        <tr>
          <th v-for="column in summary" :key="column.key" :class="`col-${column.key}`" scope="col"
            :aria-sort="column.key === defaultSortKey ? (defaultSortOrder === 'asc' ? 'ascending' : 'descending') : undefined">
            <button v-if="column.sortable" type="button" @click="sort(column.key)">
              {{ column.label }}
              <Icon v-if="column.key === defaultSortKey" :name="defaultSortOrder === 'asc' ? 'arrowUp' : 'arrowDown'" size="xs" aria-hidden="true" />
              <Icon v-else name="sort" size="xs" aria-hidden="true" />
            </button>
            <template v-else>{{ column.label }}</template>
          </th>
          <th scope="col" class="expand"><span class="sr-only">{{ t('usage.history.details') }}</span></th>
        </tr>
      </thead>
      <tbody>
        <tr v-if="loading || !data.length">
          <td :colspan="summary.length + 1" class="py-10 text-center">
            <LoadingSpinner v-if="loading" class="mx-auto" />
            <slot v-else name="empty" />
          </td>
        </tr>
        <template v-for="row in loading ? [] : data" :key="row.id">
          <tr class="summary" :class="{ open: expanded === row.id }" @click="toggleFromRow($event, row.id)">
            <td v-for="column in summary" :key="column.key" :class="`col-${column.key}`">
              <span class="cell-label">{{ column.label }}</span>
              <time v-if="column.key === 'created_at'" :datetime="row.created_at" :title="formatDateTime(row.created_at)">
                <small>{{ day(row.created_at) }}</small> <span>{{ clock(row.created_at) }}</span>
              </time>
              <span v-else-if="column.key === 'api_key'" class="block truncate" :title="row.api_key?.name">
                {{ row.api_key?.name || idLabel(row.api_key_id) }}
              </span>
              <span v-else-if="column.key === 'group'" class="group-tag truncate" :class="{ ungrouped: !row.group_id && !row.group }"
                :title="groupLabel(row)">{{ groupLabel(row) }}</span>
              <div v-else-if="column.key === 'model'" class="model-cell">
                <span class="model-mark" aria-hidden="true"><ModelIcon :model="row.model" size="1.38em" /></span>
                <div class="model-info">
                  <span class="model-name truncate" :title="row.model">{{ row.model }}</span>
                  <small v-if="row.response_model && row.response_model !== row.model" class="truncate" :title="t('usage.responseModel') + ' · ' + row.response_model">↳ {{ row.response_model }}</small>
                  <small v-if="pairedEndpoint" class="endpoint truncate" :title="row.inbound_endpoint || ''">{{ row.inbound_endpoint || '—' }}</small>
                </div>
              </div>
              <span v-else-if="column.key === 'endpoint'" class="endpoint truncate" :title="row.inbound_endpoint || ''">{{ row.inbound_endpoint || '—' }}</span>
              <template v-else>
                <slot :name="`cell-${column.key}`" :row="row" :value="row[column.key as keyof UsageLog]" />
                <small v-if="column.key === 'cost'" class="standard-cost">{{ t('usage.standardCost') }} {{ cost(row.total_cost, 6) }}</small>
              </template>
            </td>
            <td class="expand">
              <button type="button" :aria-label="t('usage.history.toggleRow', { model: row.model })" :aria-expanded="expanded === row.id"
                @click.stop="toggle(row.id)"><Icon name="chevronDown" size="sm" /></button>
            </td>
          </tr>
          <tr v-if="expanded === row.id" class="expanded">
            <td :colspan="summary.length + 1">
              <dl>
                <div v-for="column in details" :key="column.key" :class="`field-${column.key}`">
                  <dt>{{ column.label }}</dt>
                  <dd v-if="column.key === 'group'">{{ groupLabel(row) }}</dd>
                  <dd v-else-if="column.key === 'api_key'">{{ row.api_key?.name || idLabel(row.api_key_id) }}</dd>
                  <dd v-else><slot :name="`cell-${column.key}`" :row="row" :value="row[column.key as keyof UsageLog]" /></dd>
                </div>
                <template v-if="showTokens && !isImageUsage(row)">
                  <div v-for="field in tokenFields" :key="field.key">
                    <dt>{{ t(field.label) }}</dt><dd>{{ (row[field.key] ?? 0).toLocaleString() }}</dd>
                  </div>
                </template>
                <div v-if="showCost"><dt>{{ t('usage.rate') }}</dt><dd>{{ row.rate_multiplier }}×</dd></div>
              </dl>
            </td>
          </tr>
        </template>
      </tbody>
    </table>
  </div>
</template>

<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import Icon from '@/components/icons/Icon.vue'
import ModelIcon from '@/components/common/ModelIcon.vue'
import LoadingSpinner from '@/components/common/LoadingSpinner.vue'
import type { Column } from '@/components/common/types'
import type { UsageLog } from '@/types'
import { formatDateLocalInput, formatDateTime } from '@/utils/format'
import { isImageUsage } from '@/utils/billingMode'
import { cost } from './historyMetrics'

const props = defineProps<{
  data: UsageLog[]
  columns: Column[]
  defaultSortKey: string
  defaultSortOrder: 'asc' | 'desc'
  loading?: boolean
  serverSideSort?: boolean
}>()
const { t } = useI18n()
const emit = defineEmits<{ sort: [key: string, order: 'asc' | 'desc'] }>()
const expanded = ref<number | null>(null)
const columnOrder = [
  'api_key', 'group', 'model', 'endpoint', 'reasoning_effort', 'stream', 'billing_mode',
  'tokens', 'cost', 'latency', 'created_at', 'ip_address', 'user_agent',
]
const tokenFields = [
  { key: 'input_tokens', label: 'usage.in' },
  { key: 'output_tokens', label: 'usage.out' },
  { key: 'cache_read_tokens', label: 'usage.cacheReadTokensLabel' },
  { key: 'cache_creation_tokens', label: 'usage.history.cacheWrite' },
] as const
const visible = computed(() => new Set(props.columns.map(c => c.key)))
const pairedEndpoint = computed(() => visible.value.has('model') && visible.value.has('endpoint'))
const summary = computed(() => {
  const labels: Record<string, string> = {
    created_at: t('usage.history.time'), stream: t('usage.history.type'), latency: t('usage.duration'),
  }
  // Column settings are the source of truth. Only the endpoint shares a cell with the model.
  return props.columns.filter(c => !pairedEndpoint.value || c.key !== 'endpoint')
    .map(c => ({ ...c, label: labels[c.key] || c.label }))
    .sort((a, b) => columnOrder.indexOf(a.key) - columnOrder.indexOf(b.key))
})
// Keep full names and endpoints available when the summary truncates them.
// The expanded row adds exact token counts and the rate, without repeating the metric cells.
const details = computed(() => props.columns.filter(c => !['stream', 'tokens', 'cost', 'latency'].includes(c.key)))
const showTokens = computed(() => visible.value.has('tokens'))
const showCost = computed(() => visible.value.has('cost'))
const idLabel = (id: number | null) => id ? `#${id}` : '—'
const groupLabel = (row: UsageLog) => row.group?.name || (row.group_id ? idLabel(row.group_id) : t('dashboard.noGroup'))
const day = (iso: string) => formatDateLocalInput(new Date(iso)).slice(5).replace('-', '/')
const clock = (iso: string) => new Date(iso).toTimeString().slice(0, 8)
function toggle(id: number) { expanded.value = expanded.value === id ? null : id }
function toggleFromRow(event: MouseEvent, id: number) {
  if (!(event.target as Element).closest('button, a')) toggle(id)
}
function sort(key: string) {
  emit('sort', key, props.defaultSortKey === key && props.defaultSortOrder === 'asc' ? 'desc' : 'asc')
}
watch(() => props.data, () => { expanded.value = null })
</script>

<style scoped>
.history-table {
  container-type: inline-size;
  --head: color-mix(in srgb, var(--v-soft) 24%, var(--tint));
  --highlight: color-mix(in srgb, var(--v-soft) 34%, var(--v-panel));
}
table { width: 100%; border-collapse: separate; border-spacing: 0; line-height: 1.4; font-variant-numeric: tabular-nums; }
th, td { text-align: left; padding: 10px clamp(4px,.49cqw,10px); vertical-align: middle; }
th {
  height: 39px;
  padding-block: 0;
  background: var(--head);
  color: color-mix(in srgb, var(--v-ink) 32%, var(--mute));
  font-size: var(--fine);
  font-weight: 650;
  white-space: nowrap;
}
th:first-child { border-radius: 9px 0 0 9px; }
th:last-child { border-radius: 0 9px 9px 0; }
th button { display: inline-flex; align-items: center; gap: 4px; height: 100%; }
th button :deep(svg) { stroke-width: 2.25; color: var(--mute); }
th[aria-sort] button, th[aria-sort] button :deep(svg), th button:hover { color: var(--v-focus); }
.summary { cursor: pointer; }
.summary td { font-size: clamp(12px,1cqw,14px); border-bottom: 1px solid var(--rule); }
.summary:hover, .summary.open { background: var(--highlight); }
.summary.open { box-shadow: inset 3px 0 var(--v-focus); }
.summary .col-created_at, .col-group { white-space: nowrap; }
.col-group { max-width: 9cqw; }
.col-api_key { max-width: 12cqw; }
.col-model, .col-endpoint { max-width: 16.5cqw; }
.col-ip_address, .col-user_agent { max-width: 10cqw; overflow-wrap: anywhere; }
.summary .col-user_agent :deep(span) { max-width: 100%; }
.summary :is(.col-ip_address,.col-reasoning_effort,.col-user_agent) :deep(.text-sm) { font-size: inherit; }
.summary .col-ip_address :deep(.font-mono) { font-size: 12px; }
.expanded .field-user_agent :deep(span) { white-space: normal; overflow-wrap: anywhere; }
.model-cell { display: flex; align-items: center; gap: clamp(6px,.7cqw,11px); }
.model-mark {
  display: grid;
  place-items: center;
  flex: none;
  width: 2.48em;
  aspect-ratio: 1;
  border: 1px solid var(--rule);
  border-radius: 10px;
  background: var(--v-panel);
  box-shadow: 0 2px 3px #15112608;
}
.model-info { min-width: 0; }
.model-name { display: block; font-weight: 700; letter-spacing: -.01em; }
small, .cell-label { display: block; font-size: var(--fine); color: var(--mute); }
small { margin-top: 3px; }
.col-created_at small { margin: 0 0 2px; }
.col-created_at time span { font-weight: 600; }
.cell-label { display: none; }
.endpoint { display: block; color: var(--mute); font: clamp(11px,.86cqw,12px)/1.4 var(--mono); }
.group-tag {
  display: inline-block;
  max-width: 100%;
  padding: 3px 7px;
  vertical-align: middle;
  border-radius: 6px;
  font-size: 12px;
  color: var(--v-focus);
  background: color-mix(in srgb,var(--v-soft) 54%,var(--v-panel));
}
.group-tag.ungrouped { color: var(--mute); background: var(--tint); }
.summary .col-stream :deep([data-testid=request-type-badge]), .summary .col-billing_mode :deep(.inline-flex) {
  align-items: center;
  gap: 5px;
  padding: 3px 8px;
  font-weight: 600;
  border-radius: 6px;
}
.summary .col-stream :deep([data-testid=request-type-badge])::before {
  content: '';
  background: currentColor;
  border-radius: 50%;
  width: 5px;
  height: 5px;
}

.summary :deep([data-testid=request-type-badge].bg-blue-100) { color: var(--v-focus); background: color-mix(in srgb,var(--v-soft) 54%,var(--v-panel)); }
.col-tokens { max-width: 15cqw; }
.col-cost { max-width: 12cqw; }
.summary :is(.col-tokens,.col-cost) :deep(.text-sm) { font-size: clamp(12px,1.08cqw,14px); }
.summary .col-tokens :deep(.usage-token-lines > div), .summary .col-cost :deep(.flex), .summary .col-tokens > :deep(.flex) { flex-wrap: wrap; }
.summary .col-tokens :deep(.usage-token-lines > div) { row-gap: 4px; }
@container (width >= 1080px) {
  :is(th,.summary td):first-child:not(.expand) { padding-left: clamp(10px,1cqw,16px); }
  th.expand, .summary .expand { padding-right: 6px; }
  .summary .col-tokens > :deep(.flex), .summary .col-cost :deep(.flex:not(:has([data-testid=long-context-billing-marker]))) { flex-wrap: nowrap; }
  .summary .col-user_agent, th.col-user_agent { max-width: 8cqw; }
}
@container (1080px <= width < 1210px) {
  .model-mark { width: 2.15em; border-radius: 7px; }
  table:has(.col-user_agent) :is(th,td):not(.expand) { padding-inline: 3px; }
  .summary .col-tokens > :deep(.flex), .summary .col-cost :deep(.flex) { gap: 2px; }
  .summary .col-tokens :deep(.usage-token-lines > div) { column-gap: 4px; }
  .summary .col-tokens :deep(.usage-token-lines > div > div) { gap: 2px; }
}
.summary .col-tokens :deep(.usage-token-lines > div:first-child span) { font-weight: 600; }
.summary .col-tokens :deep(.usage-token-lines > div + div) { font-size: .91em; }
.summary .col-cost :deep(.text-green-600) { color: var(--spend); font-weight: 750; letter-spacing: -.015em; }
.standard-cost { color: var(--mute); font-size: clamp(11px, .9cqw, 12.5px); }
.summary .col-latency :deep(.text-gray-400) { color: var(--mute); font-size: .94em; }
.summary .col-latency :deep(.grid) { font-size: clamp(12px,.96cqw,13.5px); line-height: 1.32; gap: 2px 13px; }
.summary .col-latency :deep(.tabular-nums) { font-weight: 600; }
.summary .col-latency :deep([aria-hidden=true]) { width: 3px; }
.expand { width: 30px; padding-inline: 0; }
.expand button {
  display: grid;
  place-items: center;
  width: 28px;
  height: 28px;
  border-radius: 8px;
  color: var(--mute);
  background: var(--tint);
}
.summary:hover .expand button { background: var(--v-panel); color: var(--v-focus); }
.summary .expand button[aria-expanded=true] { background: var(--v-focus); color: var(--v-panel); }
.expand button[aria-expanded=true] :deep(svg) { transform: rotate(180deg); }
@media (prefers-reduced-motion: no-preference) {
  .summary, .expand button { transition: background-color .15s, color .15s; }
  .expand button :deep(svg) { transition: transform .18s; }
}
.expanded td { padding: 0; }
dl {
  display: grid;
  gap: 16px;
  padding: 16px;
  grid-template-columns: repeat(auto-fit,minmax(150px,1fr));
  border-radius: 0 0 9px 9px;
  background: color-mix(in srgb, var(--highlight) 48%, var(--v-panel));
  box-shadow: inset 3px 0 var(--v-focus);
  font-size: var(--body);
  overflow-wrap: anywhere;
}
dl > div { min-width: 0; }
dt { color: var(--mute); font-size: var(--fine); margin-bottom: 5px; }
dd { font-weight: 550; }
dd :deep(.flex) { flex-wrap: wrap; }
@container (width < 1080px) {
  table, thead, tbody, .expanded, .expanded td { display: block; }
  thead tr { display: flex; gap: 16px; padding: 0 12px; background: var(--head); border-radius: 8px; }
  th { display: flex; align-items: center; height: 36px; padding: 0; }
  th:not(:has(button)) { display: none; }
  .summary {
    display: grid;
    grid-template-columns: repeat(12,minmax(0,1fr));
    gap: 12px 10px;
    align-items: center;
    padding: 15px 12px;
    border-bottom: 1px solid var(--rule);
  }
  .summary td, th.col-model { min-width: 0; max-width: none; border: 0; padding: 0; }
  .summary td { grid-column: span 3; font-size: 13px; overflow-wrap: anywhere; }
  .summary :is(.col-model,.col-endpoint) { grid-column: span 8; order: -3; }
  .summary .col-stream { order: -2; }
  .summary .expand { grid-column: 12; order: -1; justify-self: end; }
  .summary :is(.col-group,.col-reasoning_effort,.col-billing_mode) { grid-column: span 2; }
  .summary :is(.col-ip_address,.col-user_agent) { grid-column: 1 / -1; }
  .summary .col-tokens { grid-column: 1 / span 3; }
  .summary .col-latency { grid-column: span 4; }
  .summary .col-created_at { grid-column: span 2; }
  .summary :is(.col-tokens,.col-cost,.col-latency,.col-created_at) {
    align-self: start;
    border-top: 1px dashed var(--rule);
    padding-top: 9px;
  }
  .summary :where(td:not(.col-model,.col-stream)) .cell-label {
    display: block;
    margin-bottom: 4px;
    font-size: 11px;
    font-weight: 600;
  }
}
@container (570px <= width < 1080px) {
  .summary .col-ip_address:has(+ .col-user_agent) { grid-column: 1 / span 4; }
  .summary .col-ip_address + .col-user_agent { grid-column: span 8; }
}
@container (width < 570px) {
  .summary { padding: 13px 3px; gap: 9px 6px; }
  .summary td { font-size: 12px; }
  .summary :is(.col-model,.col-endpoint) { font-size: 14px; }
  .summary .expand { grid-row: 1; }
  .summary .col-stream { justify-self: center; }
  .model-cell { gap: 9px; }
  .summary.open { box-shadow: none; }
  .summary :is(.col-api_key,.col-reasoning_effort) { grid-column: span 7; }
  .summary .col-billing_mode { grid-column: span 5; order: 0; }
  .summary :is(.col-group,.col-cost) { grid-column: span 5; }
  .summary .col-created_at { grid-column: 1 / -1; display: flex; align-items: center; gap: 8px; }
  .summary .col-created_at .cell-label { margin: 0; }
  .col-created_at small { display: inline; margin-right: 3px; }
  .summary :is(.col-api_key,.col-group,.col-reasoning_effort,.col-ip_address,.col-user_agent,.col-billing_mode) { display: flex; gap: 5px; align-items: center; }
  .summary td:not(.col-model,.col-stream,.col-tokens,.col-cost,.col-latency) .cell-label { margin: 0; flex-shrink: 0; }
  .summary .col-user_agent :deep(span) { min-width: 0; }
  .summary .col-tokens { grid-column: 1 / span 7; }
  .summary:not(:has(.col-tokens)) .col-cost { grid-column: 1 / -1; }
  .summary .col-latency { grid-column: 1 / -1; }
  .summary .col-latency .cell-label { display: none; }
  .summary .col-latency :deep(.grid) { width: 100%; grid-template-columns: auto 1fr auto 1fr; column-gap: 6px; row-gap: 4px; }
  dl { grid-template-columns: repeat(2,minmax(0,1fr)); grid-auto-flow: dense; padding: 12px; gap: 12px 9px; }
  .field-endpoint, .field-user_agent, .field-created_at { grid-column: 1/-1; }
}
@container (width < 320px) {
  .summary .col-latency :deep(.grid) { grid-template-columns: max-content auto; column-gap: 12px; }
  .summary :is(.col-api_key,.col-group,.col-reasoning_effort,.col-billing_mode) { display: block; }
  .summary .col-cost :deep(.flex) { gap: 3px; }
}
</style>
