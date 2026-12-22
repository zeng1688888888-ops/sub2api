<template>
  <section class="history-stats" :aria-label="t('dashboard.analysis')">
    <article class="card requests">
      <div class="art" aria-hidden="true">
        <img src="@/assets/velora/rabbit.webp" alt="" />
        <svg v-for="n in 3" :key="n" viewBox="0 0 32 32">
          <path d="M16 1Q18 14 31 16Q18 18 16 31Q14 18 1 16Q14 14 16 1Z" stroke="#1b1921" stroke-width="2" fill="currentColor" />
        </svg>
      </div>
      <h3>{{ t('usage.totalRequests') }}</h3>
      <strong :title="requests.toLocaleString()">{{ requests >= 100000 ? tokenCount(requests) : requests.toLocaleString() }}</strong>
      <p>{{ average }}</p>
    </article>
    <article class="card tokens">
      <Icon name="cube" class="stamp" />
      <h3>{{ t('usage.totalTokens') }}</h3>
      <strong :title="stats.total_tokens?.toLocaleString()">{{ tokenCount(stats.total_tokens) }}</strong>
      <div class="token-parts">
        <span>{{ t('usage.in') }} {{ tokenCount(stats.total_input_tokens) }}</span>
        <span>{{ t('usage.out') }} {{ tokenCount(stats.total_output_tokens) }}</span>
        <span>{{ t('usage.cacheTotal') }} {{ tokenCount(stats.total_cache_tokens) }}</span>
        <HelpTooltip width-class="w-52">
          <template #trigger><Icon name="infoCircle" size="xs" /></template>
          <p v-for="part in tokenParts" :key="part.label" class="flex justify-between gap-2">
            {{ part.label }} <b>{{ (part.value ?? 0).toLocaleString() }}</b>
          </p>
        </HelpTooltip>
      </div>
    </article>
    <article class="card spend">
      <Icon name="dollar" class="stamp" />
      <h3>{{ t('usage.history.spent') }}</h3>
      <strong :title="`$${stats.total_actual_cost}`">{{ cost(stats.total_actual_cost) }}</strong>
      <p>{{ t('usage.standardCost') }} <s>{{ cost(stats.total_cost) }}</s>
        <b v-if="saved > 0">{{ t('usage.history.saved', { percent: saved }) }}</b>
      </p>
    </article>
    <article class="card time">
      <Icon name="clock" class="stamp" />
      <h3>{{ t('usage.avgDuration') }}</h3>
      <strong>{{ duration(stats.average_duration_ms) }}</strong>
      <p v-if="latency" :title="t('usage.history.pageHint')">
        <span>{{ t('usage.history.pageP95') }} <b>{{ duration(latency.p95) }}</b></span>
        <span class="bars" aria-hidden="true">
          <i v-for="(height, index) in latency.bars" :key="index" :style="{ height: `${height}%` }" />
        </span>
      </p>
      <p v-else>{{ t('usage.inSelectedRange') }}</p>
    </article>
  </section>
</template>

<script setup lang="ts">
import { computed } from 'vue'
import { useI18n } from 'vue-i18n'
import Icon from '@/components/icons/Icon.vue'
import HelpTooltip from '@/components/common/HelpTooltip.vue'
import type { UsageLog, UsageStatsResponse } from '@/types'
import { cost, duration, pageLatency, requestAverage, tokenCount } from './historyMetrics'

const props = defineProps<{
  stats: UsageStatsResponse
  logs: UsageLog[]
  start: string
  end: string
  hourly: boolean
}>()
const { t } = useI18n()
const requests = computed(() => props.stats.total_requests ?? 0)
const average = computed(() => {
  const count = requestAverage(requests.value, props.start, props.end, props.hourly)
  return t(props.hourly ? 'usage.history.hourly' : 'usage.history.daily', { count })
})
const tokenParts = computed(() => [
  { label: t('usage.in'), value: props.stats.total_input_tokens },
  { label: t('usage.out'), value: props.stats.total_output_tokens },
  { label: t('usage.cacheCreationTokensLabel'), value: props.stats.total_cache_creation_tokens ?? 0 },
  { label: t('usage.cacheReadTokensLabel'), value: props.stats.total_cache_read_tokens ?? 0 },
])
const saved = computed(() => {
  const { total_cost: standard, total_actual_cost: actual } = props.stats
  return standard > 0 ? +((1 - actual / standard) * 100).toFixed(1) : 0
})
const latency = computed(() => pageLatency(props.logs))
</script>

<style scoped>
.history-stats {
  display: grid;
  grid-template-columns: 1.04fr 1.13fr 1fr .94fr;
  gap: var(--gap);
}
.history-stats article {
  position: relative;
  isolation: isolate;
  min-width: 0;
  container-type: inline-size;
  display: flex;
  flex-direction: column;
  justify-content: center;
  gap: 8px;
  min-height: clamp(120px, 9.35vw, 151px);
  padding: calc(var(--inset) * .7) var(--inset);
}
h3 { font-size: var(--body); font-weight: 700; padding-right: 1.6em; }
strong {
  font: 750 clamp(27px, 2.45vw, 42px)/1.08 Arial, sans-serif;
  letter-spacing: -.05em;
  overflow-wrap: anywhere;
}
article > p, .token-parts {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 2px 5px;
  font-size: var(--fine);
  color: var(--mute);
}
.token-parts > span { white-space: nowrap; }
.token-parts > span + span::before { content: '· '; }
.token-parts :deep(.group) { margin-left: -2px; }
.history-stats .requests { background: var(--v-pop); color: #19191d; }
.requests p { color: #454b22; }
.requests h3, .requests p, .requests strong { width: 53%; padding: 0; }
.art {
  position: absolute;
  inset: 0;
  z-index: -1;
  pointer-events: none;
  border-radius: inherit;
  overflow: hidden;
}
.art::before {
  content: '';
  position: absolute;
  inset: 0;
  background: radial-gradient(#354b1570 1px, transparent 1.3px) 0 0 / 8px 8px;
  mask-image: linear-gradient(95deg, transparent 33%, black);
}
.art img { position: absolute; width: min(60%, 211px); right: -3%; top: 5%; transform: rotate(10deg); transform-origin: 50% 35%; }
.art svg { position: absolute; width: 22px; color: white; top: 17%; right: min(50%, 180px); }
.art svg:nth-of-type(2) { top: 33%; right: min(56%, 207px); width: 13px; color: #bc9aff; }
.art svg:last-child { top: 68%; right: 4%; width: 18px; }
.history-stats .tokens { background: linear-gradient(115deg, var(--v-soft), color-mix(in srgb,var(--v-soft) 64%,var(--v-panel))); }
.stamp {
  position: absolute;
  top: clamp(12px, 1.2vw, 20px);
  right: clamp(12px, 1.3vw, 22px);
  width: clamp(27px, 2.35vw, 36px);
  height: auto;
  background: #b995ff;
  color: #1b1921;
  padding: 5px;
  border-radius: 26%;
  transform: rotate(-8deg);
  border: 1.5px solid;
  box-shadow: 1px 2px;
}
.spend .stamp { background: #97e5c7; transform: rotate(8deg); }
.time .stamp { background: #ffde83; }
.spend b, .spend strong { color: var(--spend); }
.time p { justify-content: space-between; }
.bars { display: flex; align-items: flex-end; justify-content: end; gap: 2px; height: 19px; width: 35%; }
.bars i { flex: 1; min-height: 2px; max-width: 6px; border-radius: 2px 2px 0 0; background: #ad86f9; }
.bars i:last-child { background: var(--v-focus); }
@container (width < 265px) {
  .token-parts { column-gap: 8px; }
  .token-parts > span + span::before { content: none; }
  .art img { top: 10%; }
  .art svg:first-of-type { width: 17px; }
  .art svg:nth-of-type(2) { display: none; }
}
@container (width < 188px) {
  strong { font-size: clamp(19px, 16cqw, 26px); }
  .stamp { width: 22px; height: 22px; padding: 3px; top: 10px; right: 10px; border-radius: 6px; }
  h3 { font-size: 12px; }
  .bars, .art svg { display: none; }
  .token-parts { font-size: 11px; }
  .art img { right: -8%; top: 16%; width: 64%; }
  .requests p { font-size: 10.5px; }
}
@container (width < 139px) {
  .stamp { display: none; }
  h3 { padding-right: 0; }
  .requests p { width: 61%; font-size: 10px; }
  .requests .art img { width: 55%; top: 23%; right: -10%; }
}
@media (max-width: 960px) {
  .history-stats { grid-template-columns: repeat(2, minmax(0, 1fr)); }
  .history-stats article { min-height: 110px; gap: 6px; }
  .art img { width: min(60%, 170px); right: 0; }
}
@media (max-width: 540px) {
  .history-stats article { padding: 11px; min-height: 102px; }
  .art img { right: -8%; }
}
</style>
