<template>
  <!-- Custom Home Content: Full Page Mode -->
  <div v-if="hasHomeContent" class="min-h-screen">
    <!-- iframe mode -->
    <iframe
      v-if="isHomeContentUrl"
      :src="homeContent.trim()"
      class="h-screen w-full border-0"
      allowfullscreen
    ></iframe>
    <!-- HTML mode - SECURITY: homeContent is admin-only setting, XSS risk is acceptable -->
    <div v-else v-html="homeContent"></div>
  </div>

  <div v-else :class="{ 'velora-home': skin !== 'classic' }" :data-testid="compactHomeEnabled ? 'compact-home' : undefined">
    <ClassicHome
      v-if="skin === 'classic'"
      :compact="compactHomeEnabled"
      :site-name="siteName"
      :subtitle="customSubtitle || t('home.heroSubtitle')"
      :logo="siteLogo || themeLogo"
      :doc-url="docUrl"
      :has-contact="hasContact"
      :destination="destination"
      :authenticated="isAuthenticated"
      :user-initial="authStore.user?.email?.charAt(0).toUpperCase()"
      @contact="contactOpen = true"
    />
    <div v-else class="world-cover" :class="skin">
      <DriftArt v-if="skin === 'drift'" />
      <header class="cover-nav">
        <div class="cover-logo velora-wordmark">
          <img :src="siteLogo || themeLogo" alt="" />{{ siteName }}
        </div>
        <router-link class="cover-entry" :to="destination">
          {{ isAuthenticated ? t('home.dashboard') : t('home.login') }}
          <Icon name="arrowRight" size="sm" />
        </router-link>
        <div class="cover-tools"><LocaleSwitcher /><AppearanceSwitch /></div>
      </header>
      <main class="cover-stage">
        <div class="cover-copy">
          <h1 v-if="skin === 'bolt'" class="bolt-title">
            <span class="sr-only">One key. More AI.</span>
            <svg viewBox="0 0 405 234" aria-hidden="true" fill="currentColor" fill-rule="evenodd">
              <g transform="translate(16 3) skewX(-6)">
                <path
                  d="M0 27Q0 0 30 0T60 27V75Q60 102 30 102T0 75ZM25 20V82Q25 87 30 87T35 82V20Q35 15 30 15T25 20Z"
                />
                <path
                  d="M66 2H88L101 46V2H122V100H100L87 55V100H66ZM129 2H176V22H154V40H174V59H154V80H178V100H129Z"
                />
                <path
                  d="M201 2H226V39L238 2H263L245 46L265 100H238L226 59V100H201ZM268 2H314V22H292V40H312V59H292V80H315V100H268ZM317 2H341L347 39L355 2H378L360 60V100H335V60ZM369 80H389V100H369Z"
                />
              </g>
              <g
                transform="translate(13 125) skewX(-6)"
                fill="#aa85fb"
                stroke="currentColor"
                stroke-width="2.8"
                class="bolt-shadow"
              >
                <path d="M0 2H32L39 47L46 2H77V100H56V44L47 100H31L21 44V100H0Z" />
                <path
                  d="M83 27Q83 0 113 0T143 27V75Q143 102 113 102T83 75ZM108 20V82Q108 87 113 87T118 82V20Q118 15 113 15T108 20Z"
                />
                <path
                  d="M149 2H179Q208 2 208 23V33Q208 46 195 49Q208 52 208 65V100H183V64Q183 57 174 57V100H149ZM174 19V40Q184 40 184 33V26Q184 19 174 19Z"
                />
                <path
                  d="M214 2H260V22H239V40H258V59H239V80H261V100H214ZM279 100L292 2H329L344 100H319L317 82H306L304 100ZM307 64H316L311 23ZM348 2H373V100H348ZM378 80H398V100H378Z"
                />
              </g>
            </svg>
          </h1>
          <h1 v-else class="drift-title">
            <img v-if="siteName === defaultBrand" src="@/assets/velora/velora.png" :alt="siteName" />
            <span v-else>{{ siteName }}</span>
          </h1>
          <h2>{{ customSubtitle || t(skin === 'bolt' ? 'velora.subtitle' : 'velora.connect') }}</h2>
          <p v-if="skin === 'bolt'">{{ t('velora.intro') }}</p>
          <div class="cover-actions">
            <router-link class="cover-go" :to="destination">
              {{ t(isAuthenticated ? 'home.goToDashboard' : 'home.getStarted')
              }}<Icon name="arrowRight" size="md" />
            </router-link>
            <button v-if="hasContact" type="button" data-testid="contact-button" @click="contactOpen = true">
              <Icon name="chatBubble" size="sm" aria-hidden="true" />
              {{ t('velora.contact') }}
            </button>
          </div>
        </div>
        <BoltArt v-if="skin === 'bolt'" />
      </main>
      <div class="cover-vendors">
        <span
          ><svg
            viewBox="0 0 24 24"
            fill="none"
            stroke="currentColor"
            stroke-width="1.7"
            aria-hidden="true"
          >
            <path
              v-for="i in 6"
              :key="i"
              :transform="`rotate(${i * 60} 12 12)`"
              d="M8.9 13.75V6.7a5.05 5.05 0 0 1 9.35-2.5l.44.83"
            /></svg
          >OpenAI</span
        >
        <i>✳</i>
        <span
          ><svg viewBox="0 0 24 24" aria-hidden="true">
            <path
              v-for="i in 12"
              :key="i"
              :transform="`rotate(${i * 30 + 7} 12 12)`"
              d="M11 12 10.3 1 13 .4 13.1 12Z"
            /></svg
          >Anthropic</span
        >
        <i>✳</i>
        <span
          ><svg viewBox="0 0 24 24" aria-hidden="true">
            <path d="M12 0C13 7 17 11 24 12 17 13 13 17 12 24 11 17 7 13 0 12 7 11 11 7 12 0Z" /></svg
          >Google</span
        >
        <i>✳</i>
        <span
          ><svg viewBox="0 0 24 24" aria-hidden="true">
            <path d="M2 6q4 3 8 7 4-1 7-5 0-4 5-4 0 4-3 5 4 7-2 10Q7 24 1 11L.5 6Z" /></svg
          >DeepSeek</span
        >
      </div>
    </div>
    <BaseDialog
      :show="contactOpen && hasContact"
      :title="t('velora.contact')"
      :close-label="t('common.close')"
      trap-focus
      @close="contactOpen = false"
    >
      <div class="space-y-2 text-sm font-semibold">
        <a
          v-for="contact in contacts"
          :key="contact.href"
          :href="contact.href"
          class="flex flex-wrap items-center justify-between gap-2 rounded-[var(--v-radius)] border border-gray-200 bg-gray-50 px-3 py-3 text-[var(--v-ink)] transition-colors hover:border-[var(--v-focus)] hover:bg-[var(--v-soft)] focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[var(--v-focus)] sm:px-4 dark:border-dark-700 dark:bg-dark-800 dark:hover:border-[var(--v-focus)] dark:hover:bg-[var(--v-soft)]"
        >
          <span class="flex items-center gap-2">
            <Icon :name="contact.icon" size="md" class="hidden sm:block" aria-hidden="true" />
            <span>{{ contact.label }}:<span class="ml-1 tabular-nums">{{ contact.number }}</span></span>
          </span>
          <span class="ml-auto flex items-center gap-1 text-xs text-[var(--v-focus)] sm:text-sm">
            {{ contact.action }}
            <Icon name="arrowRight" size="sm" aria-hidden="true" />
          </span>
        </a>
        <p v-if="siteContact.text" class="whitespace-pre-wrap break-words p-2">{{ siteContact.text }}</p>
      </div>
    </BaseDialog>
    <HomeDetails
      v-if="skin !== 'classic' && !compactHomeEnabled"
      :site-name="siteName"
      :logo="siteLogo || themeLogo"
      :doc-url="docUrl"
    />
  </div>
</template>

<script setup lang="ts">
import AppearanceSwitch from '@/components/velora/AppearanceSwitch.vue'
import BoltArt from '@/components/velora/BoltArt.vue'
import ClassicHome from '@/components/velora/ClassicHome.vue'
import DriftArt from '@/components/velora/DriftArt.vue'
import HomeDetails from '@/components/velora/HomeDetails.vue'
import BaseDialog from '@/components/common/BaseDialog.vue'
import { skin, themeLogo } from '@/composables/appearance'
import { defaultBrand, displayBrand } from '@/utils/branding'
import '@/components/velora/motion.css'
import '@/components/velora/cover.css'
import { ref, computed, onMounted, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { useAuthStore, useAppStore } from '@/stores'
import LocaleSwitcher from '@/components/common/LocaleSwitcher.vue'
import Icon from '@/components/icons/Icon.vue'
import { parseSiteContact } from '@/utils/siteContact'
import { isMobileDevice } from '@/utils/device'
import { sanitizeUrl } from '@/utils/url'

const { t } = useI18n()

const authStore = useAuthStore()
const appStore = useAppStore()

// Site settings - directly from appStore (already initialized from injected config)
const siteName = computed(() =>
  displayBrand(appStore.cachedPublicSettings?.site_name || appStore.siteName),
)
const siteLogo = computed(() =>
  sanitizeUrl(appStore.cachedPublicSettings?.site_logo || appStore.siteLogo || '', {
    allowRelative: true,
    allowDataUrl: true,
  }),
)
const customSubtitle = computed(() => {
  const text = appStore.cachedPublicSettings?.site_subtitle?.trim()
  // The backend returns this English placeholder even when no subtitle is configured.
  if (text === 'Subscription to API Conversion Platform') return ''
  return text && displayBrand(text) !== siteName.value ? text : ''
})
const contactOpen = ref(false)
const contactInfo = computed(() => appStore.cachedPublicSettings?.contact_info?.trim() ?? '')
const hasContact = computed(() => contactInfo.value.length > 0)
const siteContact = computed(() => parseSiteContact(contactInfo.value, isMobileDevice()))
watch(hasContact, available => {
  if (!available) contactOpen.value = false
})
const contacts = computed(() => siteContact.value.links.map(link => ({
  ...link,
  label: link.group ? t('velora.qqGroup') : 'QQ',
  icon: link.group ? 'users' as const : 'chatBubble' as const,
  action: t(link.group ? 'velora.qqViewGroup' : 'velora.qqMessage'),
})))

const docUrl = computed(() =>
  sanitizeUrl(appStore.cachedPublicSettings?.doc_url || appStore.docUrl || ''),
)
const homeContent = computed(() => appStore.cachedPublicSettings?.home_content || '')
const hasHomeContent = computed(() => homeContent.value.trim().length > 0)
const compactHomeEnabled = computed(() => appStore.cachedPublicSettings?.compact_home_enabled === true)

// Check if homeContent is a URL (for iframe display)
const isHomeContentUrl = computed(() => {
  const content = homeContent.value.trim()
  return content.startsWith('http://') || content.startsWith('https://')
})

// Auth state
const isAuthenticated = computed(() => authStore.isAuthenticated)
const isAdmin = computed(() => authStore.isAdmin)
const dashboardPath = computed(() => (isAdmin.value ? '/admin/dashboard' : '/dashboard'))
const destination = computed(() => (isAuthenticated.value ? dashboardPath.value : '/login'))

onMounted(() => {
  // Check auth state
  authStore.checkAuth()

  // Ensure public settings are loaded (will use cache if already loaded from injected config)
  if (!appStore.publicSettingsLoaded) {
    appStore.fetchPublicSettings()
  }
})
</script>
