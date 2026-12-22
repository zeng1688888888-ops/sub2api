<template>
  <section
    :id="`monitor-models-${item.id}`"
    class="vm-models fleet-detail"
    :data-provider="item.provider"
    :aria-label="t('channelStatus.fleet.details')"
  >
    <div class="vm-hd">
      <h2>
        <span class="vr-stamp"><Icon name="cube" :stroke-width="2" aria-hidden="true" /></span>
        <span class="fleet-focus-name">{{ item.name }} · {{ t('channelStatus.fleet.details') }}</span>
        <span v-if="models.length" class="vm-total">{{ models.length }}</span>
      </h2>
      <button type="button" class="vm-fold" aria-expanded="true" @click="emit('close')">
        {{ t('common.collapse') }}
        <Icon name="chevronDown" class="vi" />
      </button>
    </div>
    <div v-if="error" class="model-message" role="alert">
      {{ t('channelStatus.detailLoadError') }}
      <button type="button" @click="emit('retry')">{{ t('common.tryAgain') }}</button>
    </div>
    <div v-else-if="!models.length" class="model-message" role="status">
      {{ t(detail ? 'common.noData' : 'common.loading') }}
    </div>
    <table v-else class="vm-table">
      <colgroup>
        <col style="width: 21%" />
        <col style="width: 13%" />
        <col style="width: 13%" />
        <col v-for="period in periods" :key="period" style="width: 12%" />
        <col style="width: 17%" />
      </colgroup>
      <thead>
        <tr>
          <th scope="col">
            <Icon class="vi" name="cube" />
            {{ t('channelStatus.detailColumns.model') }}
          </th>
          <th scope="col">
            <Icon class="vi" name="chart" />
            {{ t('channelStatus.detailColumns.latestStatus') }}
          </th>
          <th scope="col">
            <Icon class="vi" name="bolt" />
            {{ t('channelStatus.fleet.latest') }}
          </th>
          <th
            v-for="period in periods"
            :key="period"
            scope="col"
            :class="{ 'vm-selected': window === period }"
          >
            {{ t(`channelStatus.detailColumns.availability${period}`) }}
          </th>
          <th scope="col">
            <Icon class="vi" name="clock" />
            {{ t('channelStatus.fleet.average') }}
          </th>
        </tr>
      </thead>
      <tbody>
        <tr v-for="row in models" :key="row.model">
          <th scope="row">
            <div class="vm-model">
              <i><ProviderIcon :provider="item.provider" /></i>
              <b>{{ formatMonitorModel(row.model) }}</b>
              <span v-if="row.model === item.primary_model">
                {{ t('channelStatus.columns.primaryModel') }}
              </span>
            </div>
          </th>
          <td>
            <span
              class="vm-chip"
              :data-health="health(row.latest_status)"
              :title="statusLabel(row.latest_status)"
            >
              <i />
              {{ t(healthLabels[health(row.latest_status)]) }}
            </span>
          </td>
          <td
            class="vm-lat"
            :data-health="health(row.latest_status)"
            :data-title="t('channelStatus.fleet.latest')"
          >
            <b>{{ latency(row.latest_latency_ms) }}</b>
            <small v-if="row.latest_latency_ms != null">ms</small>
          </td>
          <td
            v-for="period in periods"
            :key="period"
            :data-column="period"
            :data-title="t(`channelStatus.detailColumns.availability${period}`)"
            :class="{ 'vm-selected': window === period }"
          >
            {{ row.latest_status ? formatPercent(row[`availability_${period}`]) : '—' }}
          </td>
          <td class="vm-mean" :data-title="t('channelStatus.fleet.average')">
            <div>
              <span v-if="row.avg_latency_7d_ms != null" class="vm-meter" aria-hidden="true">
                <i :style="{ width: `${(100 * row.avg_latency_7d_ms) / maxAverage}%` }" />
              </span>
              <span>
                {{ latency(row.avg_latency_7d_ms) }}
                <small v-if="row.avg_latency_7d_ms != null">ms</small>
              </span>
            </div>
          </td>
        </tr>
      </tbody>
    </table>
  </section>
</template>

<script setup lang="ts">
import { computed } from 'vue'
import { useI18n } from 'vue-i18n'
import type { UserMonitorDetail, UserMonitorView } from '@/api/channelMonitor'
import { useChannelMonitorFormat } from '@/composables/useChannelMonitorFormat'
import Icon from '@/components/icons/Icon.vue'
import ProviderIcon from './ProviderIcon.vue'
import type { MonitorWindow } from './MonitorHero.vue'
import { health, healthLabels, latency, periods } from './monitorFleet'

const props = defineProps<{
  window: MonitorWindow
  item: UserMonitorView
  detail?: UserMonitorDetail
  error: boolean
}>()
const emit = defineEmits<{ retry: []; close: [] }>()
const { t } = useI18n()
const { formatMonitorModel, formatPercent, statusLabel } = useChannelMonitorFormat()
const models = computed(() => props.detail?.models ?? [])
const maxAverage = computed(() => Math.max(1, ...models.value.map((row) => row.avg_latency_7d_ms ?? 0)))
</script>
