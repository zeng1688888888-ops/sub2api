<template>
  <AppLayout>
    <template v-if="enhanced" #heading>
      <BoltMonitorHeading
        v-model:window="currentWindow"
        :loading="loading"
        :auto-refresh="autoRefresh"
        @refresh="refresh()"
      />
    </template>
    <BoltMonitorFleet
      v-if="enhanced"
      :items="items"
      :loading="loading"
      :load-failed="loadFailed"
      :window="currentWindow"
      :detail-cache="detailCache"
      :detail-errors="detailErrors"
      @request-details="requestDetails"
      @refresh="refresh()"
    />
    <template v-else>
      <MonitorHero
        :overall-status="overallStatus"
        :interval-seconds="DEFAULT_INTERVAL_SECONDS"
        :window="currentWindow"
        :loading="loading"
        :auto-refresh="autoRefresh"
        @update:window="currentWindow = $event"
        @refresh="refresh()"
      />

      <MonitorCardGrid
        :items="items"
        :window="currentWindow"
        :countdown-seconds="countdown"
        :loading="loading"
        :detail-cache="detailCache"
        @card-click="openDetail"
      />

      <MonitorDetailDialog
        :show="showDetail"
        :monitor-id="detailTarget?.id ?? null"
        :title="detailTitle"
        @close="closeDetail"
      />
    </template>
  </AppLayout>
</template>

<script setup lang="ts">
import { ref, reactive, computed, onMounted, onBeforeUnmount, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { useAppStore } from '@/stores/app'
import { extractApiErrorMessage } from '@/utils/apiError'
import {
  list as listChannelMonitorViews,
  status as fetchChannelMonitorDetail,
  type UserMonitorView,
  type UserMonitorDetail,
} from '@/api/channelMonitor'
import AppLayout from '@/components/layout/AppLayout.vue'
import MonitorHero, {
  type MonitorWindow,
  type OverallStatus,
} from '@/components/user/monitor/MonitorHero.vue'
import { skin } from '@/composables/appearance'
import BoltMonitorHeading from '@/components/user/monitor/BoltMonitorHeading.vue'
import BoltMonitorFleet from '@/components/user/monitor/BoltMonitorFleet.vue'
import MonitorCardGrid from '@/components/user/monitor/MonitorCardGrid.vue'
import MonitorDetailDialog from '@/components/user/MonitorDetailDialog.vue'
import { DEFAULT_INTERVAL_SECONDS, STATUS_OPERATIONAL } from '@/constants/channelMonitor'
import { useAutoRefresh } from '@/composables/useAutoRefresh'

const { t } = useI18n()
const appStore = useAppStore()

// ── State ──
const enhanced = computed(() => skin.value !== 'classic')
const loadFailed = ref(false)
const detailErrors = reactive(new Set<number>())
const pending = new Set<number>()
const items = ref<UserMonitorView[]>([])
const loading = ref(false)
const currentWindow = ref<MonitorWindow>('7d')
const detailCache = ref<Record<number, UserMonitorDetail>>({})
const showDetail = ref(false)
const detailTarget = ref<UserMonitorView | null>(null)

let abortController: AbortController | null = null

const autoRefresh = useAutoRefresh({
  storageKey: 'channel-status-auto-refresh',
  intervals: [30, 60, 120] as const,
  defaultInterval: DEFAULT_INTERVAL_SECONDS,
  defaultEnabled: true,
  onRefresh: () => refresh(true),
  shouldPause: () => document.hidden || loading.value,
})
const countdown = autoRefresh.countdown

// ── Computed ──
const overallStatus = computed<OverallStatus>(() => {
  if (items.value.length === 0) return 'operational'
  for (const it of items.value) {
    if (it.primary_status === 'failed' || it.primary_status === 'error') return 'degraded'
    if (it.primary_status !== STATUS_OPERATIONAL) return 'degraded'
  }
  return 'operational'
})

const detailTitle = computed(() => {
  return detailTarget.value?.name || t('channelStatus.detailTitle')
})

// ── Loaders ──
async function refresh(silent = false) {
  if (abortController) abortController.abort()
  const ctrl = new AbortController()
  abortController = ctrl
  if (!silent) loading.value = true
  try {
    const res = await listChannelMonitorViews({ signal: ctrl.signal })
    if (ctrl.signal.aborted || abortController !== ctrl) return
    loadFailed.value = false
    // A list response starts a new snapshot. Even previously opened pages can have new rates.
    pending.clear()
    detailErrors.clear()
    detailCache.value = {}
    items.value = res.items || []
  } catch (err: unknown) {
    const e = err as { name?: string; code?: string }
    if (e?.name === 'AbortError' || e?.code === 'ERR_CANCELED') return
    loadFailed.value = true
    appStore.showError(extractApiErrorMessage(err, t('channelStatus.loadError')))
  } finally {
    if (abortController === ctrl) {
      if (!silent) loading.value = false
      autoRefresh.resetCountdown()
      abortController = null
    }
  }
}

function requestDetails(ids: number[]) {
  for (const id of ids) {
    if (!detailCache.value[id] && !pending.has(id)) void loadDetail(id)
  }
}

async function loadDetail(id: number) {
  const snapshot = detailCache.value
  pending.add(id)
  detailErrors.delete(id)
  try {
    const detail = await fetchChannelMonitorDetail(id)
    if (snapshot === detailCache.value) snapshot[id] = detail
  } catch (err: unknown) {
    if (snapshot !== detailCache.value) return
    if (!enhanced.value || !detailErrors.size) {
      appStore.showError(extractApiErrorMessage(err, t('channelStatus.detailLoadError')))
    }
    detailErrors.add(id)
  } finally {
    if (snapshot === detailCache.value) pending.delete(id)
  }
}

function openDetail(row: UserMonitorView) {
  detailTarget.value = row
  showDetail.value = true
}

function closeDetail() {
  showDetail.value = false
  detailTarget.value = null
}

watch([items, currentWindow, enhanced], () => {
  if (!enhanced.value && currentWindow.value !== '7d') requestDetails(items.value.map(item => item.id))
  if (enhanced.value) closeDetail()
})

watch(
  () => appStore.cachedPublicSettings?.channel_monitor_enabled,
  (enabled) => {
    if (enabled === false) autoRefresh.stop()
    else if (autoRefresh.enabled.value) autoRefresh.start()
  },
)

onMounted(() => {
  void refresh(false)
  if (appStore.cachedPublicSettings?.channel_monitor_enabled !== false) {
    autoRefresh.setEnabled(autoRefresh.enabled.value)
  }
})

onBeforeUnmount(() => {
  detailCache.value = {}
  if (abortController) abortController.abort()
})
</script>
