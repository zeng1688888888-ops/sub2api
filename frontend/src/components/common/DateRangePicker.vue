<template>
  <div class="relative" ref="containerRef">
    <button
      ref="triggerRef"
      type="button"
      :data-range-theme="appearance"
      :aria-expanded="isOpen"
      :aria-controls="isOpen ? panelId : undefined"
      :aria-label="appearance ? t('dashboard.timeRange') + ' ' + appliedLabel + ' ' + dateLabel : undefined"
      :title="appearance ? dateLabel : undefined"
      @click="toggle"
      :class="['date-picker-trigger', isOpen && 'date-picker-trigger-open']"
    >
      <span class="date-picker-icon"><Icon name="calendar" size="sm" /></span>
      <span class="date-picker-value">{{ appearance ? appliedLabel : displayValue }}</span>
      <span v-if="appearance" class="date-picker-dates">{{ dateLabel }}</span>
      <span class="date-picker-chevron">
        <Icon
          name="chevronDown"
          size="sm"
          :class="['transition-transform duration-200', isOpen && 'rotate-180']"
        />
      </span>
    </button>

    <Teleport to="body" :disabled="!appearance">
      <Transition name="date-picker-dropdown">
        <div
          v-if="isOpen"
          :id="panelId"
          ref="panelRef"
          class="date-picker-dropdown"
          :data-range-theme="appearance"
          :style="appearance ? panelStyle : undefined"
          :role="appearance ? 'dialog' : undefined"
          :aria-label="appearance ? t('dashboard.timeRange') : undefined"
        >
          <div v-if="appearance" class="date-picker-heading">
            <span><Icon name="calendar" size="sm" :stroke-width="2" /></span>
            {{ t('dashboard.timeRange') }}
            <small v-if="validDraft">{{ t('velora.days', { count: draftDays }) }}</small>
          </div>
          <div class="date-picker-presets">
            <button
              v-for="preset in presets"
              :key="preset.value"
              type="button"
              :aria-pressed="isPresetActive(preset)"
              :class="['date-picker-preset', isPresetActive(preset) && 'date-picker-preset-active']"
              @click="selectPreset(preset)"
            >
              {{ t(preset.labelKey) }}
            </button>
          </div>

          <div class="date-picker-divider"></div>
          <div class="date-picker-custom">
            <div class="date-picker-field">
              <label class="date-picker-label" :for="panelId + '-start'">{{ t('dates.startDate') }}</label>
              <input
                :id="panelId + '-start'"
                type="date"
                v-model="localStartDate"
                :max="localEndDate || tomorrow()"
                class="date-picker-input"
                @change="onDateChange"
              />
            </div>
            <div class="date-picker-separator">
              <Icon name="arrowRight" size="sm" class="text-gray-400" />
            </div>
            <div class="date-picker-field">
              <label class="date-picker-label" :for="panelId + '-end'">{{ t('dates.endDate') }}</label>
              <input
                :id="panelId + '-end'"
                type="date"
                v-model="localEndDate"
                :min="localStartDate"
                :max="tomorrow()"
                class="date-picker-input"
                @change="onDateChange"
              />
            </div>
          </div>
          <div class="date-picker-actions">
            <button v-if="appearance" type="button" class="date-picker-cancel" @click="closePanel">
              {{ t('common.cancel') }}
            </button>
            <button type="button" class="date-picker-apply" :disabled="!!appearance && !validDraft" @click="apply">
              <Icon v-if="appearance" name="check" size="sm" :stroke-width="2.5" />
              {{ t('dates.apply') }}
            </button>
          </div>
        </div>
      </Transition>
    </Teleport>
  </div>
</template>

<script setup lang="ts">
import { ref, computed, watch, onMounted, onUnmounted, useId, type CSSProperties } from 'vue'
import { getFloatingPanelPosition } from '@/utils/floatingPanel'
import { useI18n } from 'vue-i18n'
import Icon from '@/components/icons/Icon.vue'

interface DatePreset {
  labelKey: string
  value: string
  getRange: () => { start: string; end: string }
}

interface Props {
  startDate: string
  endDate: string
  /** Date-only APIs include all of yesterday in this preset. */
  calendarDaysOnly?: boolean
  /** User dashboard and usage pages opt into the floating themed panel. */
  appearance?: 'bolt' | 'drift'
}

interface Emits {
  (e: 'update:startDate', value: string): void
  (e: 'update:endDate', value: string): void
  (e: 'change', range: { startDate: string; endDate: string; preset: string | null }): void
}

const props = defineProps<Props>()
const emit = defineEmits<Emits>()

const { t, locale } = useI18n()

const isOpen = ref(false)
const panelId = useId()
const triggerRef = ref<HTMLButtonElement | null>(null)
const panelRef = ref<HTMLElement | null>(null)
const panelStyle = ref<CSSProperties>({})
const containerRef = ref<HTMLElement | null>(null)
const localStartDate = ref(props.startDate)
const localEndDate = ref(props.endDate)
const activePreset = ref<string | null>('last24Hours')

const today = () => formatDateToString(new Date())

// Tomorrow's date - used for max date to handle timezone differences
// When user is in a timezone behind the server, "today" on server might be "tomorrow" locally
const tomorrow = () => {
  const d = new Date()
  d.setDate(d.getDate() + 1)
  return formatDateToString(d)
}

// Helper function to format date to YYYY-MM-DD using local timezone
const formatDateToString = (date: Date): string => {
  const year = date.getFullYear()
  const month = String(date.getMonth() + 1).padStart(2, '0')
  const day = String(date.getDate()).padStart(2, '0')
  return `${year}-${month}-${day}`
}

const presets: DatePreset[] = [
  {
    labelKey: 'dates.today',
    value: 'today',
    getRange: () => {
      const t = today()
      return { start: t, end: t }
    }
  },
  {
    labelKey: 'dates.yesterday',
    value: 'yesterday',
    getRange: () => {
      const d = new Date()
      d.setDate(d.getDate() - 1)
      const yesterday = formatDateToString(d)
      return { start: yesterday, end: yesterday }
    }
  },
  {
    get labelKey() { return props.calendarDaysOnly ? 'dates.sinceYesterday' : 'dates.last24Hours' },
    value: 'last24Hours',
    getRange: () => {
      const end = new Date()
      const start = new Date(end)
      if (props.calendarDaysOnly) start.setDate(start.getDate() - 1)
      else start.setTime(end.getTime() - 24 * 60 * 60 * 1000)
      return {
        start: formatDateToString(start),
        end: formatDateToString(end)
      }
    }
  },
  {
    labelKey: 'dates.last7Days',
    value: '7days',
    getRange: () => {
      const end = today()
      const d = new Date()
      d.setDate(d.getDate() - 6)
      const start = formatDateToString(d)
      return { start, end }
    }
  },
  {
    labelKey: 'dates.last14Days',
    value: '14days',
    getRange: () => {
      const end = today()
      const d = new Date()
      d.setDate(d.getDate() - 13)
      const start = formatDateToString(d)
      return { start, end }
    }
  },
  {
    labelKey: 'dates.last30Days',
    value: '30days',
    getRange: () => {
      const end = today()
      const d = new Date()
      d.setDate(d.getDate() - 29)
      const start = formatDateToString(d)
      return { start, end }
    }
  },
  {
    labelKey: 'dates.thisMonth',
    value: 'thisMonth',
    getRange: () => {
      const now = new Date()
      const start = formatDateToString(new Date(now.getFullYear(), now.getMonth(), 1))
      return { start, end: today() }
    }
  },
  {
    labelKey: 'dates.lastMonth',
    value: 'lastMonth',
    getRange: () => {
      const now = new Date()
      const start = formatDateToString(new Date(now.getFullYear(), now.getMonth() - 1, 1))
      const end = formatDateToString(new Date(now.getFullYear(), now.getMonth(), 0))
      return { start, end }
    }
  }
]

// Keep the trigger on the applied range while the user edits the draft.
const matchingPreset = (start: string, end: string) => presets.find(preset => {
  const range = preset.getRange()
  return start === range.start && end === range.end
})
const appliedLabel = computed(() => t(matchingPreset(props.startDate, props.endDate)?.labelKey ?? 'dates.custom'))
const dateLabel = computed(() => {
  const { startDate: start, endDate: end } = props
  const suffix = start.slice(0, 4) === end.slice(0, 4) ? end.slice(5) : end
  return (start === end ? start : start + ' – ' + suffix).replace(/-/g, '.')
})
// ISO date-only values are UTC midnights, including across daylight-saving changes.
const draftDays = computed(() => (Date.parse(localEndDate.value) - Date.parse(localStartDate.value)) / 86400000 + 1)
const validDraft = computed(() => draftDays.value > 0 && localEndDate.value <= tomorrow())

const displayValue = computed(() => {
  if (activePreset.value) {
    const preset = presets.find((p) => p.value === activePreset.value)
    if (preset) return t(preset.labelKey)
  }

  if (localStartDate.value && localEndDate.value) {
    if (localStartDate.value === localEndDate.value) {
      return formatDate(localStartDate.value)
    }
    return `${formatDate(localStartDate.value)} - ${formatDate(localEndDate.value)}`
  }

  return t('dates.selectDateRange')
})

const formatDate = (dateStr: string): string => {
  const date = new Date(dateStr + 'T00:00:00')
  const dateLocale = locale.value === 'zh' ? 'zh-CN' : 'en-US'
  return date.toLocaleDateString(dateLocale, { month: 'short', day: 'numeric' })
}

const isPresetActive = (preset: DatePreset): boolean => {
  return activePreset.value === preset.value
}

const selectPreset = (preset: DatePreset) => {
  const range = preset.getRange()
  localStartDate.value = range.start
  localEndDate.value = range.end
  activePreset.value = preset.value
}

const onDateChange = () => {
  activePreset.value = matchingPreset(localStartDate.value, localEndDate.value)?.value ?? null
}

function positionPanel() {
  if (!triggerRef.value) return
  const { top, bottom, left, width, maxHeight } = getFloatingPanelPosition(
    triggerRef.value.getBoundingClientRect(),
    document.documentElement.clientWidth || window.innerWidth,
    window.innerHeight,
    {
      maxWidth: 388, viewportPadding: 12, gap: 10,
      mobileBreakpoint: 412, minComfortableHeight: 330, maxHeightRatio: 0.9
    }
  )
  panelStyle.value = {
    top: top === null ? 'auto' : top + 'px',
    bottom: bottom === null ? 'auto' : bottom + 'px',
    left: left + 'px',
    width: width + 'px',
    maxHeight: maxHeight + 'px'
  }
}

const toggle = () => {
  isOpen.value = !isOpen.value
}

const closePanel = () => {
  isOpen.value = false
  if (props.appearance) triggerRef.value?.focus({ preventScroll: true })
}

watch(isOpen, (open, _, onCleanup) => {
  if (!open || !props.appearance) return
  positionPanel()
  const selected = panelRef.value?.querySelector<HTMLButtonElement>('[aria-pressed="true"]')
  const initialFocus = selected ?? panelRef.value?.querySelector<HTMLButtonElement>('.date-picker-preset')
  initialFocus?.focus({ preventScroll: true })
  window.addEventListener('resize', positionPanel)
  window.addEventListener('scroll', positionPanel, true)
  onCleanup(() => {
    window.removeEventListener('resize', positionPanel)
    window.removeEventListener('scroll', positionPanel, true)
  })
}, { flush: 'post' })

const apply = () => {
  if (props.appearance && !validDraft.value) return
  emit('update:startDate', localStartDate.value)
  emit('update:endDate', localEndDate.value)
  emit('change', {
    startDate: localStartDate.value,
    endDate: localEndDate.value,
    preset: activePreset.value
  })
  closePanel()
}

const handleClickOutside = (event: MouseEvent) => {
  const target = event.target as Node
  if (isOpen.value && !containerRef.value?.contains(target) && !panelRef.value?.contains(target)) {
    isOpen.value = false
  }
}

const handleEscape = (event: KeyboardEvent) => {
  if (event.key === 'Escape' && isOpen.value) closePanel()
}

// Restore the applied range after dismissal, including parent updates from Apply.
watch(isOpen, (open) => {
  if (open) return
  localStartDate.value = props.startDate
  localEndDate.value = props.endDate
  onDateChange()
}, { flush: 'post' })

// Sync local state with props
watch(
  () => props.startDate,
  (val) => {
    localStartDate.value = val
    onDateChange()
  }
)

watch(
  () => props.endDate,
  (val) => {
    localEndDate.value = val
    onDateChange()
  }
)

onMounted(() => {
  document.addEventListener('click', handleClickOutside)
  document.addEventListener('keydown', handleEscape)
  // Initialize active preset detection
  onDateChange()
})

onUnmounted(() => {
  document.removeEventListener('click', handleClickOutside)
  document.removeEventListener('keydown', handleEscape)
})
</script>

<style scoped>
.date-picker-trigger {
  @apply flex items-center gap-2;
  @apply rounded-lg px-3 py-2 text-sm;
  @apply bg-white dark:bg-dark-800;
  @apply border border-gray-200 dark:border-dark-600;
  @apply text-gray-700 dark:text-gray-300;
  @apply transition-all duration-200;
  @apply focus:border-primary-500 focus:outline-none focus:ring-2 focus:ring-primary-500/30;
  @apply hover:border-gray-300 dark:hover:border-dark-500;
  @apply cursor-pointer;
}

.date-picker-trigger-open {
  @apply border-primary-500 ring-2 ring-primary-500/30;
}

.date-picker-icon {
  @apply text-gray-400 dark:text-dark-400;
}

.date-picker-value {
  @apply font-medium;
}

.date-picker-chevron {
  @apply text-gray-400 dark:text-dark-400;
}

.date-picker-dropdown {
  @apply absolute left-0 z-[100] mt-2;
  @apply bg-white dark:bg-dark-800;
  @apply rounded-xl;
  @apply border border-gray-200 dark:border-dark-700;
  @apply shadow-lg shadow-black/10 dark:shadow-black/30;
  @apply overflow-hidden;
  @apply min-w-[320px];
}

.date-picker-presets {
  @apply grid grid-cols-2 gap-1 p-2;
}

.date-picker-preset {
  @apply rounded-md px-3 py-1.5 text-xs font-medium;
  @apply text-gray-600 dark:text-gray-400;
  @apply hover:bg-gray-100 dark:hover:bg-dark-700;
  @apply transition-colors duration-150;
}

.date-picker-preset-active {
  @apply bg-primary-100 dark:bg-primary-900/30;
  @apply text-primary-700 dark:text-primary-300;
}

.date-picker-divider {
  @apply border-t border-gray-100 dark:border-dark-700;
}

.date-picker-custom {
  @apply flex items-end gap-2 p-3;
}

.date-picker-field {
  @apply flex-1;
}

.date-picker-label {
  @apply mb-1 block text-xs font-medium text-gray-500 dark:text-gray-400;
}

.date-picker-input {
  @apply w-full rounded-md px-2 py-1.5 text-sm;
  @apply bg-gray-50 dark:bg-dark-700;
  @apply border border-gray-200 dark:border-dark-600;
  @apply text-gray-900 dark:text-gray-100;
  @apply focus:border-primary-500 focus:outline-none focus:ring-2 focus:ring-primary-500/30;
}

.date-picker-input::-webkit-calendar-picker-indicator {
  @apply cursor-pointer opacity-60 hover:opacity-100;
  filter: invert(0.5);
}

.dark .date-picker-input::-webkit-calendar-picker-indicator {
  filter: none;
}

.date-picker-separator {
  @apply flex items-center justify-center pb-1;
}

.date-picker-actions {
  @apply flex justify-end p-2 pt-0;
}

.date-picker-apply {
  @apply rounded-lg px-4 py-1.5 text-sm font-medium;
  @apply bg-primary-600 text-white;
  @apply hover:bg-primary-700;
  @apply transition-colors duration-150;
}

/* Dropdown animation */
.date-picker-dropdown-enter-active,
.date-picker-dropdown-leave-active {
  transition: all 0.2s ease;
}

.date-picker-dropdown-enter-from,
.date-picker-dropdown-leave-to {
  opacity: 0;
  transform: translateY(-8px);
}

/* The account themes share the controls, with their own surfaces and accents. */
.date-picker-trigger[data-range-theme],
.date-picker-dropdown[data-range-theme] {
  --range-muted: color-mix(in srgb, var(--v-ink) 68%, var(--v-panel));
  --range-rule: color-mix(in srgb, var(--v-ink) 15%, var(--v-panel));
  --range-accent: #d6ff36;
  --range-edge: #1b1920;
  --range-radius: 9px;
  --range-shadow: 2px 3px var(--range-edge);
  color: var(--v-ink);
  background: var(--v-panel);
  border-color: var(--v-line);
  font-variant-numeric: tabular-nums;
}
[data-range-theme='drift']:is(.date-picker-trigger, .date-picker-dropdown) {
  --range-accent: var(--v-soft);
  --range-edge: var(--v-focus);
  --range-radius: 6px;
  --range-shadow: 0 3px var(--v-line);
}
.date-picker-trigger[data-range-theme] {
  max-width: 100%;
  height: 36px;
  padding: 0 11px;
  gap: 8px;
  font-size: 13px;
  border-radius: var(--range-radius);
  white-space: nowrap;
  box-shadow: 0 2px color-mix(in srgb, var(--v-line) 15%, transparent);
}
.date-picker-trigger[data-range-theme]:is(:hover, :focus-visible, [aria-expanded='true']) {
  border-color: var(--v-focus);
  box-shadow: 0 0 0 3px color-mix(in srgb, var(--v-focus) 16%, transparent);
}
[data-range-theme] :is(.date-picker-icon, .date-picker-chevron) { color: inherit; }
[data-range-theme] .date-picker-value {
  overflow: hidden;
  text-overflow: ellipsis;
  font-weight: 700;
}
.date-picker-dates {
  border-left: 1px solid var(--range-rule);
  padding-left: 9px;
  font-size: 12px;
  font-weight: 550;
  color: var(--range-muted);
}
.date-picker-dropdown[data-range-theme] {
  position: fixed;
  z-index: 100;
  transition-property: opacity, transform;
  margin: 0;
  padding: 18px;
  min-width: 0;
  overflow-y: auto;
  overscroll-behavior: contain;
  border-width: var(--v-edge);
  border-radius: calc(var(--range-radius) + 6px);
  box-shadow: var(--range-shadow), 0 16px 42px -10px #19113540;
}
.date-picker-heading {
  display: flex;
  align-items: center;
  gap: 10px;
  font-size: 16px;
  font-weight: 800;
}
.date-picker-heading span {
  display: grid;
  place-items: center;
  width: 28px;
  height: 28px;
  background: var(--range-accent);
  border-radius: calc(var(--range-radius) - 2px);
  color: var(--range-edge);
}
[data-range-theme='bolt'] .date-picker-heading span {
  transform: rotate(-6deg);
  border: 1px solid currentColor;
  box-shadow: 1px 1px currentColor;
}
.date-picker-heading small {
  margin-left: auto;
  padding: 3px 9px;
  color: var(--v-focus);
  background: var(--v-soft);
  font-size: 12px;
  border-radius: var(--range-radius);
}
[data-range-theme] .date-picker-presets {
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 7px;
  padding: 16px 0;
}
[data-range-theme] .date-picker-preset {
  min-height: 35px;
  padding: 5px 2px;
  border-radius: var(--range-radius);
  border: 1px solid var(--range-rule);
  background: var(--v-panel);
  color: var(--v-ink);
  font-size: 13px;
  font-weight: 600;
}
[data-range-theme] .date-picker-preset:hover,
.date-picker-cancel:hover { background: var(--v-soft); color: var(--v-focus); }
[data-range-theme] .date-picker-preset-active,
[data-range-theme] .date-picker-preset-active:hover {
  background: var(--range-accent);
  color: var(--range-edge);
  border-color: currentColor;
  font-weight: 800;
  box-shadow: 0 1px currentColor;
}
[data-range-theme] .date-picker-divider { border-color: var(--range-rule); }
[data-range-theme] .date-picker-custom { padding: 14px 0 18px; gap: 6px; }
[data-range-theme] .date-picker-field { min-width: 0; }
[data-range-theme] .date-picker-label { color: var(--range-muted); font-weight: 650; margin-bottom: 6px; }
[data-range-theme] .date-picker-separator { padding-bottom: 11px; }
[data-range-theme] .date-picker-input {
  min-width: 0;
  height: 38px;
  font-size: 13px;
  font-weight: 600;
  border-color: var(--range-rule);
  border-radius: var(--range-radius);
  background: var(--v-paper);
  color: var(--v-ink);
}
[data-range-theme] .date-picker-input:focus {
  border-color: var(--v-focus);
  box-shadow: 0 0 0 3px color-mix(in srgb, var(--v-focus) 16%, transparent);
}
[data-range-theme] .date-picker-input:invalid { border-color: #e25767; }
[data-range-theme] .date-picker-input::-webkit-calendar-picker-indicator { filter: none; opacity: .85; }
.dark [data-range-theme] .date-picker-input { color-scheme: dark; }
[data-range-theme] .date-picker-actions { padding: 0; gap: 9px; }
[data-range-theme] .date-picker-actions button {
  display: flex;
  justify-content: center;
  align-items: center;
  height: 36px;
  gap: 6px;
  font-size: 13px;
  font-weight: 700;
  border-radius: var(--range-radius);
}
.date-picker-cancel { flex: 1; border: 1px solid var(--range-rule); }
[data-range-theme] .date-picker-apply {
  flex: 2;
  background: var(--v-brand);
  color: var(--v-label);
}
[data-range-theme='drift'] .date-picker-apply { background: var(--v-focus); }
[data-range-theme='bolt'] .date-picker-apply svg { color: #d6ff36; }
.dark [data-range-theme='bolt'] .date-picker-apply svg { color: inherit; }
[data-range-theme] .date-picker-apply:disabled { cursor: not-allowed; opacity: .45; }
[data-range-theme] .date-picker-apply:hover:enabled { filter: brightness(1.12); }
[data-range-theme] button:focus-visible { outline: 2px solid var(--v-focus); outline-offset: 2px; }
@media (max-width: 1340px) {
  [data-range-theme='drift'] .date-picker-dates { display: none; }
}
@media (max-width: 760px) {
  .date-picker-dates { display: none; }
  .date-picker-trigger[data-range-theme] { padding: 0 8px; gap: 5px; font-size: 12px; }
}
@media (max-width: 410px) {
  .date-picker-dropdown[data-range-theme] { padding: 14px; }
  [data-range-theme] .date-picker-presets { gap: 5px; }
  [data-range-theme] .date-picker-preset { font-size: 12px; }
  [data-range-theme] .date-picker-input { padding-inline: 4px; font-size: 12px; }
}
@media (max-width: 355px) {
  [data-range-theme] .date-picker-custom { display: grid; grid-template-columns: minmax(0, 1fr); }
  [data-range-theme] .date-picker-separator { display: none; }
}
</style>
