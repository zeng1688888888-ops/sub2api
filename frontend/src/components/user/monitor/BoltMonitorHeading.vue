<template>
  <div class="monitor-heading">
    <h2>
      <span class="stamp" aria-hidden="true">
        <svg
          viewBox="0 0 28 28"
          fill="none"
          stroke="currentColor"
          stroke-linecap="round"
          stroke-linejoin="round"
          stroke-width="2"
        >
          <rect x="2.5" y="3.5" width="23" height="17" rx="3" />
          <path d="M5 12h4l2-5 4.5 10 2-5H22M14 21v3M9 24h10" />
        </svg>
      </span>
      {{ t('channelStatus.title') }}
      <svg class="strokes" viewBox="0 0 24 24" aria-hidden="true">
        <path
          d="m3 12 5-10m1 13L19 6m-6 14 9-2"
          fill="none"
          stroke="currentColor"
          stroke-width="2.8"
          stroke-linecap="round"
        />
      </svg>
    </h2>
    <div class="toolbar">
      <div class="period" role="group" :aria-label="t('monitorCommon.availabilityPrefix')">
        <button
          v-for="period in periods"
          :key="period"
          type="button"
          :aria-pressed="window === period"
          @click="emit('update:window', period)"
        >
          {{ t(`channelStatus.windowTab.${period}`) }}
        </button>
      </div>
      <div ref="menu" class="auto" @keydown.esc="closeMenu" @focusout="onFocusOut">
        <button
          type="button"
          ref="trigger"
          class="control"
          :aria-expanded="open"
          :title="t('common.autoRefresh.title')"
          @click="open = !open"
        >
          <Icon name="sync" size="sm" :stroke-width="2" />
          <span>{{ t('common.autoRefresh.title') }}</span>
          <b>{{ autoRefresh.enabled.value ? `${autoRefresh.countdown.value}s` : t('common.disabled') }}</b>
          <Icon name="chevronDown" size="xs" />
        </button>
        <div v-if="open" class="options">
          <button
            v-for="seconds in [0, ...autoRefresh.intervals]"
            :key="seconds"
            type="button"
            :aria-pressed="seconds === (autoRefresh.enabled.value ? autoRefresh.intervalSeconds.value : 0)"
            @click="setRefresh(seconds)"
          >
            {{ seconds ? t('common.autoRefresh.seconds', { n: seconds }) : t('common.disabled') }}
          </button>
        </div>
      </div>
      <button
        class="control reload"
        type="button"
        :aria-label="t('common.refresh')"
        :title="t('common.refresh')"
        :disabled="loading"
        @click="emit('refresh')"
      >
        <Icon name="refresh" :stroke-width="2" :class="{ 'animate-spin': loading }" />
      </button>
    </div>
  </div>
</template>

<script setup lang="ts">
import { ref } from 'vue'
import { onClickOutside } from '@vueuse/core'
import { useI18n } from 'vue-i18n'
import Icon from '@/components/icons/Icon.vue'
import type { useAutoRefresh } from '@/composables/useAutoRefresh'
import { periods } from './monitorFleet'
import type { MonitorWindow } from './MonitorHero.vue'

const props = defineProps<{
  window: MonitorWindow
  loading: boolean
  autoRefresh: ReturnType<typeof useAutoRefresh>
}>()
const emit = defineEmits<{ 'update:window': [period: MonitorWindow]; refresh: [] }>()
const { t } = useI18n()
const menu = ref<HTMLElement>()
const trigger = ref<HTMLButtonElement>()
const open = ref(false)
onClickOutside(menu, () => {
  open.value = false
})

function onFocusOut(event: FocusEvent) {
  if (event.relatedTarget instanceof Node && !menu.value?.contains(event.relatedTarget)) open.value = false
}

function closeMenu() {
  open.value = false
  trigger.value?.focus()
}

function setRefresh(seconds: number) {
  if (seconds) props.autoRefresh.setInterval(seconds)
  props.autoRefresh.setEnabled(seconds > 0)
  closeMenu()
}
</script>

<style scoped>
.monitor-heading,
h2,
.toolbar,
.period,
.control {
  display: flex;
  align-items: center;
}
.monitor-heading {
  width: min(100%, 1300px);
  margin: 5px auto 2px;
  justify-content: space-between;
  gap: 14px;
  flex-wrap: wrap;
  --border: color-mix(in srgb, var(--v-ink) 14%, var(--v-panel));
}
h2 {
  gap: 0.46em;
  font-size: clamp(22px, 2.55vw, 32px);
  font-weight: 800;
  letter-spacing: -0.02em;
  line-height: 1.4;
}
.stamp {
  display: grid;
  place-items: center;
  width: 1.39em;
  height: 1.39em;
  transform: rotate(-8deg);
  color: #19191d;
  background: linear-gradient(145deg, #edff98, var(--v-pop) 50%, #beef26);
  border: var(--v-edge) solid;
  border-radius: 0.35em;
  box-shadow:
    inset 0 1.5px 0 #ffffffe0,
    inset 0 -2px 0 #779d1340,
    1.5px 2px;
}
.stamp svg {
  width: 1em;
}
.strokes {
  width: 0.82em;
  align-self: flex-start;
  margin-left: -0.25em;
}
.toolbar {
  --h: clamp(35px, 2.85vw, 39px);
  gap: clamp(7px, 0.85vw, 12px);
  font-size: clamp(12px, 1.02vw, 14px);
}
.period,
.control {
  height: var(--h);
  border-radius: 11px;
  background: var(--v-panel);
  border: 1px solid var(--border);
  box-shadow: 0 2px 2px #12121a08;
}
.period {
  padding: 3px;
  gap: 3px;
  background: color-mix(in srgb, var(--v-ink) 6%, var(--v-panel));
}
.period button {
  height: 100%;
  min-width: clamp(41px, 4.05vw, 58px);
  border-radius: 8px;
  font-weight: 550;
  opacity: 0.75;
  padding-inline: 4px;
}
.period button[aria-pressed='true'] {
  opacity: 1;
  color: #201e27;
  background: linear-gradient(160deg, #eaff84, var(--v-pop) 63%);
  border: 1.3px solid;
  box-shadow: 1px 1.5px;
  font-weight: 700;
}
.period button[aria-pressed='false']:hover {
  background: var(--v-panel);
  opacity: 1;
}
.control {
  justify-content: center;
  gap: 0.53em;
  font-weight: 550;
  padding-inline: 0.85em;
}
.control:hover,
.options button:hover,
.options [aria-pressed='true'] {
  color: var(--v-focus);
  background: color-mix(in srgb, var(--v-soft) 55%, var(--v-panel));
}
.auto {
  position: relative;
  margin-left: clamp(14px, 1.4vw, 20px);
}
.auto::before {
  content: '';
  position: absolute;
  height: 55%;
  width: 1px;
  background: var(--border);
  left: -16px;
  top: 22%;
}
.auto svg:first-child,
.auto b {
  color: var(--v-focus);
}
.auto b {
  font: 700 1.04em/1 var(--mono);
  min-width: 2.1em;
}
.options {
  position: absolute;
  z-index: 10;
  top: calc(100% + 7px);
  right: 0;
  min-width: 120px;
  width: 100%;
  padding: 5px;
  border-radius: 12px;
  border: var(--v-edge) solid var(--v-line);
  background: var(--v-panel);
  box-shadow: var(--v-shadow);
}
.options button {
  display: flex;
  justify-content: space-between;
  width: 100%;
  padding: 8px 10px;
  border-radius: 7px;
  font-size: 13px;
}
.options [aria-pressed='true']::after {
  content: '✓';
  font-weight: 800;
}
.reload {
  width: var(--h);
  padding: 0;
  border: var(--v-edge) solid var(--v-line);
  box-shadow: 1px 2px var(--v-line);
}
@media (max-width: 720px) {
  .toolbar {
    width: 100%;
  }
  .auto {
    margin-left: auto;
  }
  .auto::before,
  .auto svg:first-child {
    display: none;
  }
  .auto button {
    padding-inline: 0.55em;
  }
  .monitor-heading {
    margin: 2px auto -4px;
  }
}
@media (max-width: 470px) {
  .auto .control {
    gap: 0.35em;
  }
  .auto .control:lang(en) span {
    display: none;
  }
  .auto .control:lang(en) svg:first-child {
    display: block;
  }
}
@media (max-width: 365px) {
  .auto .control span {
    display: none;
  }
  .auto .control svg:first-child {
    display: block;
  }
  .period button {
    min-width: 36px;
    padding-inline: 2px;
  }
}
</style>
