<template>
  <BaseDialog
    :show="open"
    :title="t('velora.theme')"
    :close-label="t('common.close')"
    overlay-class="velora-theme-picker"
    width="extra-wide"
    trap-focus
    close-on-click-outside
    @close="open = false"
  >
    <div class="theme-gallery">
      <button
        v-for="id in skins"
        :key="id"
        type="button"
        class="theme-card"
        :data-theme="id"
        :aria-label="t(`velora.${id}`)"
        :aria-description="id === defaultSkin ? t('velora.defaultTheme') : undefined"
        :aria-pressed="skin === id"
        @click="choose(id)"
      >
        <span v-if="id === 'bolt'" class="preview bolt-preview" aria-hidden="true">
          <img src="@/assets/velora/rabbit.webp" alt="" draggable="false" />
          <span class="default-tag"><Icon name="bolt" size="xs" class="fill-current" />{{ t('velora.defaultTheme') }}</span>
        </span>
        <span v-else-if="id === 'drift'" class="preview drift-preview" aria-hidden="true">
          <img :src="isDark ? nightScene : dayScene" alt="" draggable="false" />
        </span>
        <span v-else class="preview classic-preview" aria-hidden="true">
          <img src="@/assets/velora/classic-preview.svg" alt="" draggable="false" />
        </span>
        <span class="card-caption">
          <span>
            {{ t(`velora.${id}`) }}
            <span class="palette" aria-hidden="true">
              <i v-for="color in palettes[id]" :key="color" :style="{ backgroundColor: color }"></i>
            </span>
          </span>
          <span v-if="skin === id" class="current" aria-hidden="true">
            <Icon name="check" size="sm" :stroke-width="2.7" />{{ t('velora.currentTheme') }}
          </span>
          <span v-else class="choose" aria-hidden="true">
            <Icon name="arrowRight" size="md" :stroke-width="2" />
          </span>
        </span>
      </button>
    </div>
  </BaseDialog>
</template>

<script setup lang="ts">
import { useI18n } from 'vue-i18n'
import BaseDialog from '@/components/common/BaseDialog.vue'
import Icon from '@/components/icons/Icon.vue'
import { defaultSkin, isDark, selectSkin, skin, skins, type Skin } from '@/composables/appearance'
import dayScene from '@/assets/velora/dayMini.webp'
import nightScene from '@/assets/velora/nightMini.webp'

const { t } = useI18n()
const open = defineModel<boolean>({ required: true })
const palettes: Record<Skin, string[]> = {
  bolt: ['#d7ff32', '#af8afa', '#ffb4d3', '#282631'],
  drift: ['#ffdb70', '#ff9fbe', '#a994ff', '#433574'],
  classic: ['#5eead4', '#0d9488', '#38bdf8', '#0f172a'],
}

function choose(id: Skin) {
  if (id !== skin.value) selectSkin(id)
  open.value = false
}
</script>

<!-- The overlay is teleported by BaseDialog, so scope its chrome to this picker. -->
<style>
.modal-overlay.velora-theme-picker {
  --gutter: clamp(18px, 3.5vw, 28px);
  --edge: color-mix(in srgb, var(--v-ink) 14%, transparent);
  --accent: var(--v-focus);
  color: var(--v-ink);
  padding: 14px;
  backdrop-filter: blur(10px);
  background: #100b25a3;
}
.dark .velora-theme-picker {
  --accent: var(--v-pop);
}
.modal-overlay.velora-theme-picker .modal-content {
  max-width: 1040px;
  max-height: calc(100dvh - 28px);
  border: 1px solid var(--edge);
  border-radius: 24px;
  background:
    radial-gradient(ellipse at 0 0, #a88bff24, transparent 60%),
    linear-gradient(135deg, var(--v-panel), var(--v-paper));
  box-shadow: inset 0 1px #ffffff26, 0 22px 86px #10082866;
}
.velora-theme-picker .modal-header {
  padding: calc(var(--gutter) - 4px) var(--gutter) 0;
  border: 0;
}
.velora-theme-picker .modal-title {
  display: flex;
  align-items: center;
  gap: 10px;
  color: inherit;
  font-size: 22px;
  font-weight: 750;
  letter-spacing: -0.02em;
}
.velora-theme-picker .modal-title::before {
  content: '';
  width: 36px;
  height: 36px;
  background: url('@/assets/velora/theme-cards.svg') center/contain no-repeat;
}
.velora-theme-picker .modal-header button {
  border-radius: 50%;
  margin-right: -2px;
  background: color-mix(in srgb, var(--v-ink) 6%, transparent);
  color: inherit;
}
.velora-theme-picker .modal-header button:hover {
  background: var(--edge);
}
.velora-theme-picker .modal-header button:focus-visible {
  outline: 2px solid var(--v-focus);
  outline-offset: 3px;
}
.velora-theme-picker .modal-body {
  padding: calc(var(--gutter) * 0.8) var(--gutter) var(--gutter);
  overscroll-behavior: contain;
}
@media (max-width: 759px) {
  .modal-overlay.velora-theme-picker .modal-content {
    max-width: 500px;
  }
}
@media (max-height: 460px) {
  .modal-overlay.velora-theme-picker {
    --gutter: 16px;
  }
}
</style>

<style scoped>
.theme-gallery {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: clamp(12px, 1.8vw, 20px);
}
.theme-card {
  padding: 6px;
  border-radius: 18px;
  border: 1px solid var(--edge);
  background: var(--v-panel);
  box-shadow: 0 4px 12px #1407310a;
  text-align: start;
  user-select: none;
  transition: transform 0.22s, box-shadow 0.22s, border-color 0.22s;
}
.theme-card[aria-pressed='true'] {
  background: color-mix(in srgb, var(--accent) 6%, var(--v-panel));
  border-color: var(--accent);
  box-shadow: 0 0 0 1.5px var(--accent), 0 5px 24px color-mix(in srgb, var(--accent) 12%, transparent);
}
.theme-card:focus-visible {
  outline: 3px solid var(--v-focus);
  outline-offset: 5px;
}
.preview {
  position: relative;
  display: block;
  width: 100%;
  aspect-ratio: 1.7;
  overflow: hidden;
  border-radius: 12px;
}
.preview img {
  position: absolute;
  transition: transform 0.5s cubic-bezier(0.2, 0.75, 0.3, 1);
}
.bolt-preview {
  background: #fcf8ec;
  color: #41265c57;
}
.dark .bolt-preview {
  background: #282631;
  color: #fffdda87;
}
.bolt-preview::before,
.bolt-preview::after {
  content: '';
  position: absolute;
  inset: 0;
}
.bolt-preview::before {
  background: radial-gradient(currentColor 1px, transparent 1.4px) 0 0/6px 6px;
  mask-image: radial-gradient(ellipse 80% 90% at 45% 53%, black 52%, transparent);
}
.bolt-preview::after {
  background: url('@/assets/velora/bolt-preview.svg') center/cover;
}
.bolt-preview img {
  z-index: 1;
  top: 7%;
  left: 48%;
  height: 124%;
  translate: -50% 0;
  rotate: -8deg;
  filter: drop-shadow(3px 5px 3px #30135a4d);
}
.default-tag {
  position: absolute;
  z-index: 2;
  bottom: 9px;
  left: 9px;
  display: flex;
  align-items: center;
  gap: 3px;
  padding: 4px 9px;
  border-radius: 20px;
  background: #202025;
  color: #d7ff32;
  font-size: 12px;
  font-weight: 700;
  line-height: 1.25;
}
.classic-preview {
  background:
    linear-gradient(#0f766e0c 1px, transparent 1px) center / 22px 22px,
    linear-gradient(90deg, #0f766e0c 1px, transparent 1px) center / 22px 22px,
    linear-gradient(135deg, #ccfbf1, #f0fdfa 48%, #a5f3fc);
}
.dark .classic-preview {
  background: radial-gradient(ellipse at 20% 10%, #12928e, transparent 85%), #17455d;
}
.classic-preview img,
.drift-preview img {
  width: 100%;
  height: 100%;
  object-fit: cover;
}
.drift-preview img {
  image-rendering: pixelated;
}
.card-caption {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  padding: 14px 12px 10px;
  font-size: 17px;
  font-weight: 700;
  line-height: 1.35;
}
.palette {
  display: flex;
  gap: 5px;
  margin-top: 9px;
}
.palette i {
  width: 13px;
  height: 13px;
  border-radius: 50%;
  border: 1px solid var(--edge);
}
.current,
.choose {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  flex: none;
  border-radius: 24px;
}
.current {
  padding: 6px 11px;
  gap: 4px;
  color: white;
  background: var(--accent);
  font-size: 13px;
}
.dark .current {
  color: #20192e;
}
.choose {
  width: 34px;
  height: 34px;
  border: 1px solid var(--edge);
  transition: color 0.2s, background 0.2s;
}
@media (hover: hover) {
  .theme-card[aria-pressed='false']:hover {
    border-color: var(--v-focus);
    box-shadow: 0 8px 22px #1c124326;
  }
  .theme-card:hover .choose {
    color: var(--v-panel);
    background: var(--v-ink);
  }
}
@media (hover: hover) and (prefers-reduced-motion: no-preference) {
  .theme-card:hover {
    transform: translateY(-3px);
  }
  .theme-card:hover .preview img {
    transform: scale(1.055);
  }
}
@media (max-width: 959px) {
  .card-caption { padding: 12px 6px 7px; font-size: 15px; }
  .current { font-size: 12px; padding: 5px 8px; }
  .palette i { width: 11px; height: 11px; }
}
@media (max-width: 759px) {
  .theme-gallery {
    grid-template-columns: minmax(0, 1fr);
  }
  .theme-card {
    display: grid;
    grid-template-columns: 38% 1fr;
    align-items: center;
    gap: 12px;
  }
  .preview {
    aspect-ratio: 1.4;
  }
  .default-tag {
    bottom: 4px;
    left: 4px;
    font-size: 10px;
    padding: 2px 6px;
  }
  .default-tag svg {
    display: none;
  }
  .card-caption {
    padding: 0 5px 0 0;
  }
  .palette {
    margin-top: 5px;
  }
  .palette i {
    width: 10px;
    height: 10px;
  }
}
@media (max-width: 429px), (min-width: 760px) and (max-width: 839px) {
  .current, .choose {
    width: 26px;
    height: 26px;
    padding: 0;
    gap: 0;
    font-size: 0;
  }
}
</style>
