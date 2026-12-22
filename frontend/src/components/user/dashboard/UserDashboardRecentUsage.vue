<template>
  <div class="card" :class="{ 'bolt-panel recent-panel': skin === 'bolt' }">
    <div v-if="skin === 'bolt'" class="bolt-head">
      <h3>
        <svg
          viewBox="0 0 24 24"
          fill="none"
          stroke="currentColor"
          stroke-width="2"
          stroke-linecap="round"
          stroke-linejoin="round"
          aria-hidden="true"
        >
          <path d="M3 5v6h6M3.3 10a9.2 9.2 0 1 1 2.1 8M12 7v5l3 2" />
        </svg>
        {{ t('dashboard.recentUsage') }}
      </h3>
      <router-link to="/usage" class="flex items-center gap-1.5 font-semibold">
        {{ t('dashboard.viewAllUsage') }} <Icon name="arrowRight" size="sm" :stroke-width="2" />
      </router-link>
    </div>
    <div
      v-else
      class="flex items-center justify-between border-b border-gray-100 px-6 py-4 dark:border-dark-700"
    >
      <h2 class="text-lg font-semibold text-gray-900 dark:text-white">
        {{ t('dashboard.recentUsage') }}
      </h2>
      <router-link to="/usage" class="text-sm font-semibold"
        >{{ t('dashboard.viewAllUsage') }} →</router-link
      >
    </div>
    <div :class="skin === 'bolt' ? 'logs' : 'px-4 py-2'">
      <div v-if="loading" class="flex items-center justify-center py-12">
        <LoadingSpinner size="lg" />
      </div>
      <div v-else-if="data.length === 0" class="py-8">
        <EmptyState :title="t('dashboard.noUsageRecords')" :description="t('dashboard.startUsingApi')" />
      </div>
      <table v-else-if="skin !== 'classic'" :class="{ 'pixel-usage-table': skin === 'drift' }" :aria-label="t('dashboard.recentUsage')">
        <thead>
          <tr>
            <th>{{ t('dashboard.model') }}</th>
            <th class="key-name">{{ t('dashboard.apiKeys') }}</th>
            <th>{{ t('dashboard.tokens') }}<span v-if="skin === 'drift'"> ({{ t('dashboard.input') }} / {{ t('dashboard.output') }})</span></th>
            <th>
              {{ t('dashboard.actualCost')
              }}<span class="separator"> / {{ t('dashboard.standard') }}</span>
            </th>
            <th v-if="skin === 'drift'">{{ t('usage.duration') }}</th>
            <th class="stamp">{{ t('dashboard.time') }}</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="log in data" :key="log.id">
            <td>
              <div class="flex min-w-0 items-center gap-2">
                <ModelIcon :model="log.model" size="19px" />
                <div class="min-w-0">
                  <p class="truncate" :title="log.model">{{ log.model }}</p>
                  <time
                    class="inline-time"
                    :datetime="log.created_at"
                    :title="formatDateTime(log.created_at)"
                    >{{ shortTime(log.created_at) }}</time
                  >
                </div>
              </div>
            </td>
            <td :data-label="t('dashboard.apiKeys')" class="key-name truncate" :title="log.api_key?.name">{{ log.api_key?.name || '—' }}</td>
            <td v-if="skin === 'drift'" :data-label="t('dashboard.tokens') + ' (' + t('dashboard.input') + ' / ' + t('dashboard.output') + ')'">{{ log.input_tokens.toLocaleString() }} / {{ log.output_tokens.toLocaleString() }}</td>
            <td v-else>{{ (log.input_tokens + log.output_tokens).toLocaleString() }}</td>
            <td :data-label="t('dashboard.actualCost') + ' / ' + t('dashboard.standard')">
              <b :title="t('dashboard.actual')">${{ formatCost(log.actual_cost) }}</b>
              <span class="standard" :title="t('dashboard.standard')"
                ><span class="separator"> / </span>${{ formatCost(log.total_cost) }}</span
              >
            </td>
            <td v-if="skin === 'drift'" :data-label="t('usage.duration')">{{ duration(log.duration_ms) }}</td>
            <td class="stamp">
              <time :datetime="log.created_at" :title="formatDateTime(log.created_at)">{{
                shortTime(log.created_at)
              }}</time>
            </td>
          </tr>
        </tbody>
      </table>
      <div v-else class="space-y-3">
        <div
          v-for="log in data"
          :key="log.id"
          class="flex items-center justify-between gap-3 border-b border-gray-100 px-1 py-2 last:border-none dark:border-dark-700"
        >
          <div class="flex min-w-0 items-center gap-2">
            <div
              class="hidden h-8 w-8 shrink-0 sm:flex items-center justify-center rounded-xl bg-primary-100 dark:bg-primary-900/30"
            >
              <Icon name="beaker" size="md" class="text-primary-600 dark:text-primary-400" />
            </div>
            <div class="min-w-0">
              <p class="truncate text-sm font-medium text-gray-900 dark:text-white">{{ log.model }}</p>
              <p class="text-xs text-gray-500 dark:text-dark-400">
                {{ formatDateTime(log.created_at) }}
              </p>
            </div>
          </div>
          <div class="hidden max-w-32 truncate text-sm md:block">{{ log.api_key?.name }}</div>
          <div class="text-right">
            <p class="text-sm font-semibold">
              <span class="text-green-600 dark:text-green-400" :title="t('dashboard.actual')"
                >${{ formatCost(log.actual_cost) }}</span
              >
              <span
                class="font-normal text-gray-400 dark:text-gray-500"
                :title="t('dashboard.standard')"
              >
                / ${{ formatCost(log.total_cost) }}</span
              >
            </p>
            <p class="text-xs text-gray-500 dark:text-dark-400">
              {{ (log.input_tokens + log.output_tokens).toLocaleString() }} tokens
            </p>
          </div>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { useI18n } from 'vue-i18n'
import LoadingSpinner from '@/components/common/LoadingSpinner.vue'
import EmptyState from '@/components/common/EmptyState.vue'
import Icon from '@/components/icons/Icon.vue'
import ModelIcon from '@/components/common/ModelIcon.vue'
import { duration } from '../usage/historyMetrics'
import { skin } from '@/composables/appearance'
import { formatDateLocalInput, formatDateTime } from '@/utils/format'
import type { UsageLog } from '@/types'

defineProps<{
  data: UsageLog[]
  loading: boolean
}>()
const { t } = useI18n()
const formatCost = (c: number) => c.toFixed(4)
function shortTime(iso: string) {
  const date = new Date(iso)
  if (Number.isNaN(date.getTime())) return '—'
  if (formatDateLocalInput(date) === formatDateLocalInput(new Date())) {
    return date.toTimeString().slice(0, 8)
  }
  return `${formatDateLocalInput(date).slice(5).replace('-', '/')} ${date.toTimeString().slice(0, 5)}`
}
</script>

<style scoped>
.recent-panel {
  container-type: inline-size;
  padding-block: calc(var(--inset) * 0.8) 8px;
}
.recent-panel a {
  font-size: var(--fine);
}
.recent-panel a:hover {
  color: var(--v-focus);
}
.logs {
  margin-top: 10px;
  flex: 1;
  display: grid;
  align-items: start;
}
table {
  width: 100%;
  table-layout: fixed;
  border-collapse: separate;
  border-spacing: 0;
  text-align: right;
  font-size: var(--body);
}
th,
td {
  padding-inline: 8px;
  overflow-wrap: anywhere;
}
th {
  background: var(--tint);
  font-size: var(--fine);
  color: var(--mute);
  font-weight: 550;
  padding-block: 7px;
}
th:first-child {
  width: 28%;
  border-radius: 6px 0 0 6px;
}
th:last-child {
  width: 14%;
  border-radius: 0 6px 6px 0;
}
th:nth-child(3) {
  width: 12%;
}
th:nth-child(4) {
  width: 24%;
}
th:first-child,
td:first-child,
.key-name {
  text-align: left;
}
td {
  height: clamp(46px, 3.55vw, 60px);
  font-weight: 500;
  line-height: 1.4;
}
tbody tr + tr td {
  border-top: 1px solid var(--rule);
}
tbody tr:hover {
  background: var(--tint);
}
td.key-name,
.standard,
time {
  font-size: var(--fine);
  font-weight: 450;
}
.standard,
time {
  color: var(--mute);
}
td b {
  color: #008967;
}
.dark td b {
  color: #5de4b5;
}
.dark td :deep(path[fill='#000000']) {
  fill: #fff;
}
.inline-time {
  display: none;
}
@container (max-width: 675px) {
  th,
  td {
    padding-inline: 5px;
  }
  th:nth-child(4) {
    width: 24%;
  }
}
@container (max-width: 585px) {
  .key-name {
    display: none;
  }
  th:first-child {
    width: 35%;
  }
  th:nth-child(3) {
    width: 16%;
  }
  th:nth-child(4) {
    width: 29%;
  }
  th:last-child {
    width: 20%;
  }
}
@container (max-width: 490px) {
  .stamp,
  .separator {
    display: none;
  }
  .inline-time,
  .standard {
    display: block;
  }
  .inline-time {
    white-space: nowrap;
  }
  th:first-child {
    width: 50%;
  }
  th:nth-child(3) {
    width: 21%;
  }
  th:nth-child(4) {
    width: 29%;
    border-radius: 0 6px 6px 0;
  }
  td {
    height: 50px;
  }
}
@container (max-width: 315px) {
  table {
    font-size: 12px;
  }
  th,
  td {
    padding-inline: 3px;
  }
  td :deep(.model-icon) {
    width: 15px;
    height: 15px;
  }
}
</style>
