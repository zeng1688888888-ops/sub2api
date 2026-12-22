<template>
  <section class="pixel-trends">
    <div class="pixel-row px-toolbar">
      <h2 class="pixel-heading">{{ t('velora.trend', { metric: t(metrics[metric]) }) }}</h2>
      <div class="pixel-switch">
        <button
          v-for="(label, key) in metrics"
          :key="key"
          :aria-pressed="metric === key"
          @click="metric = key"
        >
          {{ t(label) }}
        </button>
      </div>
      <div class="pixel-row trend-range">
        <div class="model-picker">
          <Select
            :model-value="model || null"
            :options="options"
            searchable
            :aria-label="t('dashboard.model')"
            @update:model-value="emit('select', typeof $event === 'string' ? $event : undefined)"
          />
        </div>
        <div class="pixel-switch">
          <button
            v-for="unit in units"
            :key="unit"
            :aria-pressed="granularity === unit"
            @click="emit('unit', unit)"
          >
            {{ t(`dashboard.${unit}`) }}
          </button>
        </div>
        <slot />
      </div>
    </div>
    <div class="px-charts">
      <section class="card px-line">
        <div class="pixel-row">
          <h3 class="pixel-heading" :title="modelLabel">{{ modelLabel }}</h3>
          <span>{{ metricLabel }}</span>
          <strong>{{ loading ? '—' : metricValue(total, metric) }}</strong>
        </div>
        <div class="canvas-box">
          <LoadingSpinner v-if="loading" />
          <span v-else-if="!trend.length">{{ t('dashboard.noDataAvailable') }}</span>
          <Line v-else :data="chart" :options="chartOptions" :aria-label="`${modelLabel} · ${metricLabel}`" />
        </div>
        <footer class="pixel-row">
          <span>{{ start.slice(5) }} – {{ end.slice(5) }} · {{ t(`dashboard.${granularity}`) }}</span>
          <button class="pixel-link" :disabled="loading || !trend.length" @click="show('trend')">
            {{ t('pixel.points') }} ›
          </button>
        </footer>
      </section>
      <section class="card px-models">
        <header class="pixel-row">
          <h3 class="pixel-heading">{{ t('pixel.modelDetail') }}</h3>
          <button class="pixel-link" :disabled="loading || !rows.length" @click="show('models')">
            {{ t('pixel.detail') }} ›
          </button>
        </header>
        <div class="model-caption">
          <span>{{ t('dashboard.model') }}</span
          ><span>{{ metricLabel }}</span
          ><span>%</span>
        </div>
        <div v-if="loading || !rows.length" class="canvas-box">
          <LoadingSpinner v-if="loading" /><span v-else>{{ t('dashboard.noDataAvailable') }}</span>
        </div>
        <button
          v-for="(row, i) in loading ? [] : shares.slice(0, 5)"
          :key="row.model"
          class="model-line"
          :title="row.model"
          :aria-pressed="model === row.model"
          @click="emit('select', model === row.model ? undefined : row.model)"
        >
          <span class="flex min-w-0 items-center gap-1.5"
            ><ModelIcon :model="row.model" size="15px" /><span class="truncate">{{ row.model }}</span></span
          >
          <b>{{ metricValue(row.value, metric) }}</b
          ><span>{{ row.percent }}</span>
          <i><em :style="{ width: row.share + '%', backgroundColor: colors[i] }" /></i>
        </button>
        <p v-if="!loading && rows.length && !shares.length" class="py-8 text-center">
          {{ metricValue(0, metric) }}
        </p>
      </section>
    </div>
    <BaseDialog
      :show="!!dialog"
      :title="t(dialog === 'trend' ? 'pixel.points' : 'pixel.modelDetail')"
      width="wide"
      trap-focus
      @close="hide"
    >
      <div class="pixel-row mb-3 text-xs">
        <button v-if="date" class="pixel-link" @click="show('trend')">‹ {{ t('common.back') }}</button>
        <span>{{ date || `${start} – ${end}` }}</span
        ><b class="break-all">{{ modelLabel }}</b>
      </div>
      <div class="overflow-auto" style="max-height: 55vh">
        <div v-if="detailLoading" class="p-5"><LoadingSpinner /></div>
        <div v-else-if="failed" role="alert" class="p-4 text-sm">
          {{ t('usage.statsUnavailable') }}
          <button class="pixel-link" @click="showDay(date)">{{ t('pixel.retry') }}</button>
        </div>
        <table v-else class="px-detail-table">
          <thead>
            <tr>
              <th>{{ t(dialog === 'trend' ? 'pixel.time' : 'dashboard.model') }}</th>
              <th>{{ t('dashboard.requests') }}</th>
              <th>Token</th>
              <th>{{ t('usage.standardCost') }}</th>
              <th>{{ t('dashboard.actualCost') }}</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="row in details" :key="'date' in row ? row.date : row.model">
              <td v-if="'model' in row">
                <div class="flex items-center gap-2">
                  <ModelIcon :model="row.model" size="15px" />{{ row.model }}
                </div>
              </td>
              <td v-else-if="granularity === 'day'">
                <button class="pixel-link" @click="showDay(row.date)">{{ row.date }} ›</button>
              </td>
              <td v-else>{{ row.date }}</td>
              <td>{{ row.requests.toLocaleString() }}</td>
              <td :title="String(row.total_tokens)">{{ tokenCount(row.total_tokens) }}</td>
              <td>{{ cost(row.cost) }}</td>
              <td>
                <b>{{ cost(row.actual_cost) }}</b>
              </td>
            </tr>
          </tbody>
          <tfoot v-if="details.length">
            <tr>
              <th colspan="4">{{ t('common.total') }}</th>
              <th>{{ cost(details.reduce((sum, r) => sum + r.actual_cost, 0)) }}</th>
            </tr>
          </tfoot>
        </table>
        <p v-if="!detailLoading && !failed && !details.length" class="p-5 text-center">
          {{ t('dashboard.noDataAvailable') }}
        </p>
      </div>
    </BaseDialog>
  </section>
</template>
<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { Line } from 'vue-chartjs'
import {
  Chart,
  CategoryScale,
  LinearScale,
  LineElement,
  PointElement,
  Tooltip,
  Filler,
  type ChartOptions,
  type ScriptableContext,
} from 'chart.js'
import { usageAPI, type TrendParams } from '@/api/usage'
import type { ModelStat, TrendDataPoint } from '@/types'
import { isDark } from '@/composables/appearance'
import Select from '@/components/common/Select.vue'
import LoadingSpinner from '@/components/common/LoadingSpinner.vue'
import BaseDialog from '@/components/common/BaseDialog.vue'
import ModelIcon from '@/components/common/ModelIcon.vue'
import { metrics, modelShares, metricValue, trendSeries, type UsageMetric } from '../dashboard/usageMetrics'
import { cost, tokenCount } from '../usage/historyMetrics'
Chart.register(CategoryScale, LinearScale, LineElement, PointElement, Tooltip, Filler)
const props = defineProps<{
  start: string
  end: string
  granularity: string
  trend: TrendDataPoint[]
  models: ModelStat[]
  loading: boolean
  model?: string
  modelNames?: string[]
  filters?: TrendParams
}>()
const emit = defineEmits<{ select: [model?: string]; unit: [granularity: 'day' | 'hour'] }>()
const { t } = useI18n()
const units = ['day', 'hour'] as const
const colors = ['#8861ee', '#fc8a6b', '#3abbb0', '#6291f1', '#ed77ac']
const metric = ref<UsageMetric>('actual_cost')
const metricLabel = computed(() =>
  t(metric.value === 'actual_cost' ? 'dashboard.actualCost' : metrics[metric.value]),
)
const modelLabel = computed(() => props.model || t('admin.usage.allModels'))
const options = computed(() => {
  const values = new Set([...(props.modelNames ?? []), ...props.models.map((m) => m.model)])
  if (props.model) values.add(props.model)
  return [
    { label: t('admin.usage.allModels'), value: null },
    ...[...values].filter(Boolean).map((value) => ({ label: value, value })),
  ]
})
const rows = computed(() => props.models.filter((row) => !props.model || row.model === props.model))
const shares = computed(() => modelShares(rows.value, metric.value))
const total = computed(() => props.trend.reduce((sum, row) => sum + row[metric.value], 0))
const points = computed(() =>
  trendSeries(props.trend, metric.value, props.start, props.end, props.granularity === 'hour'),
)
const chart = computed(() => ({
  labels: points.value.map((p) => p.date.slice(5).replace('-', '/')),
  datasets: [
    {
      label: `${modelLabel.value} · ${metricLabel.value}`,
      data: points.value.map((p) => p.value),
      borderColor: isDark.value ? '#c3a3ff' : '#7452dc',
      backgroundColor: ({ chart }: ScriptableContext<'line'>) => {
        const area = chart.chartArea
        if (!area) return 'transparent'
        const fill = chart.ctx.createLinearGradient(0, area.top, 0, area.bottom)
        fill.addColorStop(0, '#9866ff61')
        fill.addColorStop(1, '#be97ff08')
        return fill
      },
      fill: true,
      tension: 0.35,
      pointStyle: 'rect' as const,
      pointRadius: points.value.length > 40 ? 0 : 4,
      pointHoverRadius: 6,
      pointHitRadius: 10,
      pointBackgroundColor: isDark.value ? '#27253f' : '#ffffff',
      borderWidth: 2.5,
    },
  ],
}))
const chartOptions = computed<ChartOptions<'line'>>(() => {
  const color = isDark.value ? '#c2bde6' : '#776e97'
  return {
    responsive: true,
    maintainAspectRatio: false,
    animation: false,
    interaction: { mode: 'index', intersect: false },
    onClick: (_, elements) => {
      const point = points.value[elements[0]?.index]
      if (point && props.granularity === 'day') showDay(point.date)
    },
    plugins: {
      legend: { display: false },
      tooltip: {
        backgroundColor: '#292449f5',
        cornerRadius: 7,
        padding: 12,
        boxPadding: 5,
        titleColor: '#d7cbff',
        callbacks: {
          label: (ctx) => `${ctx.dataset.label} · ${metricValue(ctx.parsed.y ?? 0, metric.value)}`,
        },
      },
    },
    scales: {
      x: {
        grid: { display: false },
        border: { display: false },
        ticks: { color, maxRotation: 0, maxTicksLimit: 7, font: { size: 11 }, padding: 6 },
      },
      y: {
        beginAtZero: true,
        grid: { color: '#9180d32b' },
        border: { display: false, dash: [3, 3] },
        ticks: {
          color,
          maxTicksLimit: 6,
          precision: metric.value === 'actual_cost' ? undefined : 0,
          font: { size: 11 },
          callback: (value) => metricValue(Number(value), metric.value),
        },
      },
    },
  }
})
const dialog = ref<'trend' | 'models' | null>(null)
const date = ref('')
const dayModels = ref<ModelStat[]>([])
const detailLoading = ref(false)
const failed = ref(false)
const details = computed<(TrendDataPoint | ModelStat)[]>(() =>
  dialog.value === 'trend' ? props.trend : date.value ? dayModels.value : rows.value,
)
let requestId = 0
function show(type: typeof dialog.value) {
  requestId++
  detailLoading.value = failed.value = false
  date.value = ''
  dialog.value = type
}
function hide() {
  show(null)
}
watch(() => [props.model, props.start, props.end, props.granularity, props.filters], hide)
async function showDay(day: string) {
  show('models')
  const id = requestId
  date.value = day
  dayModels.value = []
  detailLoading.value = true
  try {
    const result = await usageAPI.getDashboardModels({
      ...props.filters,
      start_date: day,
      end_date: day,
      model: props.model,
      model_source: 'requested',
    })
    if (id === requestId) dayModels.value = result.models ?? []
  } catch {
    if (id === requestId) failed.value = true
  } finally {
    if (id === requestId) detailLoading.value = false
  }
}
</script>
<style scoped>
.pixel-trends {
  min-width: 0;
}
.px-toolbar {
  margin: 0 0 12px;
}
.px-toolbar h2 {
  margin-right: auto;
}
.model-picker {
  width: clamp(120px, 14vw, 216px);
  max-width: 100%;
}
.model-picker :deep(.select-trigger) {
  height: 36px;
  min-height: 0;
  padding: 5px 10px;
  font-size: 12px;
}
.px-charts {
  display: grid;
  grid-template-columns: minmax(0, 1.46fr) minmax(295px, 1fr);
  gap: var(--px-gap);
}
.px-charts .card {
  padding: clamp(14px, 1.4vw, 22px);
  font-size: 13px;
  min-width: 0;
}
.px-charts h3 {
  font-size: 15px;
  min-width: 0;
  overflow-wrap: anywhere;
}
.px-charts strong {
  font-size: 24px;
  font-weight: 750;
  letter-spacing: -.025em;
  margin-left: auto;
}
.px-line {
  display: flex;
  flex-direction: column;
}
.px-line span,
.model-caption,
.model-line > span:last-of-type {
  color: var(--px-muted);
}
.canvas-box {
  flex: 1;
  display: grid;
  place-items: center;
  min-height: 184px;
  height: 0;
  min-width: 0;
  position: relative;
  margin: 12px 0;
}
.canvas-box canvas {
  position: absolute;
  inset: 0;
}
.px-line footer {
  border-top: 1px dashed var(--v-line);
  padding-top: 10px;
  justify-content: space-between;
}
.px-models header {
  justify-content: space-between;
  min-height: 32px;
  margin-bottom: 11px;
}
.model-line,
.model-caption {
  display: grid;
  grid-template-columns: minmax(0, 1fr) auto 48px;
  text-align: right;
  gap: 4px 8px;
  width: 100%;
}
.model-caption {
  font-size: 12px;
  font-weight: 600;
  border-block: 1px solid var(--px-rule);
  padding-block: 5px;
}
.model-caption span:first-child,
.model-line span:first-child {
  text-align: left;
}
.model-line {
  margin-top: 10px;
  align-items: center;
  font-weight: 500;
  border-radius: 4px;
}
.model-line:is(:hover,[aria-pressed=true]) {
  color: var(--v-focus);
  background: var(--px-wash);
  box-shadow: 0 0 0 4px var(--px-wash);
}
.model-line i {
  grid-column: 1/-1;
  height: 6px;
  background: var(--px-rule);
  border-radius: 2px;
  overflow: hidden;
}
.model-line em {
  display: block;
  height: 100%;
  background-image: repeating-linear-gradient(90deg, transparent 0 9px, var(--v-panel) 9px 10px);
  box-shadow: inset 0 -2px #251a5317;
}
.px-detail-table {
  font-size: 13px;
  text-align: right;
  width: 100%;
  white-space: nowrap;
}
.px-detail-table :is(th, td) {
  padding: 12px 9px;
  border-bottom: 1px solid var(--px-rule);
}
.px-detail-table th {
  background: var(--px-wash);
}
.px-detail-table :is(th, td):first-child {
  text-align: left;
}
@media (max-width: 900px) {
  .px-charts {
    grid-template-columns: minmax(0, 1fr);
  }
  .canvas-box {
    min-height: 200px;
  }
}
@media (max-width: 800px) {
  .trend-range {
    width: 100%;
    gap: 6px;
  }
  .model-picker { flex: 1; min-width: 90px; }
  .model-picker :deep(.select-trigger) { padding-inline: 7px; }
  .px-toolbar { gap: 9px; }
  .px-charts strong { font-size: 20px; }
  .px-charts .pixel-link, .px-charts .card { font-size: 12px; }
  .px-line footer { gap: 4px; }
}
@media (max-width: 375px) {
  .trend-range :deep(.pixel-switch button) { padding-inline: 5px; }
}
</style>
