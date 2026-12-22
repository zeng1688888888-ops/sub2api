<template>
  <section v-if="skin === 'bolt'" class="shortcuts" :aria-label="t('dashboard.quickActions')">
    <div class="card shortcut-hero">
      <img class="mascot" src="@/assets/velora/rabbit.webp" alt="" />
      <svg v-for="n in 3" :key="n" :class="`spark spark-${n}`" viewBox="0 0 44 44" aria-hidden="true">
        <path
          d="M22 1C24 17 27 19 43 22 27 24 25 28 22 43 19 27 17 25 1 22 17 19 20 16 22 1Z"
          fill="currentColor"
          stroke="#201e26"
          stroke-width="2"
          stroke-linejoin="round"
        />
      </svg>
      <svg class="zap" viewBox="0 0 60 69" aria-hidden="true">
        <path
          d="M29 3 3 40l22-4-9 30 40-44-21 3L51 3Z"
          stroke="#21192b"
          fill="#d9ff45"
          stroke-width="3.6"
          stroke-linejoin="round"
        />
      </svg>
      <h3>
        {{ t('dashboard.quickActions') }}
        <svg viewBox="0 0 38 30" aria-hidden="true">
          <path
            d="m3 13 5-10m3 15L24 7m-8 18 17-3"
            fill="none"
            stroke="currentColor"
            stroke-width="3.6"
            stroke-linecap="round"
          />
        </svg>
      </h3>
      <router-link class="shortcut-key" to="/keys?create=1" :title="t('dashboard.generateNewKey')">
        <Icon name="key" size="sm" :stroke-width="2.3" />{{ t('dashboard.createApiKey') }}
        <Icon name="arrowRight" size="sm" class="arrow" :stroke-width="2.3" />
      </router-link>
    </div>
    <router-link v-for="action in shortcuts" :key="action.to" class="card shortcut" :to="action.to">
      <img :src="action.art" alt="" />
      <span
        >{{ t(action.title) }}<small>{{ t(action.hint) }}</small></span
      >
      <Icon class="arrow" name="arrowRight" :stroke-width="2" />
    </router-link>
    <router-link
      v-if="canUseBatchImage"
      to="/batch-image"
      class="card shortcut batch"
      :title="t('dashboard.batchImageAgentDesc')"
    >
      <Icon name="sparkles" />{{ t('dashboard.batchImageAgent') }}
      <Icon class="arrow" name="arrowRight" :stroke-width="2" />
    </router-link>
  </section>
  <section v-else-if="skin === 'drift'" class="card p-4">
    <h3 class="pixel-heading mb-4">{{ t('dashboard.quickActions') }}</h3>
    <div class="pixel-row">
      <router-link v-for="action in actions" :key="action.to" :to="action.to" class="pixel-button"><Icon :name="action.icon" size="xs" />{{ t(action.title) }}</router-link>
    </div>
  </section>
  <div v-else class="card">
    <div class="border-b border-gray-100 px-6 py-4 dark:border-dark-700">
      <h2 class="text-lg font-semibold text-gray-900 dark:text-white">
        {{ t('dashboard.quickActions') }}
      </h2>
    </div>
    <div class="space-y-3 p-4">
      <router-link
        v-for="action in actions"
        :key="action.to"
        :to="action.to"
        class="group flex w-full items-center gap-4 rounded-xl bg-gray-50 p-4 text-left transition-all duration-200 hover:bg-gray-100 dark:bg-dark-800/50 dark:hover:bg-dark-800"
      >
        <div
          class="flex h-12 w-12 flex-shrink-0 items-center justify-center rounded-xl transition-transform group-hover:scale-105"
          :class="action.color"
        >
          <Icon :name="action.icon" size="lg" />
        </div>
        <div class="min-w-0 flex-1">
          <p class="text-sm font-medium text-gray-900 dark:text-white">{{ t(action.title) }}</p>
          <p class="text-xs text-gray-500 dark:text-dark-400">{{ t(action.hint) }}</p>
        </div>
        <Icon
          name="chevronRight"
          size="md"
          class="text-gray-400 transition-colors group-hover:text-primary-500 dark:text-dark-500"
        />
      </router-link>
    </div>
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted } from 'vue'
import { useI18n } from 'vue-i18n'
import Icon from '@/components/icons/Icon.vue'
import { skin } from '@/composables/appearance'
import { useBatchImageAccess } from '@/composables/useBatchImageAccess'
import usageArt from '@/assets/velora/bolt-usage.svg'
import giftArt from '@/assets/velora/bolt-gift.svg'

const { t } = useI18n()
const { canUseBatchImage, refreshBatchImageAccess } = useBatchImageAccess()
const shortcuts = [
  { to: '/usage', art: usageArt, title: 'dashboard.logs', hint: 'dashboard.logsHint' },
  { to: '/redeem', art: giftArt, title: 'dashboard.redeemCode', hint: 'dashboard.redeemHint' },
]
const actions = computed(() =>
  (
    [
      {
        to: '/keys?create=1',
        icon: 'key',
        title: 'dashboard.createApiKey',
        hint: 'dashboard.generateNewKey',
        color: 'bg-primary-100 text-primary-600 dark:bg-primary-900/30 dark:text-primary-400',
      },
      {
        to: '/usage',
        icon: 'chart',
        title: 'dashboard.viewUsage',
        hint: 'dashboard.checkDetailedLogs',
        color: 'bg-emerald-100 text-emerald-600 dark:bg-emerald-900/30 dark:text-emerald-400',
      },
      {
        to: '/batch-image',
        icon: 'sparkles',
        title: 'dashboard.batchImageAgent',
        hint: 'dashboard.batchImageAgentDesc',
        color: 'bg-sky-100 text-sky-600 dark:bg-sky-900/30 dark:text-sky-400',
      },
      {
        to: '/redeem',
        icon: 'gift',
        title: 'dashboard.redeemCode',
        hint: 'dashboard.addBalanceWithCode',
        color: 'bg-amber-100 text-amber-600 dark:bg-amber-900/30 dark:text-amber-400',
      },
    ] as const
  ).filter((action) => action.to !== '/batch-image' || canUseBatchImage.value),
)

onMounted(() => {
  void refreshBatchImageAccess()
})
</script>

<style scoped>
.shortcuts {
  display: grid;
  container-type: inline-size;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  grid-template-rows: 1.74fr 1fr;
  gap: var(--gap);
}
.shortcuts .shortcut-hero {
  grid-column: 1 / -1;
  position: relative;
  overflow: hidden;
  isolation: isolate;
  display: flex;
  align-items: flex-start;
  flex-direction: column;
  justify-content: center;
  gap: clamp(18px, 1.7vw, 28px);
  padding: var(--inset) calc(var(--inset) * 1.2);
  min-height: 144px;
  color: #1d1924;
  background: linear-gradient(105deg, #e7dcff 2%, #d7c2ff 56%, #b893ff 120%);
}
.shortcut-hero::before {
  content: '';
  position: absolute;
  inset: 0;
  background: radial-gradient(#8460d78c 1.2px, transparent 1.55px) 0 0 / 8px 8px;
  mask-image: linear-gradient(105deg, transparent 23%, #0006 50%, black);
  z-index: -2;
}
.mascot,
.spark,
.zap {
  position: absolute;
  pointer-events: none;
  z-index: -1;
}
.mascot {
  width: 49%;
  right: -1.5%;
  top: 8%;
  transform: rotate(9deg);
  transform-origin: 50% 35%;
  filter: drop-shadow(0 7px 6px #45166922);
}
.spark-1 {
  width: 5.8%;
  left: 46%;
  top: 40%;
  color: #fffefb;
  transform: rotate(-10deg);
}
.spark-2 {
  width: 3.6%;
  left: 54.5%;
  top: 27%;
  color: #fffefb;
}
.spark-3 {
  width: 5%;
  right: 3.6%;
  bottom: 9%;
  color: #eeff95;
}
.zap {
  width: 7%;
  right: 2%;
  top: 22%;
  transform: rotate(11deg);
}
.shortcut-hero h3 {
  font-size: clamp(20px, 1.6vw, 26px);
  font-weight: 800;
  letter-spacing: -0.035em;
}
.shortcut-hero h3 svg {
  display: inline-block;
  width: 1.15em;
  transform: translateY(-0.21em);
}
.shortcut-key,
.shortcut {
  display: flex;
  align-items: center;
  gap: 9px;
  transition:
    transform 0.18s,
    box-shadow 0.18s;
}
.shortcut-key {
  height: clamp(42px, 3.2vw, 52px);
  padding: 0 clamp(13px, 1vw, 18px);
  background: var(--v-pop);
  color: #17171b;
  border: 1.8px solid #1c1923;
  box-shadow: 2px 3px #1c1923;
  border-radius: 10px;
  font-size: var(--body);
  font-weight: 740;
}
.arrow {
  transform: rotate(-45deg);
}
.shortcut-key .arrow {
  margin-left: 0.6vw;
}
.shortcut {
  min-width: 0;
  gap: clamp(10px, 1vw, 16px);
  padding: clamp(13px, 1.4vw, 24px);
  font-size: clamp(15px, 1.12vw, 19px);
  font-weight: 750;
}
.shortcut img {
  width: clamp(36px, 8.5cqw, 56px);
  transform: rotate(-8deg);
}
.shortcut:nth-child(3) img {
  transform: rotate(9deg);
}
.dark .shortcut img {
  filter: drop-shadow(1px 0 #fff) drop-shadow(-1px 0 #fff) drop-shadow(0 1px #fff)
    drop-shadow(0 -1px #fff);
}
.shortcut span {
  line-height: 1.3;
}
.shortcut small {
  display: block;
  margin-top: 5px;
  font-size: var(--fine);
  font-weight: 450;
  color: var(--mute);
}
.shortcut .arrow {
  align-self: flex-start;
  margin-left: auto;
  flex-shrink: 0;
}
.shortcut.batch {
  grid-column: 1 / -1;
  padding-block: 12px;
}
@media (hover: hover) and (prefers-reduced-motion: no-preference) {
  .shortcuts a:hover {
    transform: translate(-1px, -2px);
    box-shadow: 3px 5px #1c1923;
  }
}
@container (max-width: 475px) {
  .shortcut {
    padding: 12px 8px;
    justify-content: center;
    gap: 8px;
  }
  .shortcut .arrow {
    display: none;
  }
  .shortcut-key {
    gap: 6px;
    padding: 0 10px;
  }
  .mascot {
    width: 55%;
    right: -5%;
    top: 6%;
  }
  .spark-1 {
    left: 45%;
    top: 33%;
  }
  .spark-2 {
    left: 50%;
    top: 18%;
  }
}
@container (max-width: 365px) {
  .shortcut {
    font-size: 14px;
    gap: 5px;
  }
  .shortcut small {
    font-size: 10px;
  }
  .shortcut-key .arrow {
    display: none;
  }
  .mascot {
    width: 59%;
    right: -8%;
  }
  .shortcut-hero h3 {
    font-size: 18px;
  }
}
@container (min-width: 625px) {
  .shortcuts .shortcut-hero {
    min-height: 196px;
  }
  .mascot {
    width: 41%;
    right: 2%;
  }
}
</style>
