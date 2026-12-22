<template>
  <AppLayout>
    <template v-if="skin !== 'classic'" #heading>
      <PixelHero v-if="skin === 'drift'" kind="dashboard">
        <div class="pixel-row"><Icon name="calendar" size="sm" />{{ dateText }}</div>
        <h2>{{ t(greeting, { name: user?.username || user?.email?.split('@')[0] || 'velora' }) }} <img class="pixel-icon inline" :src="art.star" alt="" /></h2>
        <div class="pixel-row">
          <router-link to="/keys?create=1" class="pixel-button primary"><Icon name="plus" size="xs" />{{ t('keys.createKey') }}</router-link>
          <button v-if="!authStore.isSimpleMode && stats" type="button" class="pixel-button" :aria-expanded="statsOpen" aria-controls="account-stats" @click="statsOpen = !statsOpen"><Icon name="chart" size="xs" />{{ t('dashboard.platformBreakdown') }}</button>
        </div>
      </PixelHero>
      <h2 v-else class="dashboard-greeting flex min-w-0 items-center gap-2 text-xl font-bold md:text-2xl">
        <span class="truncate">{{
          t('velora.greet', { name: user?.username || user?.email?.split('@')[0] || 'velora' })
        }}</span>
        <svg v-if="skin === 'bolt'" viewBox="0 0 40 36" class="w-[1.35em] shrink-0" aria-hidden="true">
          <g stroke="#1b1822" stroke-width="2" stroke-linejoin="round">
            <path fill="#bc9aff" d="M15 4Q17 18 29 19Q17 20 15 34Q13 20 1 19Q13 18 15 4Z" />
            <path fill="#d6ff36" d="M31 1Q32 8 39 9Q32 10 31 17Q30 10 23 9Q30 8 31 1Z" />
          </g>
        </svg>
      </h2>
      <button
        v-if="skin === 'bolt' && stats"
        class="stats-toggle bolt-toggle ml-auto"
        :aria-expanded="statsOpen"
        aria-controls="account-stats"
        :title="t('velora.details')"
        :aria-label="t('velora.details')"
        @click="statsOpen = !statsOpen"
      >
        <Icon name="chart" size="sm" :stroke-width="2" />
        <span class="hidden sm:inline">{{ t('velora.details') }}</span>
        <Icon name="chevronDown" size="xs" class="hidden sm:block" />
      </button>
    </template>
    <template v-if="skin === 'bolt'" #action>
      <router-link
        class="btn btn-primary shrink-0 gap-1"
        to="/keys?create=1"
        :title="t('dashboard.createApiKey')"
        :aria-label="t('dashboard.createApiKey')"
      >
        <Icon name="plus" size="sm" /><span>{{ t('dashboard.createApiKey') }}</span>
      </router-link>
    </template>
    <div :class="skin === 'classic' ? 'space-y-6' : ['user-dashboard', skin === 'bolt' ? 'bolt-dashboard' : 'space-y-5']">
      <div v-if="loading && !stats" class="flex items-center justify-center py-12">
        <LoadingSpinner />
      </div>
      <template v-else-if="stats">
        <UserDashboardStats
          v-model:expanded="statsOpen"
          :stats="stats"
          :can-purchase="canPurchase"
          :balance="user?.balance || 0"
          :is-simple="authStore.isSimpleMode"
          :platform-quotas="platformQuotas"
        />
        <UserDashboardCharts
          :model="chartModel"
          @select-model="selectModel"
          v-model:startDate="startDate"
          v-model:endDate="endDate"
          v-model:granularity="granularity"
          :loading="loadingCharts"
          :trend="trendData"
          :models="modelStats"
          @dateRangeChange="reloadDates"
          @granularityChange="loadCharts"
          @refresh="refreshAll"
        />
        <div :class="skin === 'bolt' ? 'bolt-grid' : skin === 'drift' ? 'px-recent' : 'grid grid-cols-1 gap-6 lg:grid-cols-3'">
          <UserDashboardRecentUsage
            :class="{ 'lg:col-span-2': skin === 'classic' }"
            :data="recentUsage"
            :loading="loadingUsage"
          />
          <UserDashboardQuickActions />
        </div>
      </template>
    </div>
  </AppLayout>
</template>

<script setup lang="ts">
import { useI18n } from 'vue-i18n'
import { FeatureFlags, isFeatureFlagEnabled } from '@/utils/featureFlags'
import Icon from '@/components/icons/Icon.vue'
import { ref, computed, onMounted, watch } from 'vue'
import { useAuthStore } from '@/stores/auth'
import { usageAPI, type UserDashboardStats as UserStatsType } from '@/api/usage'
import AppLayout from '@/components/layout/AppLayout.vue'
import LoadingSpinner from '@/components/common/LoadingSpinner.vue'
import UserDashboardStats from '@/components/user/dashboard/UserDashboardStats.vue'
import UserDashboardCharts from '@/components/user/dashboard/UserDashboardCharts.vue'
import UserDashboardRecentUsage from '@/components/user/dashboard/UserDashboardRecentUsage.vue'
import UserDashboardQuickActions from '@/components/user/dashboard/UserDashboardQuickActions.vue'
import type { UsageLog, TrendDataPoint, ModelStat, PlatformQuotaItem } from '@/types'
import { getMyPlatformQuotas } from '@/api/user'
import { skin } from '@/composables/appearance'
import { dashboardRange } from '@/components/user/dashboard/usageMetrics'

import PixelHero from '@/components/user/drift/PixelHero.vue'
import { art } from '@/components/user/drift/pixelArt'
const { t, locale } = useI18n()
const today = new Date()
const dateText = computed(() => today.toLocaleDateString(locale.value, { year:'numeric', month:'long', day:'numeric', weekday:'long' }))
const greeting = today.getHours() < 12 ? 'pixel.helloAM' : today.getHours() < 18 ? 'pixel.helloPM' : 'pixel.helloNight'
const chartModel = ref<string>()
function selectModel(model?: string) {
  chartModel.value = model
  void loadCharts()
}
watch(skin, () => { if (chartModel.value) selectModel() })
const canPurchase = computed(() => isFeatureFlagEnabled(FeatureFlags.payment))
const authStore = useAuthStore()
const user = computed(() => authStore.user)
const stats = ref<UserStatsType | null>(null)
const statsOpen = ref(false)
const loading = ref(false)
const loadingUsage = ref(false)
const loadingCharts = ref(false)
const trendData = ref<TrendDataPoint[]>([])
const modelStats = ref<ModelStat[]>([])
const recentUsage = ref<UsageLog[]>([])
const platformQuotas = ref<PlatformQuotaItem[] | null>(null)

const initialRange = dashboardRange(7)
const startDate = ref(initialRange.start)
const endDate = ref(initialRange.end)
const granularity = ref<'day' | 'hour'>('day')

const loadStats = async () => {
  loading.value = true
  try {
    await authStore.refreshUser()
    stats.value = await usageAPI.getDashboardStats()
  } catch (error) {
    console.error('Failed to load dashboard stats:', error)
  } finally {
    loading.value = false
  }
}
let chartRequest = 0
let recentRequest = 0
const loadCharts = async () => {
  const id = ++chartRequest
  loadingCharts.value = true
  try {
    const res = await Promise.all([
      usageAPI.getDashboardTrend({
        start_date: startDate.value,
        end_date: endDate.value,
        granularity: granularity.value,
        ...(chartModel.value ? { model: chartModel.value } : {}),
      }),
      usageAPI.getDashboardModels({ start_date: startDate.value, end_date: endDate.value }),
    ])
    if (id !== chartRequest) return
    trendData.value = res[0].trend || []
    modelStats.value = res[1].models || []
  } catch (error) {
    if (id !== chartRequest) return
    trendData.value = []
    modelStats.value = []
    console.error('Failed to load charts:', error)
  } finally {
    if (id === chartRequest) loadingCharts.value = false
  }
}
const loadRecent = async () => {
  const id = ++recentRequest
  loadingUsage.value = true
  try {
    const res = await usageAPI.getByDateRange(startDate.value, endDate.value)
    if (id !== recentRequest) return
    recentUsage.value = res.items.slice(0, 5)
  } catch (error) {
    if (id !== recentRequest) return
    recentUsage.value = []
    console.error('Failed to load recent usage:', error)
  } finally {
    if (id === recentRequest) loadingUsage.value = false
  }
}
const loadPlatformQuotas = async () => {
  try {
    const data = await getMyPlatformQuotas()
    platformQuotas.value = data.platform_quotas ?? []
  } catch (error) {
    console.warn('Failed to load platform quotas:', error)
    platformQuotas.value = []
  }
}
function reloadDates() {
  loadCharts()
  loadRecent()
}
const refreshAll = () => {
  loadStats()
  reloadDates()
  loadPlatformQuotas()
}

onMounted(() => {
  refreshAll()
})
</script>
