<template>
  <section class="card bolt-panel history-trend">
    <div class="bolt-head">
      <h3><Icon name="trendingUp" :stroke-width="2.3" />{{ t('dashboard.tokenUsageTrend') }}</h3>
      <div class="history-switch" role="group" :aria-label="t('dashboard.granularity')">
        <span class="grain-label">{{ t('dashboard.granularity') }}</span>
        <button v-for="unit in units" :key="unit" type="button" :aria-pressed="unit === granularity"
          @click="unit !== granularity && emit('change', unit)">{{ t(`dashboard.${unit}`) }}</button>
      </div>
    </div>
    <div v-if="loading || !trend.length" class="history-empty">
      <LoadingSpinner v-if="loading" />
      <span v-else>{{ t('dashboard.noDataAvailable') }}</span>
    </div>
    <template v-else>
      <div class="legend" role="group" :aria-label="t('usage.tokenDetails')">
        <button v-for="item in series" :key="item.key" type="button" :aria-pressed="visible.has(item.key)"
          :style="{ '--color': item.color }" :disabled="visible.size === 1 && visible.has(item.key)"
          @click="toggle(item.key)"><i aria-hidden="true" />{{ t(item.label) }}</button>
      </div>
      <div ref="plot" class="plot">
        <div class="absolute inset-0">
          <Line :data="data" :options="options" :plugins="[peakLabel]" :aria-label="t('dashboard.tokenUsageTrend')" />
        </div>
      </div>
    </template>
  </section>
</template>

<script setup lang="ts">
import { computed, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import { Line } from 'vue-chartjs'
import { useElementSize, usePreferredReducedMotion } from '@vueuse/core'
import { Chart as ChartJS, CategoryScale, LinearScale, PointElement, LineElement, Tooltip, Filler,
  type ChartOptions, type Plugin, type ScriptableContext } from 'chart.js'
import LoadingSpinner from '@/components/common/LoadingSpinner.vue'
import Icon from '@/components/icons/Icon.vue'
import type { TrendDataPoint } from '@/types'
import { formatCompactNumber } from '@/utils/format'
import { cost } from './historyMetrics'

ChartJS.register(CategoryScale, LinearScale, PointElement, LineElement, Tooltip, Filler)
const props = defineProps<{ trend: TrendDataPoint[]; loading: boolean; granularity: 'hour' | 'day' }>()
const emit = defineEmits<{ change: [unit: 'hour' | 'day'] }>()
const { t } = useI18n()
const units = ['hour', 'day'] as const
const series = [
  { key: 'input_tokens', label: 'usage.in', color: '#d7ff3c' },
  { key: 'output_tokens', label: 'usage.out', color: '#c7a3ff' },
  { key: 'cache_creation_tokens', label: 'usage.history.cacheWrite', color: '#ffb777' },
  { key: 'cache_read_tokens', label: 'usage.cacheReadTokensLabel', color: '#57dbd3' },
  { key: 'hit', label: 'usage.history.hitRate', color: '#ffa9cb' },
] as const
type SeriesKey = typeof series[number]['key']
const visible = ref(new Set<SeriesKey>(series.map(item => item.key)))
function toggle(key: SeriesKey) {
  if (visible.value.has(key)) visible.value.delete(key)
  else visible.value.add(key)
}
const motion = usePreferredReducedMotion()
const plot = ref<HTMLElement>()
const { width } = useElementSize(plot)

function value(row: TrendDataPoint, key: SeriesKey) {
  if (key !== 'hit') return row[key]
  const total = row.input_tokens + row.cache_creation_tokens + row.cache_read_tokens
  return total > 0 ? row.cache_read_tokens * 100 / total : 0
}

// Cache one repeating gradient strip per chart rather than painting the entire fill on every hover.
let texture: { key: string; fill: CanvasPattern | CanvasGradient } | undefined
function fillFor(color: string) {
  return ({ chart }: ScriptableContext<'line'>) => {
    if (!chart.chartArea) return 'transparent'
    const { top, bottom } = chart.chartArea
    const key = `${color}-${top}-${bottom}`
    if (texture?.key === key) return texture.fill
    const tile = document.createElement('canvas')
    tile.width = 6
    tile.height = chart.height
    const ctx = tile.getContext('2d')
    if (!ctx) return 'transparent'
    const gradient = ctx.createLinearGradient(0, top, 0, bottom)
    gradient.addColorStop(0, color + '66')
    gradient.addColorStop(1, color + '04')
    ctx.fillStyle = gradient
    ctx.fillRect(0, 0, tile.width, tile.height)
    ctx.fillStyle = color + '34'
    for (let y = 0; y < tile.height; y += 6) ctx.fillRect(2, y, 1.5, 1.5)
    texture = { key, fill: chart.ctx.createPattern(tile, 'repeat') ?? gradient }
    return texture.fill
  }
}

const data = computed(() => {
  const active = series.filter(s => visible.value.has(s.key))
  return {
    labels: props.trend.map(row => row.date),
    datasets: active.map(({ key, label, color }, i) => ({
      label: t(label),
      data: props.trend.map(row => value(row, key)),
      yAxisID: key === 'hit' ? 'percent' : 'y',
      borderColor: color,
      borderWidth: i === 0 ? 2.8 : 2,
      borderDash: key === 'hit' ? [5, 5] : [],
      backgroundColor: i === 0 ? fillFor(color) : color,
      fill: i === 0,
      cubicInterpolationMode: 'monotone' as const,
      pointBackgroundColor: '#24222e',
      pointBorderColor: color,
      pointBorderWidth: 1.7,
      pointRadius: props.trend.length < 10 || (i === 0 && props.trend.length <= 48) ? 2.5 : 0,
      pointHoverRadius: 4,
    })),
  }
})

const options = computed<ChartOptions<'line'>>(() => ({
  responsive: true,
  maintainAspectRatio: false,
  animation: { duration: motion.value === 'reduce' ? 0 : 240 },
  interaction: { mode: 'index', intersect: false },
  layout: { padding: { top: 20, right: 5 } },
  plugins: {
    legend: { display: false },
    tooltip: {
      backgroundColor: '#312f3d', borderColor: '#696477', borderWidth: 1, padding: 11,
      callbacks: {
        label: ctx => {
          const n = ctx.parsed.y ?? 0
          return `${ctx.dataset.label}: ${ctx.dataset.yAxisID === 'percent' ? n.toFixed(1) + '%' : n.toLocaleString()}`
        },
        footer: items => {
          const row = props.trend[items[0]?.dataIndex]
          return row ? `${t('usage.actualCost')} ${cost(row.actual_cost)} / ${t('usage.standardCost')} ${cost(row.cost)}` : ''
        },
      },
    },
  },
  scales: {
    x: {
      grid: { display: false }, border: { color: '#ffffff28' },
      ticks: {
        color: '#d5d4df', maxRotation: 0, padding: 6, font: { size: 11 },
        maxTicksLimit: Math.max(3, Math.min(9, Math.floor(width.value / 65))),
        callback: v => {
          const date = props.trend[Number(v)]?.date ?? ''
          const day = date.slice(5, 10).replace('-', '/')
          if (props.granularity === 'day') return day
          const hour = date.slice(11, 16)
          return props.trend[0]?.date.slice(0, 10) === props.trend.at(-1)?.date.slice(0, 10) ? hour : [day, hour]
        },
      },
    },
    y: {
      display: visible.value.size > 1 || !visible.value.has('hit'), beginAtZero: true,
      border: { display: false, dash: [3, 4] }, grid: { color: '#ffffff29', drawTicks: false },
      ticks: { precision: 0, maxTicksLimit: 5, font: { size: 11 }, padding: 7, color: '#cdccde',
        callback: v => formatCompactNumber(Number(v)).replace(/\.0([KMB])$/, '$1') },
    },
    percent: {
      display: visible.value.has('hit'), position: 'right', min: 0, max: 100,
      border: { display: false }, grid: { drawOnChartArea: false },
      ticks: { color: '#ffa9cb', stepSize: 25, font: { size: 11 }, callback: v => `${v}%` },
    },
  },
}))

const peakLabel: Plugin<'line'> = {
  id: 'history-peak',
  afterDatasetsDraw(chart) {
    const first = chart.data.datasets[0]
    if (!first?.data.length || chart.getActiveElements().length) return
    const index = first.data.reduce<number>((best, v, i) => Number(v) > Number(first.data[best]) ? i : best, 0)
    const peak = Number(first.data[index])
    const point = chart.getDatasetMeta(0).data[index]
    if (!point || peak <= 0) return
    const { ctx } = chart
    const label = first.yAxisID === 'percent' ? peak.toFixed(1) + '%' : formatCompactNumber(peak)
    ctx.save()
    ctx.font = 'bold 11px Arial, sans-serif'
    const w = ctx.measureText(label).width + 14
    const x = Math.min(chart.width - w, Math.max(0, point.x - w / 2))
    const y = Math.max(0, point.y - 27)
    ctx.fillStyle = String(first.borderColor)
    ctx.beginPath()
    ctx.arc(point.x, point.y, 4, 0, Math.PI * 2)
    ctx.fill()
    ctx.beginPath()
    ctx.roundRect(x, y, w, 18, 5)
    ctx.fill()
    ctx.fillStyle = '#19181e'
    ctx.fillText(label, x + 7, y + 13)
    ctx.restore()
  },
}
</script>

<style scoped>
.bolt-panel.history-trend {
  position: relative;
  isolation: isolate;
  overflow: hidden;
  color: #faf9ff;
  background: radial-gradient(130% 135% at 100% -25%, #45385c, #2b2738 28%, transparent 61%), linear-gradient(118deg,#22212a,#191922);
}
.history-trend::before {
  content: '';
  position: absolute;
  z-index: -1;
  inset: 0;
  background: radial-gradient(#c8a4ff84 1px, transparent 1.25px) 0 0 / 8px 8px;
  mask-image: radial-gradient(65% 90% at 92% -5%, black, transparent 79%);
}
.history-trend .bolt-head svg { color: var(--v-pop); }
.history-trend .history-switch { background: #2c2b37; border-color: #5b5969; }
.grain-label { padding-inline: 5px; font-size: var(--fine); color: #dedce7; }
.history-trend .history-switch button { color: #dedce7; }
.history-trend .history-switch [aria-pressed=true] { background: var(--v-pop); color: #19191d; }
.legend { display: flex; flex-wrap: wrap; gap: 0 clamp(10px,1.35vw,24px); margin: 9px 0 5px; }
.legend button { display: flex; align-items: center; gap: 6px; min-height: 26px; color: #eae9f0; font-size: var(--fine); }
.legend i { width: 15px; height: 3px; border-radius: 4px; background: var(--color); position: relative; }
.legend button:not(:last-child) i::before {
  content: ''; position: absolute; left: 4px; top: -2px; width: 7px; height: 7px; border-radius: 50%;
  background: #1d1c25; border: 1.8px solid var(--color);
}
.legend button:last-child i { background: repeating-linear-gradient(90deg,var(--color) 0 4px,transparent 4px 6px); }
.legend button[aria-pressed=false] { color: #aaa9b8; text-decoration: line-through; }
.legend button[aria-pressed=false] i { opacity: .5; }
.plot { position: relative; flex: 1; min-height: clamp(186px,15.4vw,247px); margin: 0 -4px -5px -6px; }
@media (max-width: 900px) {
  .legend { column-gap: 9px; }
  .legend button { gap: 4px; }
  .legend button i { width: 7px; height: 7px; border-radius: 50%; }
  .legend button i::before { display: none; }
}
</style>
