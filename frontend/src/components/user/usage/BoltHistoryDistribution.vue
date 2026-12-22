<template>
  <section class="card bolt-panel distribution" :data-dimension="dimension" @keydown.esc="selected = null">
    <div class="bolt-head">
      <h3>
        <svg v-if="dimension === 'model'" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linejoin="round" aria-hidden="true">
          <path d="M10 3a9 9 0 1 0 11 11H10Z M14 2.5a9 9 0 0 1 7.5 7.5H14Z" />
        </svg>
        <Icon v-else :name="dimension === 'group' ? 'users' : 'terminal'" />
        {{ t(titles[dimension]) }}
      </h3>
      <div class="history-switch" role="group" :aria-label="t(titles[dimension])">
        <button v-for="(label, key) in metrics" :key="key" type="button" :aria-pressed="metric === key"
          @click="metric = key">{{ t(label) }}</button>
      </div>
    </div>
    <div v-if="loading || !rows.length" class="history-empty">
      <LoadingSpinner v-if="loading" />
      <span v-else>{{ t('dashboard.noDataAvailable') }}</span>
    </div>
    <div v-else class="distribution-body" @pointerleave="hovered = null">
      <div class="distribution-ring" aria-hidden="true" @pointerleave="hovered = null">
        <svg viewBox="-55 -55 110 110">
          <circle r="41" fill="none" stroke="var(--tint)" stroke-width="16" />
          <circle v-for="row in rows" :key="row.id" r="41" fill="none" pathLength="100"
            :stroke="row.color" :stroke-width="focusRow === row ? 19 : 16" :opacity="focusRow && focusRow !== row ? .45 : 1"
            :stroke-dasharray="`${row.arc} ${100 - row.arc}`" :stroke-dashoffset="-row.offset"
            @pointerenter="hovered = row.id" @click="toggle(row.id)">
            <title>{{ row.name }} · {{ row.percent }}</title>
          </circle>
        </svg>
        <div class="ring-label">
          <b>{{ focusRow ? focusRow.percent : tokenCount(totalRequests) }}</b>
          <small>{{ focusRow ? focusRow.name : t('dashboard.requests') }}</small>
        </div>
      </div>
      <div class="ranking">
        <div class="distribution-head">
          <span>{{ t(dimensions[dimension]) }}</span>
          <span>{{ t('dashboard.requests') }}</span>
          <span>{{ t('dashboard.tokens') }}</span>
          <span>{{ t('usage.actualCost') }}</span>
          <span>{{ t('usage.standardCost') }}</span>
          <span>{{ t('dashboard.share') }}</span>
        </div>
        <button v-for="row in rows" :key="row.id" class="distribution-row" type="button"
          :class="{ active: focusRow === row }" :aria-expanded="selected === row.id"
          @pointerenter="hovered = row.id" @pointerleave="hovered = null" @click="toggle(row.id)">
          <span class="name" :title="row.name">
            <i :style="{ background: row.color }" />
            <ModelIcon v-if="dimension === 'model'" :model="row.name" size="1.2em" />
            <span>{{ row.name }}</span>
          </span>
          <span><small>{{ t('dashboard.requests') }}</small>{{ row.requests.toLocaleString() }}</span>
          <span :title="row.total_tokens.toLocaleString()"><small>{{ t('dashboard.tokens') }}</small>{{ tokenCount(row.total_tokens) }}</span>
          <span class="actual"><small>{{ t('usage.actualCost') }}</small>{{ amount(row.actual_cost) }}</span>
          <span class="standard"><small>{{ t('usage.standardCost') }}</small>{{ amount(row.cost) }}</span>
          <b>{{ row.percent }}</b>
        </button>
      </div>
    </div>
    <div v-if="detail" class="breakdown" aria-live="polite">
      <header>
        <b>{{ detail.name }}</b>
        <button type="button" :aria-label="t('common.close')" @click="selected = null"><Icon name="x" size="sm" /></button>
      </header>
      <div>{{ t('dashboard.requests') }}<b>{{ detail.requests.toLocaleString() }}</b></div>
      <div>{{ t('dashboard.tokens') }}<b>{{ detail.total_tokens.toLocaleString() }}</b></div>
      <div>{{ t('usage.history.spent') }}<b>{{ cost(detail.actual_cost, 6) }}</b></div>
      <div>{{ t('usage.standardCost') }}<b>{{ cost(detail.cost, 6) }}</b></div>
    </div>
  </section>
</template>

<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import LoadingSpinner from '@/components/common/LoadingSpinner.vue'
import Icon from '@/components/icons/Icon.vue'
import ModelIcon from '@/components/common/ModelIcon.vue'
import type { ModelStat, GroupStat, EndpointStat } from '@/types'
import { cost, tokenCount } from './historyMetrics'

const dimensions = { model: 'usage.model', group: 'dashboard.group', endpoint: 'usage.endpoint' } as const
const titles = { model: 'dashboard.modelDistribution', group: 'dashboard.groupDistribution', endpoint: 'usage.endpointDistribution' } as const
const metrics = { tokens: 'admin.dashboard.metricTokens', actual_cost: 'admin.dashboard.metricActualCost' } as const
const props = defineProps<{
  dimension: keyof typeof dimensions
  stats: (ModelStat | GroupStat | EndpointStat)[]
  loading: boolean
}>()
const metric = defineModel<keyof typeof metrics>('metric', { required: true })
const { t } = useI18n()
const selected = ref<string | null>(null)
const hovered = ref<string | null>(null)
const colors = ['#8e61f2','#b7e64b','#ff956e','#7098fd','#4fcac0','#ea79bb','#ffca67','#8493ba']
const totalRequests = computed(() => props.stats.reduce((sum, row) => sum + row.requests, 0))
const amount = (n: number) => cost(n, n >= 1 ? 2 : 3)
const rows = computed(() => {
  const key = metric.value === 'tokens' ? 'total_tokens' : 'actual_cost'
  const total = props.stats.reduce((sum, row) => sum + row[key], 0)
  let offset = 0
  return [...props.stats].sort((a, b) => b[key] - a[key]).map((row, i) => {
    const name = 'model' in row ? row.model : 'endpoint' in row ? row.endpoint : row.group_name || t('dashboard.noGroup')
    const id = 'group_id' in row ? String(row.group_id) : name
    const share = total > 0 ? row[key] / total * 100 : 0
    const gap = share >= 100 ? 0 : Math.min(.6, share * .15)
    const start = offset + gap / 2
    offset += share
    return {
      ...row, id, name, offset: start, arc: share - gap,
      color: colors[i] ?? `hsl(${i * 137.5 % 360} 65% 60%)`,
      percent: share > 0 && share < .1 ? '<0.1%' : `${+share.toFixed(1)}%`,
    }
  })
})
function toggle(id: string) { selected.value = selected.value === id ? null : id }
watch([metric, () => props.stats], () => { selected.value = null; hovered.value = null })
const detail = computed(() => rows.value.find(row => row.id === selected.value))
const focusRow = computed(() => rows.value.find(row => row.id === hovered.value) ?? detail.value)
</script>

<style scoped>
.distribution { container-type: inline-size; }
.distribution-body { display: grid; flex: 1; align-items: center; grid-template-columns: 23% minmax(0,1fr); gap: 2%; padding-top: 14px; }
.distribution-ring { display: grid; position: relative; place-items: center; }
.distribution-ring svg { width: 100%; max-width: 175px; transform: rotate(-90deg); }
.distribution-ring circle { transition: opacity .15s, stroke-width .15s; cursor: pointer; }
.ring-label { position: absolute; width: 54%; max-width: 94px; text-align: center; pointer-events: none; }
.ring-label b { font-size: clamp(14px, 3.1cqw, 25px); }
.ring-label small { display: block; font-size: var(--fine); color: var(--mute); overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.ranking { max-height: calc(var(--row) * 6); overflow-y: auto; scrollbar-width: thin; }
.distribution-head, .distribution-row {
  display: grid;
  grid-template-columns: minmax(0,1fr) 10% 15% 14% 14% 12%;
  text-align: right;
  gap: 3px;
  align-items: center;
  width: 100%;
  overflow-wrap: anywhere;
}
.distribution-head > :first-child, .name { text-align: left; }
.distribution-head { position: sticky; top: 0; background: var(--v-panel); color: var(--mute); font-size: var(--fine); min-height: 30px; font-weight: 600; }
.distribution-row { font-size: clamp(12px,2.05cqw,14px); min-height: var(--row); outline-offset: -2px; border-top: 1px solid var(--rule); }
.distribution-row:hover, .distribution-row.active { background: var(--tint); }
.distribution-row small { display: none; color: var(--mute); font-size: 11px; }
.name { display: flex; align-items: center; gap: 5px; min-width: 0; }
.name i { width: 8px; height: 8px; flex: none; border-radius: 3px; }
.actual { color: var(--spend); font-weight: 600; }
.standard { color: var(--mute); }
.breakdown {
  display: grid;
  grid-template-columns: repeat(4,minmax(0,1fr));
  gap: 8px;
  background: var(--tint);
  font-size: var(--fine);
  color: var(--mute);
  border-radius: 10px;
  padding: 11px;
  margin-top: 8px;
  overflow-wrap: anywhere;
}
.breakdown b { color: var(--v-ink); display: block; font-size: var(--body); }
.breakdown header { grid-column: 1 / -1; display: flex; align-items: center; justify-content: space-between; gap: 10px; }
.breakdown button { padding: 3px; }
@container (465px <= width < 590px) {
  .distribution-body { grid-template-columns: 20% minmax(0,1fr); }
  .distribution-head, .distribution-row {
    grid-template-columns: minmax(0,1fr) 9% 15% 12.5% 12.5% 11%;
    font-size: 11.5px;
  }
  .name { gap: 3px; }
}
@container (width < 465px) {
  .distribution-body { grid-template-columns: minmax(0,1fr); gap: 8px; }
  .distribution-ring svg { width: 110px; }
  .ring-label { max-width: 62px; }
}
@container (width < 435px) {
  .distribution-head { display: none; }
  .distribution-row { grid-template-columns: repeat(4,minmax(0,1fr)); padding: 9px 0; gap: 5px; }
  .distribution-row small { display: block; }
  .distribution-row .name { grid-column: 1 / 4; font-weight: 650; }
  .distribution-row b { grid-row: 1; grid-column: 4; }
  .distribution-row > :nth-child(2) { text-align: left; }
  .breakdown { grid-template-columns: 1fr 1fr; }
  .ranking { max-height: 375px; }
}
</style>
