<template>
  <div class="appearance" :class="{ classic: skin === 'classic' }">
    <button
      type="button"
      class="skin-switch"
      aria-haspopup="dialog"
      :aria-expanded="pickerOpen"
      :aria-label="`${t('velora.theme')} · ${t(`velora.${skin}`)}`"
      :title="t('velora.theme')"
      @click="pickerOpen = true"
    >
      <template v-if="skin === 'drift'">
        <img v-if="isDark" src="@/assets/velora/nightMini.webp" alt="" />
        <img v-else src="@/assets/velora/dayMini.webp" alt="" />
      </template>
      <img v-else src="@/assets/velora/theme-cards.svg" alt="" />
      <span>{{ t(`velora.${skin}`) }}</span>
      <Icon name="chevronDown" size="xs" :stroke-width="2" aria-hidden="true" />
    </button>
    <button
      type="button"
      class="mode"
      :aria-label="t(isDark ? 'home.switchToLight' : 'home.switchToDark')"
      @click="toggleTheme"
    >
      <Icon :name="isDark ? 'sun' : 'moon'" size="md" />
    </button>
    <ThemePicker v-model="pickerOpen" />
  </div>
</template>

<script setup lang="ts">
import { ref } from 'vue'
import { useI18n } from 'vue-i18n'
import Icon from '@/components/icons/Icon.vue'
import { skin, isDark, toggleTheme } from '@/composables/appearance'
import ThemePicker from './ThemePicker.vue'

const { t } = useI18n()
const pickerOpen = ref(false)
</script>

<style scoped>
.appearance,
.skin-switch,
.mode {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  flex: none;
}
.appearance {
  gap: 9px;
  color: var(--v-ink);
}
.skin-switch,
.mode {
  height: 37px;
  min-width: 37px;
  border: 1.5px solid var(--v-line);
  border-radius: var(--v-radius);
  transition: transform 0.18s, border-color 0.18s, box-shadow 0.18s;
}
.skin-switch {
  gap: 7px;
  padding: 0 10px 0 8px;
  background: linear-gradient(110deg, color-mix(in srgb, var(--v-soft) 65%, var(--v-panel)), var(--v-panel));
  box-shadow: inset 0 1px #ffffff29, 0 2px 0 #1a10201c;
  font-size: 13px;
  font-weight: 650;
  white-space: nowrap;
}
.skin-switch img {
  width: 23px;
  height: 23px;
  transition: transform 0.25s;
}
.skin-switch svg {
  opacity: 0.75;
}
.appearance button:focus-visible {
  outline: 2px solid var(--v-focus);
  outline-offset: 3px;
}
@media (hover: hover) {
  .skin-switch:hover {
    border-color: var(--v-focus);
    box-shadow: 0 3px 12px #35156422;
  }
  .skin-switch:hover img {
    transform: rotate(-10deg) scale(1.08);
  }
  .appearance button:hover {
    transform: translateY(-2px);
  }
}
.appearance button:active {
  transform: translateY(1px);
}
.mode {
  background: var(--v-pop);
  color: #211831;
  box-shadow: 1px 2px var(--v-line);
}
.classic .skin-switch,
.classic .mode {
  color: var(--v-ink);
  background: transparent;
  border: 1px solid var(--v-line);
  box-shadow: none;
  border-radius: 9px;
}
.classic .mode { border-color: transparent; }
.classic button:hover {
  background: var(--v-soft);
  color: var(--v-focus);
}
@media (max-width: 1160px) {
  .skin-switch span {
    display: none;
  }
  .skin-switch {
    padding: 0 6px;
    gap: 2px;
  }
}
@media (max-width: 600px) {
  .appearance {
    gap: 5px;
  }
  .mode,
  .skin-switch {
    height: 34px;
    min-width: 34px;
  }
  .skin-switch {
    padding: 0 4px;
  }
  .skin-switch svg {
    display: none;
  }
}
@media (prefers-reduced-motion: reduce) {
  .appearance button,
  .skin-switch img {
    transition: none;
    transform: none !important;
  }
}
</style>
