<template>
  <div ref="fleet" class="bolt-fleet" :lang="locale" @keydown.esc="closeDetail">
    <section class="fleet-controls" :aria-label="t('channelStatus.fleet.filter')">
      <div class="fleet-summary">
        <div :class="skin === 'drift' ? 'px-status' : 'vm-hero'">
          <BoltMonitorArt v-if="skin === 'bolt'" />
          <div :class="skin === 'drift' ? 'px-counts' : 'fleet-totals'" role="group" :aria-label="t('channelStatus.fleet.filter')">
            <button
              v-for="(icon, state) in filters"
              :key="state"
              type="button"
              :data-state="state"
              :aria-pressed="filter === state"
              @click="filter = filter === state ? 'all' : state"
            >
              <span :data-short="state === 'all' ? t('common.all') : t(healthLabels[state])">
                <Icon v-if="icon" :name="icon" class="vi" aria-hidden="true" />
                <svg
                  v-else
                  class="vi"
                  viewBox="0 0 24 24"
                  fill="none"
                  stroke="currentColor"
                  stroke-linejoin="round"
                  stroke-linecap="round"
                  aria-hidden="true"
                >
                  <path d="m2 7 10-5 10 5-10 5L2 7ZM2 12l10 5 10-5M2 17l10 5 10-5" />
                </svg>
                {{ t(`channelStatus.fleet.${state}`) }}
              </span>
              <strong>{{ !items.length && (loading || loadFailed) ? '—' : counts[state] }}</strong>
            </button>
          </div>
        </div>
      </div>
      <div class="fleet-filter">
        <div class="fleet-search">
          <Icon name="search" class="vi" aria-hidden="true" />
          <input
            ref="search"
            v-model="query"
            type="text"
            autocomplete="off"
            maxlength="100"
            :placeholder="t('channelStatus.fleet.search')"
            :aria-label="t('channelStatus.fleet.search')"
            @keydown.esc.stop="query ? clearSearch() : closeDetail()"
          />
          <button v-if="query" type="button" :aria-label="t('common.clear')" @click="clearSearch">
            <Icon name="x" class="vi" />
          </button>
        </div>
        <Select
          v-model="platform"
          class="fleet-platform"
          :options="platformOptions"
          :aria-label="t('channelStatus.fleet.platform')"
        />
        <div class="fleet-switch" role="group" :aria-label="t('channelStatus.fleet.layout')">
          <button
            v-for="(icon, view) in layouts"
            :key="view"
            :data-mode="view"
            type="button"
            :aria-pressed="mode === view"
            :title="t(`channelStatus.fleet.${view}`)"
            :aria-label="t(`channelStatus.fleet.${view}`)"
            @click="mode = view"
          >
            <Icon :name="icon" class="vi" />
          </button>
        </div>
      </div>
    </section>
    <section class="fleet-area" :aria-label="t('channelStatus.fleet.channels')" :aria-busy="loading">
      <div v-if="!visible.length" class="fleet-empty" role="status">
        <template v-if="!items.length && loading">{{ t('common.loading') }}</template>
        <template v-else-if="!items.length && loadFailed">
          <h3>{{ t('channelStatus.loadError') }}</h3>
          <button type="button" @click="emit('refresh')">{{ t('common.tryAgain') }}</button>
        </template>
        <template v-else-if="!items.length">
          <h3>{{ t('channelStatus.empty.title') }}</h3>
          <p>{{ t('channelStatus.empty.description') }}</p>
        </template>
        <template v-else>
          <Icon name="search" class="vi" aria-hidden="true" />
          <h3>{{ t('channelStatus.fleet.noMatch') }}</h3>
          <button type="button" @click="resetFilters">
            {{ t('channelStatus.fleet.reset') }}
          </button>
        </template>
      </div>
      <div v-else :data-display="mode">
        <div v-if="mode === 'list'" class="fleet-colnames" aria-hidden="true">
          <span>{{ t('channelStatus.fleet.identity') }}</span>
          <span>{{ t('common.status') }}</span>
          <span>{{ t(`channelStatus.detailColumns.availability${window}`) }}</span>
          <span>{{ t('monitorCommon.dialogLatency') }}</span>
          <span>{{ t('monitorCommon.endpointPing') }}</span>
          <span>{{ t('channelStatus.fleet.history', { n: 60 }) }}</span>
        </div>
        <div class="fleet-grid" :style="{ '--vf-cols': columns }">
          <template v-for="(item, index) in visible" :key="item.id">
            <BoltMonitorCard
              :item="item"
              :window="window"
              :detail="detailCache[item.id]"
              :expanded="expandedId === item.id"
              @click="expandedId = expandedId === item.id ? null : item.id"
            />
            <BoltMonitorModels
              v-if="selected && index === insertAfter"
              :item="selected"
              :window="window"
              :detail="detailCache[selected.id]"
              :error="detailErrors.has(selected.id)"
              @retry="emit('requestDetails', [selected.id])"
              @close="closeDetail"
            />
          </template>
        </div>
      </div>
      <div v-if="visible.length" class="fleet-pagination">
        <span aria-live="polite">
          {{ t('channelStatus.fleet.page', { count: filtered.length, page, total: pages }) }}
        </span>
        <nav v-if="pages > 1" class="fleet-pages" :aria-label="t('channelStatus.fleet.channels')">
          <button
            :disabled="page <= 1"
            type="button"
            :aria-label="t('channelStatus.fleet.previous')"
            @click="page--"
          >
            <Icon name="chevronDown" class="vi" />
          </button>
          <button
            v-for="n in pageNumbers"
            :key="n"
            type="button"
            :aria-current="page === n ? 'page' : undefined"
            @click="page = n"
          >
            {{ n }}
          </button>
          <button
            :disabled="page >= pages"
            type="button"
            :aria-label="t('channelStatus.fleet.next')"
            @click="page++"
          >
            <Icon name="chevronDown" class="vi" />
          </button>
        </nav>
      </div>
    </section>
  </div>
</template>

<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { useMediaQuery } from '@vueuse/core'
import { useI18n } from 'vue-i18n'
import type { UserMonitorDetail, UserMonitorView } from '@/api/channelMonitor'
import { useChannelMonitorFormat } from '@/composables/useChannelMonitorFormat'
import Icon from '@/components/icons/Icon.vue'
import Select from '@/components/common/Select.vue'
import type { MonitorWindow } from './MonitorHero.vue'
import { skin } from '@/composables/appearance'
import BoltMonitorArt from './BoltMonitorArt.vue'
import BoltMonitorCard from './BoltMonitorCard.vue'
import BoltMonitorModels from './BoltMonitorModels.vue'
import { health, healthLabels } from './monitorFleet'

const props = defineProps<{
  items: UserMonitorView[]
  loading: boolean
  loadFailed: boolean
  window: MonitorWindow
  detailCache: Record<number, UserMonitorDetail>
  detailErrors: Set<number>
}>()
const emit = defineEmits<{ requestDetails: [ids: number[]]; refresh: [] }>()
const { t, locale } = useI18n()
const { providerLabel, formatMonitorModel } = useChannelMonitorFormat()
const filters = { all: null, ok: 'checkCircle', slow: 'exclamationTriangle', down: 'xCircle' } as const
const layouts = { cards: 'grid', list: 'menu' } as const
const filter = ref<keyof typeof filters>('all')
const mode = ref<keyof typeof layouts>('cards')
const fleet = ref<HTMLElement>()
const search = ref<HTMLInputElement>()
const query = ref('')
const platform = ref<UserMonitorView['provider'] | ''>('')
const platforms = computed(() => new Set(props.items.map(item => item.provider).filter(Boolean)))
const platformOptions = computed(() => [
  { value: '', label: t('channelStatus.fleet.allPlatforms') },
  ...Array.from(platforms.value, value => ({ value, label: providerLabel(value) })),
])
const platformItems = computed(() => platform.value
  ? props.items.filter(item => item.provider === platform.value)
  : props.items)
const page = ref(1)
const expandedId = ref<number | null>(null)
const mobile = useMediaQuery('(max-width: 634px)')
const tablet = useMediaQuery('(max-width: 959px)')
const narrowWorkspace = useMediaQuery('(max-width: 1210px)')
const columns = computed(() => {
  if (mobile.value || mode.value === 'list') return 1
  return (skin.value === 'drift' ? narrowWorkspace.value : tablet.value) ? 2 : 3
})
const pageSize = computed(() => (mobile.value ? 3 : 6) * (mode.value === 'list' ? 2 : 1))

const counts = computed(() => {
  const result = { all: platformItems.value.length, ok: 0, slow: 0, down: 0, pending: 0 }
  for (const item of platformItems.value) result[health(item.primary_status)]++
  return result
})
const filtered = computed(() => {
  const term = query.value.trim().toLowerCase()
  return platformItems.value.filter((item) => {
    if (filter.value !== 'all' && filter.value !== health(item.primary_status)) return false
    if (!term) return true
    const fields = [
      item.name,
      item.provider,
      providerLabel(item.provider),
      formatMonitorModel(item.primary_model),
    ]
    return (
      fields.some((value) => value.toLowerCase().includes(term)) ||
      item.extra_models?.some((extra) => formatMonitorModel(extra.model).toLowerCase().includes(term))
    )
  })
})
const pages = computed(() => Math.max(1, Math.ceil(filtered.value.length / pageSize.value)))
const pageNumbers = computed(() => {
  const first = Math.max(1, Math.min(page.value - 2, pages.value - 4))
  return Array.from({ length: Math.min(5, pages.value) }, (_, index) => first + index)
})
const visible = computed(() =>
  filtered.value.slice((page.value - 1) * pageSize.value, page.value * pageSize.value),
)
const selected = computed(() => visible.value.find((item) => item.id === expandedId.value))
const insertAfter = computed(() => {
  const index = visible.value.findIndex((item) => item.id === expandedId.value)
  const endOfRow = (Math.floor(index / columns.value) + 1) * columns.value
  return Math.min(endOfRow, visible.value.length) - 1
})

function clearSearch() {
  query.value = ''
  search.value?.focus()
}

function resetFilters() {
  clearSearch()
  platform.value = ''
  filter.value = 'all'
}

function closeDetail() {
  if (expandedId.value == null) return
  fleet.value
    ?.querySelector<HTMLButtonElement>('.fleet-route[aria-expanded=true]')
    ?.focus({ preventScroll: true })
  expandedId.value = null
}

// Keep the first visible channel on screen across layout and viewport changes.
watch(pageSize, (size, previous) => {
  page.value = Math.floor(((page.value - 1) * previous) / size) + 1
  expandedId.value = null
})
watch([platforms, () => props.loading], ([available, loading]) => {
  if (!loading && !props.loadFailed && platform.value && !available.has(platform.value)) platform.value = ''
})
watch([query, filter, platform], () => {
  page.value = 1
  expandedId.value = null
})
watch(pages, (total) => {
  page.value = Math.min(page.value, total)
})
watch(page, () => {
  expandedId.value = null
})
watch(
  [visible, selected, () => props.window],
  ([rows, expanded, period]) => {
    if (!expanded) expandedId.value = null
    // Seven-day rates come from the list. Longer windows share the expanded model response.
    const required = period === '7d' ? (expanded ? [expanded.id] : []) : rows.map((row) => row.id)
    if (required.length) emit('requestDetails', required)
  },
  { immediate: true },
)
</script>

<style src="./boltMonitor.css"></style>
