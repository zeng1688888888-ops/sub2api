<template>
  <button
    class="fleet-route"
    type="button"
    :aria-expanded="expanded"
    :aria-controls="expanded ? `monitor-models-${item.id}` : undefined"
    :data-provider="item.provider"
    :data-health="state"
  >
    <span class="fleet-identity">
      <span
        class="fleet-mark"
        :title="providerLabel(item.provider)"
        role="img"
        :aria-label="providerLabel(item.provider)"
      >
        <ProviderIcon :provider="item.provider" />
      </span>
      <span class="fleet-labels">
        <span class="fleet-title">
          <b :title="item.name">{{ item.name }}</b>
        </span>
        <span class="fleet-model">
          <span :title="model">{{ model }}</span>
          <i
            v-if="item.extra_models?.length"
            :title="t('monitorCommon.extraModelsCount', { n: item.extra_models.length })"
          >
            +{{ item.extra_models.length }}
          </i>
        </span>
      </span>
    </span>
    <span class="vm-chip" :data-health="state" :title="statusLabel(item.primary_status)">
      <i />
      {{ t(healthLabels[state]) }}
    </span>
    <span class="fleet-metric fleet-availability">
      <span class="fleet-key">{{ t(`channelStatus.detailColumns.availability${window}`) }}</span>
      <strong>
        <b>{{ rate == null ? '—' : rate.toFixed(2) }}</b>
        <small v-if="rate != null">%</small>
      </strong>
    </span>
    <span class="fleet-metric fleet-latency">
      <span class="fleet-key">{{ t('monitorCommon.dialogLatency') }}</span>
      <strong>
        <b>{{ latency(item.primary_latency_ms) }}</b>
        <small v-if="item.primary_latency_ms != null">ms</small>
      </strong>
    </span>
    <span class="fleet-metric fleet-ping">
      <span class="fleet-key">{{ t('monitorCommon.endpointPing') }}</span>
      <strong>
        <b>{{ latency(item.primary_ping_latency_ms) }}</b>
        <small v-if="item.primary_ping_latency_ms != null">ms</small>
      </strong>
    </span>
    <span class="fleet-trace">
      <MonitorTimeline compact :buckets="item.timeline" />
      <span class="fleet-caption">
        <Icon class="vi" name="chart" aria-hidden="true" />
        {{ t('channelStatus.fleet.history', { n: 60 }) }}
      </span>
    </span>
    <span class="fleet-more" :title="t('channelStatus.fleet.details')">
      <span>{{ t(expanded ? 'common.collapse' : 'channelStatus.fleet.details') }}</span>
      <Icon name="chevronDown" class="vi" aria-hidden="true" />
    </span>
    <MonitorQuotaView v-if="quotaVisible" class="fleet-quota" :snapshot="item.latest_quota" />
  </button>
</template>

<script setup lang="ts">
import { computed } from 'vue'
import { useI18n } from 'vue-i18n'
import type { UserMonitorDetail, UserMonitorView } from '@/api/channelMonitor'
import Icon from '@/components/icons/Icon.vue'
import MonitorQuotaView from '@/components/common/MonitorQuotaView.vue'
import { useChannelMonitorFormat } from '@/composables/useChannelMonitorFormat'
import { isChannelMonitorQuotaVisible } from '@/utils/featureFlags'
import type { MonitorWindow } from './MonitorHero.vue'
import MonitorTimeline from './MonitorTimeline.vue'
import ProviderIcon from './ProviderIcon.vue'
import { health, healthLabels, latency } from './monitorFleet'

const props = defineProps<{
  item: UserMonitorView
  window: MonitorWindow
  detail?: UserMonitorDetail
  expanded: boolean
}>()
const { t } = useI18n()
const { formatMonitorModel, providerLabel, statusLabel } = useChannelMonitorFormat()
const state = computed(() => health(props.item.primary_status))
const model = computed(() => formatMonitorModel(props.item.primary_model))
const quotaVisible = computed(() => !!props.item.latest_quota && isChannelMonitorQuotaVisible())
const rate = computed(() => {
  if (state.value === 'pending') return null
  if (props.window === '7d') return props.item.availability_7d
  const primary = props.detail?.models?.find((entry) => entry.model === props.item.primary_model)
  return primary?.[`availability_${props.window}`]
})
</script>
