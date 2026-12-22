<template>
  <div :class="skin === 'bolt' ? 'analysis' : 'space-y-4'">
    <div v-if="skin === 'bolt'" class="analysis-toolbar">
      <h2>
        <span class="analysis-mark"><Icon name="bolt" class="fill-current" /></span>
        {{ t('dashboard.analysis') }}
      </h2>
      <div class="segments" role="group" :aria-label="t('dashboard.analysis')">
        <button
          v-for="(name, id) in metrics"
          :key="id"
          :aria-pressed="metric === id"
          @click="metric = id"
        >
          {{ t(name) }}
        </button>
      </div>
      <DateRangePicker
        class="analysis-dates"
        appearance="bolt"
        calendar-days-only
        :start-date="startDate"
        :end-date="endDate"
        @change="changeRange"
      />
      <button
        class="bolt-toggle"
        :aria-expanded="detailsOpen"
        aria-controls="usage-filters usage-breakdown"
        @click="detailsOpen = !detailsOpen"
      >
        {{ t('velora.usage') }} <Icon name="chevronDown" size="xs" :stroke-width="2" />
      </button>
    </div>
    <PixelTrends v-else-if="skin === 'drift'" :trend="trend" :models="models" :loading="loading" :granularity="granularity"
      :start="startDate" :end="endDate" :model="model" @select="emit('selectModel',$event)" @unit="changeUnit">
      <DateRangePicker
        appearance="drift"
        calendar-days-only
        :start-date="startDate"
        :end-date="endDate"
        @change="changeRange"
      />
    </PixelTrends>
    <button
      v-if="skin === 'drift'"
      class="flex items-center gap-1 text-sm font-semibold text-primary-600 dark:text-primary-300"
      :aria-expanded="detailsOpen"
      aria-controls="usage-filters usage-breakdown"
      @click="detailsOpen = !detailsOpen"
    >
      <Icon :name="detailsOpen ? 'chevronDown' : 'chevronRight'" size="xs" />
      {{ t('velora.usage') }}
    </button>
    <div v-if="showDetails" id="usage-filters" class="card p-4">
      <div class="flex flex-wrap items-center gap-4">
        <div v-if="skin === 'classic'" class="flex flex-wrap items-center gap-2">
          <span class="sr-only text-sm font-medium text-gray-700 dark:text-gray-300 sm:not-sr-only"
            >{{ t('dashboard.timeRange') }}:</span
          >
          <DateRangePicker
            :start-date="startDate"
            :end-date="endDate"
            @update:startDate="$emit('update:startDate', $event)"
            @update:endDate="$emit('update:endDate', $event)"
            @change="$emit('dateRangeChange', $event)"
          />
        </div>
        <button @click="$emit('refresh')" :disabled="loading" class="btn btn-secondary">
          {{ t('common.refresh') }}
        </button>
        <div class="ml-auto flex items-center gap-2">
          <span class="text-sm font-medium text-gray-700 dark:text-gray-300"
            >{{ t('dashboard.granularity') }}:</span
          >
          <div class="w-28">
            <Select
              :model-value="granularity"
              :options="[
                { value: 'day', label: t('dashboard.day') },
                { value: 'hour', label: t('dashboard.hour') },
              ]"
              @update:model-value="$emit('update:granularity', $event)"
              @change="$emit('granularityChange')"
            />
          </div>
        </div>
      </div>
      <dl v-if="skin === 'bolt' && !loading && trend.length" class="period-totals">
        <div v-for="item in totals" :key="item.label">
          <dt>{{ t(item.label) }}</dt>
          <dd>{{ item.value }}</dd>
        </div>
      </dl>
    </div>
    <div v-if="skin === 'bolt'" class="bolt-grid">
      <BoltUsageTrend
        :metric="metric"
        :trend="trend"
        :loading="loading"
        :hourly="granularity === 'hour'"
        :start-date="startDate"
        :end-date="endDate"
      />
      <BoltModelDistribution :metric="metric" :models="models" :loading="loading" />
    </div>
    <div v-if="showDetails" id="usage-breakdown" class="grid grid-cols-1 gap-4 xl:grid-cols-2">
      <!-- Model Distribution Chart -->
      <div class="card relative overflow-hidden p-4">
        <div
          v-if="loading"
          class="absolute inset-0 z-10 flex items-center justify-center bg-white/50 backdrop-blur-sm dark:bg-dark-800/50"
        >
          <LoadingSpinner size="md" />
        </div>
        <h3 class="mb-4 text-sm font-semibold text-gray-900 dark:text-white">
          {{ t('dashboard.modelDistribution') }}
        </h3>
        <div class="flex flex-col items-center gap-4 sm:flex-row sm:gap-6">
          <div v-if="skin !== 'bolt'" class="h-48 w-48 shrink-0">
            <Doughnut v-if="modelData" :data="modelData" :options="doughnutOptions" />
            <div
              v-else
              class="flex h-full items-center justify-center text-sm text-gray-500 dark:text-gray-400"
            >
              {{ t('dashboard.noDataAvailable') }}
            </div>
          </div>
          <div class="max-h-48 w-full min-w-0 flex-1 overflow-auto">
            <div v-if="!breakdownModels.length && !loading" class="py-8 text-center text-sm">
              {{ t('dashboard.noDataAvailable') }}
            </div>
            <table v-else class="w-full text-xs">
              <thead>
                <tr class="text-gray-500 dark:text-gray-400">
                  <th class="pb-2 text-left">{{ t('dashboard.model') }}</th>
                  <th class="pb-2 text-right">{{ t('dashboard.requests') }}</th>
                  <th class="pb-2 text-right">{{ t('dashboard.tokens') }}</th>
                  <th class="pb-2 text-right">{{ t('dashboard.actual') }}</th>
                  <th class="pb-2 text-right">{{ t('dashboard.standard') }}</th>
                </tr>
              </thead>
              <tbody>
                <tr
                  v-for="model in breakdownModels"
                  :key="model.model"
                  class="border-t border-gray-100 dark:border-dark-700"
                >
                  <td
                    class="max-w-[100px] truncate py-1.5 font-medium text-gray-900 dark:text-white"
                    :title="model.model"
                  >
                    {{ model.model }}
                  </td>
                  <td class="py-1.5 text-right text-gray-600 dark:text-gray-400">
                    {{ formatNumber(model.requests) }}
                  </td>
                  <td class="py-1.5 text-right text-gray-600 dark:text-gray-400">
                    {{ formatTokens(model.total_tokens) }}
                  </td>
                  <td class="py-1.5 text-right text-green-600 dark:text-green-400">
                    ${{ formatCost(model.actual_cost) }}
                  </td>
                  <td class="py-1.5 text-right text-gray-400 dark:text-gray-500">
                    ${{ formatCost(model.cost) }}
                  </td>
                </tr>
              </tbody>
            </table>
          </div>
        </div>
      </div>

      <!-- Token Usage Trend Chart -->
      <TokenUsageTrend :key="String(isDark)" :trend-data="trend" :loading="loading" />
    </div>
  </div>
</template>

<script setup lang="ts">
import { ref, computed } from 'vue'
import { useI18n } from 'vue-i18n'
import LoadingSpinner from '@/components/common/LoadingSpinner.vue'
import DateRangePicker from '@/components/common/DateRangePicker.vue'
import Select from '@/components/common/Select.vue'
import { skin, isDark } from '@/composables/appearance'
import BoltUsageTrend from './BoltUsageTrend.vue'
import BoltModelDistribution from './BoltModelDistribution.vue'
import { metrics, getGranularityForRange, type UsageMetric } from './usageMetrics'
import Icon from '@/components/icons/Icon.vue'
import PixelTrends from '../drift/PixelTrends.vue'
import { Doughnut } from 'vue-chartjs'
import TokenUsageTrend from '@/components/charts/TokenUsageTrend.vue'
import type { TrendDataPoint, ModelStat } from '@/types'
import {
  formatCostFixed as formatCost,
  formatNumberLocaleString as formatNumber,
  formatTokensK as formatTokens,
} from '@/utils/format'
import {
  Chart as ChartJS,
  CategoryScale,
  LinearScale,
  PointElement,
  LineElement,
  ArcElement,
  Title,
  Tooltip,
  Legend,
  Filler,
} from 'chart.js'
ChartJS.register(
  CategoryScale,
  LinearScale,
  PointElement,
  LineElement,
  ArcElement,
  Title,
  Tooltip,
  Legend,
  Filler,
)

const props = defineProps<{
  loading: boolean
  startDate: string
  endDate: string
  granularity: string
  trend: TrendDataPoint[]
  model?: string
  models: ModelStat[]
}>()
const emit = defineEmits([
  'update:startDate',
  'update:endDate',
  'update:granularity',
  'dateRangeChange',
  'granularityChange',
  'refresh',
  'selectModel',
])
const { t } = useI18n()

const metric = ref<UsageMetric>('requests')
const detailsOpen = ref(false)
const showDetails = computed(() => skin.value === 'classic' || detailsOpen.value)
function changeUnit(unit: 'day'|'hour') {
  emit('update:granularity',unit)
  emit('granularityChange')
}
const totals = computed(() => {
  const sum = (
    key: 'input_tokens' | 'output_tokens' | 'cache_read_tokens' | 'cache_creation_tokens' | 'cost',
  ) => props.trend.reduce((total, row) => total + row[key], 0)
  return [
    { label: 'dashboard.input', value: formatTokens(sum('input_tokens')) },
    { label: 'dashboard.output', value: formatTokens(sum('output_tokens')) },
    {
      label: 'dashboard.cache',
      value: formatTokens(sum('cache_read_tokens') + sum('cache_creation_tokens')),
    },
    { label: 'dashboard.standard', value: `$${formatCost(sum('cost'))}` },
  ]
})
function changeRange(range: { startDate: string; endDate: string }) {
  emit('update:startDate', range.startDate)
  emit('update:endDate', range.endDate)
  emit('update:granularity', getGranularityForRange(range.startDate, range.endDate))
  emit('dateRangeChange', range)
}
const breakdownModels = computed(() =>
  skin.value === 'drift' && props.model ? props.models.filter(row => row.model === props.model) : props.models,
)
const modelData = computed(() =>
  !breakdownModels.value.length
    ? null
    : {
        labels: breakdownModels.value.map((m: ModelStat) => m.model),
        datasets: [
          {
            data: breakdownModels.value.map((m: ModelStat) => m.total_tokens),
            backgroundColor: [
              '#3b82f6',
              '#10b981',
              '#f59e0b',
              '#ef4444',
              '#8b5cf6',
              '#ec4899',
              '#06b6d4',
              '#84cc16',
            ],
          },
        ],
      },
)

const doughnutOptions = {
  responsive: true,
  maintainAspectRatio: false,
  plugins: {
    legend: { display: false },
    tooltip: {
      callbacks: {
        label: (context: { label: string; parsed: number }) =>
          `${context.label}: ${formatTokens(context.parsed)} tokens`,
      },
    },
  },
}
</script>

<style scoped>
.analysis {
  display: grid;
  gap: var(--gap);
  margin-top: calc(var(--gap) * 1.65);
  min-width: 0;
}
.analysis-toolbar,
.analysis-toolbar h2,
.segments {
  display: flex;
  align-items: center;
}
.analysis-toolbar {
  gap: var(--gap);
}
.analysis-toolbar h2 {
  gap: 11px;
  margin-right: 0.4vw;
  font-size: clamp(19px, 1.6vw, 25px);
  font-weight: 800;
  letter-spacing: -0.03em;
}
.analysis-mark {
  display: grid;
  place-items: center;
  width: 1.55em;
  height: 1.55em;
  color: #19181f;
  background: var(--v-pop);
  border: 1.5px solid currentColor;
  border-radius: 8px;
  box-shadow: 1px 2px currentColor;
  transform: rotate(-8deg);
}
.analysis-mark svg {
  width: 1.1em;
  height: 1.1em;
}
.analysis-dates {
  margin-left: auto;
  min-width: 0;
}
.segments {
  border: 1px solid var(--v-line);
  border-radius: 9px;
  background: var(--v-panel);
  padding: 3px;
  gap: 2px;
  font-size: var(--body);
  color: var(--mute);
}
.segments button {
  border-radius: 5px;
  font-weight: 550;
  padding: 0 clamp(13px, 1.1vw, 19px);
  height: 28px;
}
.segments button:hover {
  color: var(--v-focus);
}
.segments button[aria-pressed='true'] {
  background: var(--v-brand);
  color: var(--v-label);
  font-weight: 700;
}
.period-totals {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 10px;
  padding-top: 14px;
  margin-top: 14px;
  border-top: 1px solid var(--rule);
}
.period-totals dt {
  font-size: var(--fine);
  color: var(--mute);
}
.period-totals dd {
  font-weight: 700;
  overflow-wrap: anywhere;
}
@media (max-width: 999px) {
  .analysis-toolbar {
    display: grid;
    grid-template-columns: 1fr auto;
    gap: 12px 5px;
  }
  .analysis-toolbar .bolt-toggle {
    grid-area: 1 / 2;
    justify-self: end;
  }
  .segments {
    justify-self: start;
  }
}
@media (max-width: 540px) {
  .period-totals {
    grid-template-columns: 1fr 1fr;
  }
  .segments button {
    padding: 0 clamp(5px, 2vw, 11px);
    height: 29px;
  }
  .segments {
    font-size: 12px;
  }
  .analysis-toolbar h2 {
    font-size: clamp(15px, 4.6vw, 19px);
    gap: 8px;
  }
  .analysis-toolbar .bolt-toggle {
    font-size: 12px;
    padding-inline: 10px;
  }
  .analysis-toolbar .segments {
    white-space: nowrap;
  }
  #usage-filters :deep(.date-picker-dropdown) {
    min-width: 0;
    width: calc(100vw - 42px);
    left: -12px;
  }
  #usage-filters :deep(.date-picker-trigger) {
    font-size: 12px;
  }
  #usage-filters :deep(.date-picker-field) {
    min-width: 0;
  }
  #usage-filters :deep(.date-picker-input) {
    min-width: 0;
    padding-inline: 3px;
    font-size: 12px;
  }
}

@media (max-width: 370px) {
  .analysis-toolbar .segments button {
    padding-inline: 4px;
    font-size: 11px;
  }
}
</style>
