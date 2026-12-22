<template>
  <section class="card bolt-panel model-panel">
    <div class="bolt-head">
      <h3>
        <svg
          viewBox="0 0 24 24"
          fill="none"
          stroke="currentColor"
          stroke-width="2"
          stroke-linejoin="round"
          aria-hidden="true"
        >
          <path d="M10 3a9.2 9.2 0 1 0 11 11H10ZM14 2v8h8a9.6 9.6 0 0 0-8-8Z" />
        </svg>
        {{ t('dashboard.modelDistribution') }}
      </h3>
      <span class="model-caption"
        >{{ t(metric === 'requests' ? 'dashboard.requestCount' : metrics[metric]) }} /
        {{ t('dashboard.share') }}</span
      >
    </div>
    <div v-if="loading || !rows.length" class="grid flex-1 place-items-center text-sm">
      <LoadingSpinner v-if="loading" />
      <span v-else>{{ t('dashboard.noDataAvailable') }}</span>
    </div>
    <div v-else class="model-body" @pointerleave="selected = null">
      <div class="model-ring">
        <svg viewBox="-55 -55 110 110" aria-hidden="true" @pointerleave="selected = null">
          <circle
            v-for="row in rows"
            :key="row.model"
            r="41"
            fill="none"
            pathLength="100"
            :stroke="row.color"
            :stroke-width="row === current ? 19 : 16"
            :stroke-dasharray="`${row.arc} ${100 - row.arc}`"
            :stroke-dashoffset="-row.offset"
            :opacity="current && row !== current ? 0.48 : 1"
            @pointerenter="selected = row.model"
          >
            <title>{{ row.model }} · {{ row.percent }}</title>
          </circle>
        </svg>
        <div class="ring-center">
          <template v-if="current">
            <b>{{ current.percent }}</b>
            <small>{{ metricValue(current.value, metric) }}</small>
          </template>
          <template v-else>
            <strong>{{ rows.length }}</strong>
            <small>{{ t('dashboard.modelUnit', rows.length) }}</small>
          </template>
        </div>
      </div>
      <ul class="model-list" @pointerleave="selected = null">
        <li
          v-for="row in rows"
          :key="row.model"
          :class="{ active: current === row }"
          tabindex="0"
          :title="`${row.model} · ${row.value.toLocaleString()} · ${row.percent}`"
          @pointerenter="selected = row.model"
          @focus="selected = row.model"
          @blur="selected = null"
        >
          <i :style="{ background: row.color }" />
          <span class="truncate">{{ row.model }}</span>
          <span class="model-value">{{ metricValue(row.value, metric) }}</span>
          <b>{{ row.percent }}</b>
        </li>
      </ul>
    </div>
  </section>
</template>

<script setup lang="ts">
import { computed, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import type { ModelStat } from '@/types'
import LoadingSpinner from '@/components/common/LoadingSpinner.vue'
import { modelShares, metrics, metricValue, type UsageMetric } from './usageMetrics'

const props = defineProps<{ models: ModelStat[]; metric: UsageMetric; loading: boolean }>()
const { t } = useI18n()
const selected = ref<string | null>(null)
const rows = computed(() => {
  const shares = modelShares(props.models, props.metric)
  let offset = 0
  return shares.map((row) => {
    const gap = shares.length === 1 ? 0 : Math.min(0.55, row.share * 0.15)
    const segment = { ...row, offset: offset + gap / 2, arc: row.share - gap }
    offset += row.share
    return segment
  })
})
const current = computed(() => rows.value.find((row) => row.model === selected.value))
</script>

<style scoped>
.model-panel {
  container-type: inline-size;
}
.model-caption,
.model-value,
.ring-center small {
  font-size: var(--fine);
  color: var(--mute);
  font-weight: 500;
}
.model-body {
  display: grid;
  flex: 1;
  align-items: center;
  grid-template-columns: 39% minmax(0, 1fr);
  gap: 4%;
  padding-top: 10px;
}
.model-ring {
  display: grid;
  position: relative;
  place-items: center;
  margin-left: -6%;
}
.model-ring svg {
  width: 100%;
  max-width: 230px;
  transform: rotate(-90deg);
}
.model-ring circle {
  transition:
    opacity 0.15s,
    stroke-width 0.15s;
}
.ring-center {
  position: absolute;
  display: grid;
  text-align: center;
  pointer-events: none;
}
.ring-center strong {
  font:
    700 clamp(24px, 8cqw, 40px)/1.2 Arial,
    sans-serif;
}
.ring-center b {
  font:
    700 clamp(14px, 5.2cqw, 26px)/1.4 Arial,
    sans-serif;
}
.model-list {
  max-height: calc(5 * var(--row));
  overflow: auto;
  scrollbar-width: thin;
}
.model-list li {
  height: var(--row);
  display: grid;
  grid-template-columns: auto minmax(0, 1fr) auto 3.55em;
  align-items: center;
  gap: 8px;
  font-size: var(--body);
  font-weight: 500;
  outline-offset: -2px;
}
.model-list li + li {
  border-top: 1px solid var(--rule);
}
.model-list li.active {
  color: var(--v-focus);
}
.model-list i {
  height: 9px;
  width: 9px;
  border-radius: 3px;
}
.model-list b {
  text-align: right;
}
@container (max-width: 415px) {
  .model-body {
    grid-template-columns: 35% minmax(0, 1fr);
    gap: 3%;
  }
  .model-list li {
    grid-template-columns: auto minmax(0, 1fr) auto;
    gap: 6px;
  }
  .model-value {
    display: none;
  }
}
@container (max-width: 310px) {
  .model-caption,
  .ring-center small {
    font-size: 10px;
  }
  .model-list li {
    font-size: 12px;
    gap: 4px;
  }
  .ring-center b {
    font-size: 12px;
  }
}
</style>
