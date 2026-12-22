<template>
  <section class="card bolt-panel usage-trend">
    <div class="bolt-head">
      <h3><Icon name="trendingUp" :stroke-width="2.2" />{{ title }}</h3>
      <div class="chart-modes" role="group" :aria-label="t('dashboard.chartType')">
        <button
          v-for="mode in modes"
          :key="mode.id"
          :aria-pressed="kind === mode.id"
          :aria-label="t(mode.label)"
          :title="t(mode.label)"
          @click="kind = mode.id"
        >
          <svg
            v-if="mode.id === 'line'"
            class="h-4 w-4"
            viewBox="0 0 24 24"
            fill="none"
            stroke="currentColor"
            stroke-width="2.2"
            stroke-linecap="round"
            stroke-linejoin="round"
            aria-hidden="true"
          >
            <path d="M4 4v16h16M7 15l4-5 4 3 6-7" />
          </svg>
          <Icon v-else name="chart" size="sm" :stroke-width="2.2" />
        </button>
      </div>
    </div>
    <div v-if="loading || !series.length" class="grid flex-1 place-items-center text-sm">
      <LoadingSpinner v-if="loading" />
      <span v-else>{{ t('dashboard.noDataAvailable') }}</span>
    </div>
    <template v-else>
      <div class="trend-summary">
        <strong :title="total.toLocaleString()">{{ metricValue(total, metric) }}</strong>
        <span v-if="metric === 'requests'">{{ t('dashboard.requestUnit', total) }}</span>
        <span class="average">{{ t('dashboard.dailyAverage', { value: average }) }}</span>
      </div>
      <div class="plot">
        <div class="absolute inset-0">
          <Line
            v-if="kind === 'line'"
            :data="lineData"
            :options="options"
            :plugins="[highlight]"
            :aria-label="title"
          />
          <Bar v-else :data="barData" :options="options" :plugins="[highlight]" :aria-label="title" />
        </div>
      </div>
    </template>
  </section>
</template>

<script setup lang="ts">
import { computed, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import { Line, Bar } from 'vue-chartjs'
import { BarElement, Chart as ChartJS, type Plugin, type ScriptableContext } from 'chart.js'
import { usePreferredReducedMotion } from '@vueuse/core'
import Icon from '@/components/icons/Icon.vue'
import LoadingSpinner from '@/components/common/LoadingSpinner.vue'
import type { TrendDataPoint } from '@/types'
import { calendarDays, metrics, metricValue, trendSeries, type UsageMetric } from './usageMetrics'

ChartJS.register(BarElement)
const props = defineProps<{
  trend: TrendDataPoint[]
  startDate: string
  endDate: string
  hourly: boolean
  metric: UsageMetric
  loading: boolean
}>()
const { t } = useI18n()
const modes = [
  { id: 'line', label: 'dashboard.lineChart' },
  { id: 'bar', label: 'dashboard.barChart' },
] as const
const kind = ref<'line' | 'bar'>('line')
const motion = usePreferredReducedMotion()
const title = computed(() => t('velora.trend', { metric: t(metrics[props.metric]) }))
const series = computed(() =>
  trendSeries(props.trend, props.metric, props.startDate, props.endDate, props.hourly),
)
const total = computed(() => props.trend.reduce((sum, row) => sum + row[props.metric], 0))
const average = computed(() => {
  const value = total.value / calendarDays(props.startDate, props.endDate)
  const unit = props.metric === 'requests' ? ` ${t('dashboard.requestUnit', Math.round(value))}` : ''
  return metricValue(props.metric === 'actual_cost' ? value : Math.round(value), props.metric) + unit
})
const signal = '#d6ff36'
const labels = computed(() => series.value.map((point) => point.date))
const values = computed(() => series.value.map((point) => point.value))

// A narrow repeating strip gives the area its halftone texture without drawing every dot on each hover.
let texture: CanvasPattern | null = null
let textureHeight = 0
function areaFill({ chart }: ScriptableContext<'line'>) {
  const { ctx, chartArea } = chart
  if (!chartArea) return 'transparent'
  if (texture && chart.height === textureHeight) return texture
  const tile = document.createElement('canvas')
  tile.width = 6
  tile.height = chart.height
  const brush = tile.getContext('2d')
  if (!brush) return 'transparent'
  const gradient = brush.createLinearGradient(0, chartArea.top, 0, chartArea.bottom)
  gradient.addColorStop(0, '#d6ff366b')
  gradient.addColorStop(1, '#d6ff3606')
  brush.fillStyle = gradient
  brush.fillRect(0, 0, tile.width, tile.height)
  brush.fillStyle = '#d6ff3633'
  for (let y = 0; y < tile.height; y += 6) brush.fillRect(2, y, 1.5, 1.5)
  textureHeight = chart.height
  texture = ctx.createPattern(tile, 'repeat')
  return texture ?? gradient
}
const lineData = computed(() => ({
  labels: labels.value,
  datasets: [
    {
      data: values.value,
      borderColor: signal,
      borderWidth: 3,
      backgroundColor: areaFill,
      fill: true,
      cubicInterpolationMode: 'monotone' as const,
      pointBackgroundColor: '#22212b',
      pointBorderColor: signal,
      pointBorderWidth: 2,
      pointRadius: values.value.length <= 14 ? 3.6 : 0,
      pointHoverRadius: 5,
    },
  ],
}))
const barData = computed(() => ({
  labels: labels.value,
  datasets: [
    {
      data: values.value,
      borderRadius: 5,
      maxBarThickness: 45,
      backgroundColor: values.value.map((_, i) => (i === values.value.length - 1 ? signal : '#c2a8ff')),
      hoverBackgroundColor: signal,
    },
  ],
}))
const options = computed(() => ({
  responsive: true,
  maintainAspectRatio: false,
  animation: { duration: motion.value === 'reduce' ? 0 : 240 },
  interaction: { intersect: false, mode: 'index' as const },
  layout: { padding: { top: 18, right: 6 } },
  plugins: { legend: { display: false }, tooltip: { enabled: false } },
  scales: {
    x: {
      offset: kind.value === 'bar',
      grid: { display: false },
      border: { color: '#ffffff25' },
      ticks: {
        padding: 7,
        maxRotation: 0,
        maxTicksLimit: 7,
        color: (context: { tick: { value: number } }) =>
          context.tick.value === labels.value.length - 1 ? '#ffffff' : '#c7c6d3',
        callback: (index: number | string) => {
          const date = labels.value[Number(index)]
          if (!date) return ''
          if (props.hourly && props.startDate === props.endDate) return date.slice(11)
          const day = date.slice(5, 10).replace('-', '/')
          return props.hourly && labels.value.length <= 72 ? [day, date.slice(11)] : day
        },
      },
    },
    y: {
      beginAtZero: true,
      border: { display: false, dash: [4, 4] },
      grid: { color: '#ffffff23', drawTicks: false },
      ticks: {
        color: '#c7c6d3',
        maxTicksLimit: 5,
        padding: 8,
        precision: props.metric === 'actual_cost' ? undefined : 0,
        callback: (tick: string | number) => metricValue(Number(tick), props.metric),
      },
    },
  },
}))

// Keep a compact readout on the last bucket until the user inspects another point.
const highlight: Plugin<'line' | 'bar'> = {
  id: 'bolt-readout',
  afterDatasetsDraw(chart) {
    const { ctx, chartArea, width } = chart
    const points = chart.getDatasetMeta(0).data
    const active = chart.getActiveElements()[0]
    const index = active?.index ?? points.length - 1
    const point = points[index]
    const bucket = series.value[index]
    if (!point || !bucket) return
    const { x, y } = point
    const value = metricValue(bucket.value, props.metric)
    const text = active ? `${bucket.date.slice(5).replace('-', '/')}  ·  ${value}` : value
    ctx.save()
    ctx.strokeStyle = '#d6ff3666'
    ctx.setLineDash([3, 4])
    ctx.beginPath()
    ctx.moveTo(x, y)
    ctx.lineTo(x, chartArea.bottom)
    ctx.stroke()
    ctx.setLineDash([])
    if (kind.value === 'line') {
      ctx.beginPath()
      ctx.arc(x, y, 5, 0, Math.PI * 2)
      ctx.fillStyle = signal
      ctx.shadowColor = '#d6ff3690'
      ctx.shadowBlur = 8
      ctx.fill()
      ctx.strokeStyle = '#242230'
      ctx.lineWidth = 2
      ctx.stroke()
      ctx.shadowBlur = 0
    }
    ctx.font = 'bold 12px Arial, sans-serif'
    const w = ctx.measureText(text).width + 16
    const left = Math.max(0, Math.min(width - w, x - w / 2))
    const top = Math.max(0, y - 32)
    ctx.fillStyle = signal
    ctx.beginPath()
    ctx.roundRect(left, top, w, 20, 5)
    ctx.fill()
    ctx.fillStyle = '#1a191d'
    ctx.fillText(text, left + 8, top + 14)
    ctx.restore()
  },
}
</script>

<style scoped>
.bolt-panel.usage-trend {
  isolation: isolate;
  position: relative;
  overflow: hidden;
  color: #fafaff;
  padding-block: calc(var(--inset) * 0.8) 9px;
  background:
    radial-gradient(ellipse at 76% -40%, #42375565, transparent 67%),
    linear-gradient(115deg, #201f27, #19191f 52%, #1b1a23);
}
.usage-trend::before {
  content: '';
  position: absolute;
  inset: 0;
  z-index: -1;
  opacity: 0.34;
  background: radial-gradient(circle, #b3a9e2 1px, transparent 1.35px) 0 0 / 8px 8px;
  mask-image: radial-gradient(ellipse 54% 84% at 98% -6%, black 20%, transparent 96%);
}
.usage-trend .bolt-head svg {
  color: var(--v-pop);
}
.chart-modes {
  display: flex;
  gap: 2px;
  padding: 3px;
  border: 1px solid #ffffff30;
  border-radius: 9px;
  background: #2c2b35;
}
.chart-modes button {
  display: grid;
  place-items: center;
  height: clamp(25px, 2vw, 32px);
  width: clamp(31px, 2.43vw, 39px);
  border-radius: 6px;
}
.chart-modes button[aria-pressed='true'] {
  background: var(--v-pop);
}
.chart-modes button[aria-pressed='true'] svg {
  color: #19181c;
}
.chart-modes button[aria-pressed='false'] svg {
  color: #dddce6;
}
.trend-summary {
  display: flex;
  align-items: baseline;
  flex-wrap: wrap;
  gap: 7px;
  margin-top: 3px;
  font-size: var(--body);
}
.trend-summary strong {
  font:
    700 clamp(36px, 3.18vw, 54px)/1.1 Arial,
    sans-serif;
  letter-spacing: -0.04em;
}
.average {
  color: #d0cfda;
  padding-left: 14px;
  margin-left: 5px;
  border-left: 1px solid #ffffff46;
  line-height: 1.15;
}
.plot {
  position: relative;
  flex: 1;
  min-height: 158px;
  margin-left: -8px;
}
</style>
