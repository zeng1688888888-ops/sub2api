<template>
  <div
    class="relative flex min-h-screen items-center justify-center px-4 pb-12 pt-24"
    :class="classic ? 'bg-gradient-to-br from-gray-50 via-primary-50/30 to-gray-100 dark:from-dark-950 dark:via-dark-900 dark:to-dark-950' : 'velora-auth'"
  >
    <div v-if="classic" aria-hidden="true" class="pointer-events-none absolute inset-0 overflow-hidden">
      <div class="absolute -right-40 -top-40 h-80 w-80 rounded-full bg-primary-400/20 blur-3xl"></div>
      <div class="absolute -bottom-40 -left-40 h-80 w-80 rounded-full bg-primary-500/15 blur-3xl"></div>
      <div class="absolute left-1/2 top-1/2 h-96 w-96 rounded-full bg-primary-300/10 blur-3xl"></div>
      <div class="classic-grid absolute inset-0"></div>
    </div>
    <router-link
      v-if="!appStore.backendModeEnabled"
      to="/home"
      class="absolute left-5 top-7 z-20 flex items-center gap-2 text-sm font-bold"
      ><Icon name="home" size="sm" />{{ t('velora.home') }}</router-link
    >
    <div class="absolute right-5 top-5 z-20"><AppearanceSwitch /></div>
    <!-- Content Container -->
    <div class="relative z-10 w-full max-w-md">
      <!-- Logo/Brand -->
      <div class="mb-8 text-center">
        <!-- Custom Logo or Default Logo -->
        <template v-if="settingsLoaded">
          <div
            class="brand-icon mb-4 inline-flex h-16 w-16 items-center justify-center overflow-hidden rounded-2xl shadow-lg shadow-primary-500/30"
          >
            <img :src="siteLogo || themeLogo" alt="Logo" class="h-full w-full object-contain" />
          </div>
          <h1 class="mb-2 text-3xl font-bold" :class="classic ? 'bg-gradient-to-r from-primary-600 to-primary-500 bg-clip-text text-transparent' : 'velora-wordmark'">
            {{ siteName }}
          </h1>
          <p class="text-sm text-gray-500 dark:text-dark-400">
            {{ siteSubtitle }}
          </p>
        </template>
      </div>

      <!-- Card Container -->
      <div class="p-6 sm:p-8" :class="classic ? 'card-glass rounded-2xl shadow-glass' : 'card'">
        <slot />
      </div>

      <!-- Footer Links -->
      <div class="mt-6 text-center text-sm">
        <slot name="footer" />
      </div>

      <!-- Copyright -->
      <div class="mt-8 text-center text-xs text-gray-400 dark:text-dark-500">
        &copy; {{ currentYear }} {{ siteName }}. All rights reserved.
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import Icon from '@/components/icons/Icon.vue'
import AppearanceSwitch from '@/components/velora/AppearanceSwitch.vue'
import { useI18n } from 'vue-i18n'
import { skin, themeLogo } from '@/composables/appearance'
import { displayBrand } from '@/utils/branding'
import { computed, onMounted } from 'vue'
import { useAppStore } from '@/stores'
import { sanitizeUrl } from '@/utils/url'

const appStore = useAppStore()
const classic = computed(() => skin.value === 'classic')

const siteName = computed(() => displayBrand(appStore.siteName))
const siteLogo = computed(() =>
  sanitizeUrl(appStore.siteLogo || '', { allowRelative: true, allowDataUrl: true }),
)
const { t } = useI18n()
const siteSubtitle = computed(() => {
  const subtitle = appStore.cachedPublicSettings?.site_subtitle?.trim()
  return subtitle && displayBrand(subtitle) !== siteName.value ? subtitle : t('home.heroSubtitle')
})
const settingsLoaded = computed(() => appStore.publicSettingsLoaded)

const currentYear = computed(() => new Date().getFullYear())

onMounted(() => {
  appStore.fetchPublicSettings()
})
</script>
