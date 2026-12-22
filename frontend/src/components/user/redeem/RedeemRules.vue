<template>
  <div ref="root" :class="{ 'rules-menu': popover }" @keydown.esc="open = false" @focusout="closeOnBlur">
    <button
      v-if="popover"
      type="button"
      class="rules-toggle"
      :aria-expanded="open"
      aria-controls="redeem-rules"
      @click="open = !open"
    >
      <Icon name="questionCircle" size="sm" aria-hidden="true" />
      {{ t('redeem.instructions') }}
      <Icon name="chevronDown" size="xs" aria-hidden="true" />
    </button>
    <aside
      v-show="!popover || open"
      id="redeem-rules"
      class="card"
      :class="popover ? 'rules-panel' : 'border-primary-200 bg-primary-50 dark:border-primary-800/50 dark:bg-primary-900/20'"
      aria-labelledby="redeem-rules-title"
    >
      <div :class="{ 'flex items-start gap-4 p-6': !popover }">
        <div v-if="!popover" class="flex h-10 w-10 flex-shrink-0 items-center justify-center rounded-xl bg-primary-100 dark:bg-primary-900/30">
          <Icon name="infoCircle" size="md" class="text-primary-600 dark:text-primary-400" />
        </div>
        <div class="flex-1">
          <h3 id="redeem-rules-title" :class="popover ? 'font-bold' : 'text-sm font-semibold text-primary-800 dark:text-primary-300'">
            {{ t('redeem.aboutCodes') }}
          </h3>
          <ul class="mt-2 list-disc" :class="popover ? 'space-y-2 pl-4' : 'list-inside space-y-1 text-sm text-primary-700 dark:text-primary-400'">
            <li>{{ t('redeem.codeRule1') }}</li>
            <li>{{ t('redeem.codeRule2') }}</li>
            <li>
              {{ t('redeem.codeRule3') }}
              <span
                v-if="contactInfo"
                class="ml-1.5 inline-flex max-w-full items-center rounded-md bg-primary-200/50 px-2 py-0.5 text-xs font-medium text-primary-800 dark:bg-primary-800/40 dark:text-primary-200"
              >{{ contactInfo }}</span>
            </li>
            <li>{{ t('redeem.codeRule4') }}</li>
          </ul>
        </div>
      </div>
    </aside>
  </div>
</template>

<script setup lang="ts">
import { ref } from 'vue'
import { useI18n } from 'vue-i18n'
import { onClickOutside } from '@vueuse/core'
import Icon from '@/components/icons/Icon.vue'

const props = defineProps<{ popover?: boolean; contactInfo: string }>()
const { t } = useI18n()
const root = ref<HTMLElement>()
const open = ref(false)
if (props.popover) onClickOutside(root, () => { open.value = false })

function closeOnBlur(event: FocusEvent) {
  if (event.relatedTarget instanceof Node && !root.value?.contains(event.relatedTarget)) {
    open.value = false
  }
}
</script>

<style scoped>
.rules-menu { position: relative; z-index: 4; }
.rules-toggle {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  padding: 8px 12px;
  border-radius: 11px;
  border: 1px solid color-mix(in srgb, var(--v-line) 15%, transparent);
  background: var(--v-panel);
  box-shadow: 0 2px 3px #20152a09;
  font-size: clamp(12px, 1.1vw, 13px);
  font-weight: 600;
  color: color-mix(in srgb, var(--v-ink) 65%, var(--v-soft));
}
.rules-toggle:is(:hover, [aria-expanded='true']), .rules-panel li::marker { color: var(--v-focus); }
.rules-toggle:is(:hover, [aria-expanded='true']) { background: color-mix(in srgb, var(--v-soft) 45%, var(--v-panel)); }
.rules-toggle svg:first-child { color: var(--v-focus); stroke-width: 1.9; }
.rules-toggle[aria-expanded='true'] svg:last-child { transform: rotate(180deg); }
.rules-menu .rules-panel {
  position: absolute;
  top: calc(100% + 6px);
  right: 0;
  width: min(345px, 100vw - 32px);
  padding: 18px 20px;
  border-radius: 15px;
  box-shadow: var(--v-shadow), 0 14px 32px #14111f20;
  overflow-wrap: anywhere;
}
.rules-panel ul { font-size: 13px; line-height: 1.65; }
@media (max-width: 420px) {
  .rules-toggle { padding: 6px 8px; gap: 4px; }
}
</style>
