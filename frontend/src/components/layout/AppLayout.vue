<template>
  <div
    class="app-shell min-h-screen"
    :class="{
      'bg-gray-50 dark:bg-dark-950': adminPage,
      'pixel-shell': skin === 'drift',
      'top-nav': horizontal,
      'side-nav-open': !sidebarCollapsed
    }"
  >
    <div v-if="adminPage" aria-hidden="true" class="pointer-events-none fixed inset-0 bg-mesh-gradient"></div>

    <!-- Sidebar -->
    <AppSidebar v-if="!horizontal" />

    <!-- Main Content Area -->
    <div
      class="app-content relative min-h-screen transition-all duration-300"
      :class="[sidebarCollapsed ? 'lg:ml-[72px]' : 'lg:ml-64']"
    >
      <!-- Header -->
      <AppHeader :show-page-title="!horizontal || !$slots.heading">
        <template v-if="horizontal" #navigation>
          <AppSidebar horizontal />
        </template>
        <template v-if="horizontal" #action>
          <slot name="action" />
        </template>
      </AppHeader>

      <!-- Main Content -->
      <main class="p-4 md:p-6 lg:p-8">
        <div v-if="$slots.heading" class="page-heading mb-5 flex items-center justify-between gap-2">
          <slot name="heading" />
          <slot v-if="!horizontal" name="action" />
        </div>
        <slot />
      </main>
    </div>
  </div>
</template>

<script setup lang="ts">
import '@/styles/onboarding.css'
import { useMediaQuery } from '@vueuse/core'
import { adminPage, skin } from '@/composables/appearance'
import { computed, onMounted } from 'vue'
import { useAppStore } from '@/stores'
import { useAuthStore } from '@/stores/auth'
import { useOnboardingTour } from '@/composables/useOnboardingTour'
import { useOnboardingStore } from '@/stores/onboarding'
import AppSidebar from './AppSidebar.vue'
import AppHeader from './AppHeader.vue'

const appStore = useAppStore()
const authStore = useAuthStore()
const sidebarCollapsed = computed(() => appStore.sidebarCollapsed)
const isAdmin = computed(() => authStore.user?.role === 'admin')

const wide = useMediaQuery('(min-width: 1024px)')
const horizontal = computed(() => wide.value && skin.value === 'bolt' && !isAdmin.value && !appStore.backendModeEnabled)

const { replayTour } = useOnboardingTour({
  storageKey: isAdmin.value ? 'admin_guide' : 'user_guide',
  autoStart: true
})

const onboardingStore = useOnboardingStore()

onMounted(() => {
  onboardingStore.setReplayCallback(replayTour)
})

defineExpose({ replayTour })
</script>
