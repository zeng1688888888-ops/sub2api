<template>
  <div class="px-stats">
    <div
      v-for="period in periods"
      :key="period"
      :class="period === 'today' ? ['px-today', { simple }] : 'px-totals card'"
    >
      <template v-if="period === 'today'">
        <article v-if="!simple" class="card wallet">
          <button
            class="pixel-row"
            :aria-label="t(masked ? 'velora.reveal' : 'velora.hide')"
            @click="masked = !masked"
          >
            <img :src="art.money" alt="" />{{ t('dashboard.availableBalance') }}
            <Icon :name="masked ? 'eyeOff' : 'eye'" size="xs" />
          </button>
          <strong>{{ masked ? '••••••' : balance }}</strong>
          <router-link :to="canPurchase ? '/purchase' : '/redeem'" class="pixel-link"
            >{{ t(canPurchase ? 'velora.topUp' : 'nav.redeem') }} ›</router-link
          >
        </article>
        <article class="card requests">
          <h3><img :src="art.flash" alt="" />{{ t('dashboard.todayRequests') }}</h3>
          <strong>{{ stats.today_requests.toLocaleString() }}</strong>
          <p>
            {{ t('pixel.allTime') }} {{ t('dashboard.requests') }}
            <b>{{ stats.total_requests.toLocaleString() }}</b>
          </p>
        </article>
      </template>
      <article v-else>
        <h3><img :src="art.keys" alt="" />{{ t('dashboard.apiKeys') }}</h3>
        <strong>{{ stats.total_api_keys }}</strong>
        <router-link class="pixel-link" to="/keys"
          >{{ t('pixel.activeKeys', { count: stats.active_api_keys }) }} ·
          {{ t('pixel.inactiveKeys', { count: stats.total_api_keys - stats.active_api_keys }) }} ›</router-link
        >
      </article>
      <article :class="{ card: period === 'today' }" class="tokens">
        <h3>
          <img :src="period === 'today' ? art.gem : art.usage" alt="" />{{
            t(period === 'today' ? 'dashboard.todayTokens' : 'dashboard.totalTokens')
          }}
        </h3>
        <strong :title="String(stats[`${period}_tokens`])">{{
          tokenCount(stats[`${period}_tokens`])
        }}</strong>
        <p>
          {{ t('dashboard.input') }} {{ tokenCount(stats[`${period}_input_tokens`]) }} ·
          {{ t('dashboard.output') }} {{ tokenCount(stats[`${period}_output_tokens`]) }}
        </p>
        <p>
          {{ t('dashboard.cache') }}
          {{ tokenCount(stats[`${period}_cache_creation_tokens`] + stats[`${period}_cache_read_tokens`]) }}
          <button class="pixel-link" :aria-label="t('pixel.cacheInfo')" @click="cache = period">
            {{ t('pixel.cacheInfo') }} ›
          </button>
        </p>
      </article>
      <article v-if="period === 'today'" class="card spend">
        <h3><img :src="art.pig" alt="" />{{ t('dashboard.todayCost') }}</h3>
        <strong :title="String(stats.today_actual_cost)">{{
          metricValue(stats.today_actual_cost, 'actual_cost')
        }}</strong>
        <p>{{ t('dashboard.standard') }} {{ metricValue(stats.today_cost, 'actual_cost') }}</p>
        <p>
          {{ t('pixel.allTime') }} {{ metricValue(stats.total_actual_cost, 'actual_cost') }} /
          {{ metricValue(stats.total_cost, 'actual_cost') }}
        </p>
      </article>
      <template v-else>
        <article class="performance">
          <h3><img :src="art.monitor" alt="" />{{ t('dashboard.performance') }}</h3>
          <strong>{{ stats.rpm }}<small> RPM</small></strong>
          <p>
            <b>{{ stats.tpm.toLocaleString() }}</b> TPM
          </p>
        </article>
        <article class="performance">
          <h3><img :src="art.orders" alt="" />{{ t('dashboard.avgResponse') }}</h3>
          <strong>{{ duration(stats.average_duration_ms) }}</strong>
          <p>{{ t('dashboard.averageTime') }}</p>
        </article>
      </template>
    </div>
  </div>
  <BaseDialog :show="!!cache" :title="t('pixel.cacheInfo')" width="narrow" @close="cache = null">
    <div v-if="cache" class="space-y-3 text-sm">
      <h3 class="pixel-heading">
        {{ t(cache === 'today' ? 'dashboard.todayTokens' : 'dashboard.totalTokens') }}
      </h3>
      <p>
        {{ t('usage.cacheCreationTokensLabel') }}
        <b>{{ stats[`${cache}_cache_creation_tokens`].toLocaleString() }}</b>
      </p>
      <p>
        {{ t('usage.cacheReadTokensLabel') }}
        <b>{{ stats[`${cache}_cache_read_tokens`].toLocaleString() }}</b>
      </p>
    </div>
  </BaseDialog>
</template>
<script setup lang="ts">
import { ref } from 'vue'
import { useI18n } from 'vue-i18n'
import { balanceMasked as masked } from '@/composables/appearance'
import type { UserDashboardStats } from '@/api/usage'
import BaseDialog from '@/components/common/BaseDialog.vue'
import Icon from '@/components/icons/Icon.vue'
import { metricValue } from '../dashboard/usageMetrics'
import { duration, tokenCount } from '../usage/historyMetrics'
import { art } from './pixelArt'
const { t } = useI18n()
const periods = ['today', 'total'] as const
const cache = ref<(typeof periods)[number] | null>(null)
defineProps<{ stats: UserDashboardStats; balance: string; simple: boolean; canPurchase?: boolean }>()
</script>
<style scoped>
.px-today, .px-totals { display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); }
.px-today { gap: var(--px-gap); }
.px-today.simple { grid-template-columns: repeat(3, minmax(0, 1fr)); }
.px-stats article {
  display: flex;
  flex-direction: column;
  align-items: flex-start;
  overflow-wrap: anywhere;
  min-width: 0;
}
.px-today article { min-height: clamp(149px, 11.2vw, 172px); padding: clamp(15px, 1.3vw, 22px); }
.px-stats h3, .px-stats article > button {
  display: flex;
  align-items: center;
  gap: 10px;
  font-size: clamp(14px, 1.05vw, 16px);
  font-weight: 650;
  line-height: 1.3;
}
.px-stats img { width: 22px; height: 22px; object-fit: contain; image-rendering: pixelated; }
.px-stats strong {
  font-weight: 750;
  font-size: clamp(28px, 2.25vw, 36px);
  font-variant-numeric: tabular-nums lining-nums;
  line-height: 1.18;
  letter-spacing: -.035em;
  margin: 9px 0 auto;
  padding-bottom: 6px;
  max-width: 100%;
}
.px-stats small { font-size: 13px; letter-spacing: 0; }
.px-stats p, .px-stats .pixel-link { font-size: clamp(12px, .9vw, 14px); line-height: 1.55; }
.px-stats p { color: var(--px-muted); }
.px-stats b { color: var(--v-ink); }
.px-stats .card.wallet {
  position: relative;
  isolation: isolate;
  overflow: hidden;
  color: white;
  background: linear-gradient(115deg,#31295e 5%, #4e3f95 85%);
  border-color: #453885;
  box-shadow: inset 0 2px #d9d6ff3b, 0 2px #342661, 0 10px 22px -9px #38207952;
}
.wallet::before, .wallet::after {
  content: '';
  position: absolute;
  inset: 0;
  image-rendering: pixelated;
  z-index: -1;
}
.wallet::before {
  background: url('@/assets/velora/pixel/nscape.webp') 50% 27% / cover;
  mask-image: linear-gradient(110deg, transparent, #0002 33%, #0009 82%);
}
.wallet::after {
  background: url('@/assets/velora/pixel/treasure.png') right 6% bottom 12% / min(38%, 118px) auto no-repeat;
  filter: drop-shadow(0 4px 0 #2b235e6e) drop-shadow(0 0 12px #ffc44230);
}
.wallet .pixel-row { flex-wrap: nowrap; text-align: left; }
.wallet .pixel-row :is(img,svg) { flex-shrink: 0; }
.wallet strong { color: #fff9ea; text-shadow: 0 2px #28204c; }
.wallet > .pixel-link {
  padding: 4px 12px;
  background: #ffe183;
  color: #352752;
  font-weight: 750;
  border-radius: 6px;
  box-shadow: inset 0 -2px #ffac52, 0 2px #261f4a;
  text-decoration: none;
}
.wallet > .pixel-link:hover { background: #ffefa5; }
.px-totals {
  margin-top: var(--px-gap);
  padding-block: clamp(14px, 1.2vw, 20px);
  background: linear-gradient(116deg, var(--v-panel) 55%, var(--px-wash));
}
.px-totals article { padding-inline: clamp(15px, 1.6vw, 28px); }
.px-totals article + article { border-left: 1px solid var(--px-rule); }
.px-totals h3 { font-size: 14px; gap: 7px; }
.px-totals strong { font-size: clamp(22px, 1.8vw, 29px); margin: 7px 0 0; padding-bottom: 4px; }
@media (max-width: 900px) {
  .px-today, .px-totals { grid-template-columns: repeat(2, minmax(0, 1fr)); }
  .px-totals article:nth-child(odd) { border-left: 0; }
  .px-totals article:nth-child(n+3) { margin-top: 13px; border-top: 1px solid var(--px-rule); padding-top: 13px; }
}
@media (max-width: 620px) {
  .px-today.simple { grid-template-columns: repeat(2, minmax(0,1fr)); }
  .simple .requests { grid-column: 1/-1; min-height: auto; }
  .px-stats article { padding-inline: 12px; }
  .px-today article { min-height: 136px; padding-block: 12px; }
  .px-stats strong { font-size: clamp(21px, 6vw, 25px); }
  .px-stats h3, .px-stats article > button { gap: 6px; font-size: 13px; }
  .px-stats img { width: 19px; height: 19px; }
  .px-stats p, .px-stats .pixel-link { font-size: 11.5px; }
  .wallet::after { background-position: right 5% bottom 8%; }
  .wallet .pixel-row { gap: 4px; }
  .wallet > .pixel-link { padding-inline: 9px; }
}
</style>
