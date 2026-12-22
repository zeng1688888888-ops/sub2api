<template>
  <div
    class="classic-home relative flex min-h-screen flex-col overflow-hidden text-gray-900 dark:text-white"
    :class="compact ? 'bg-gray-50 dark:bg-dark-950' : 'bg-gradient-to-br from-gray-50 via-primary-50/30 to-gray-100 dark:from-dark-950 dark:via-dark-900 dark:to-dark-950'"
  >
    <div v-if="!compact" aria-hidden="true" class="classic-grid pointer-events-none absolute inset-0 overflow-hidden">
      <div class="absolute -right-40 -top-40 h-96 w-96 rounded-full bg-primary-400/20 blur-3xl"></div>
      <div class="absolute -bottom-40 -left-40 h-96 w-96 rounded-full bg-primary-500/15 blur-3xl"></div>
      <div class="absolute left-1/3 top-1/4 h-72 w-72 rounded-full bg-primary-300/10 blur-3xl"></div>
      <div class="absolute bottom-1/4 right-1/4 h-64 w-64 rounded-full bg-primary-400/10 blur-3xl"></div>
    </div>

    <header class="relative z-20 px-3 py-4 sm:px-6" :class="{ 'border-b dark:border-dark-800': compact }">
      <nav class="mx-auto flex flex-wrap items-center justify-between gap-2" :class="compact ? 'max-w-5xl' : 'max-w-6xl'">
        <div class="flex min-w-0 flex-1 items-center gap-3">
          <img :src="logo" :alt="siteName" class="h-9 w-9 shrink-0 rounded-xl object-contain shadow-md sm:h-10 sm:w-10" />
          <span v-if="compact" class="hidden truncate font-semibold sm:block">{{ siteName }}</span>
        </div>
        <div class="flex items-center gap-1.5 sm:gap-3">
          <LocaleSwitcher />
          <AppearanceSwitch />
          <router-link
            :to="destination"
            class="inline-flex shrink-0 items-center gap-1.5 rounded-full bg-gray-900 px-3 py-1.5 text-xs font-medium text-white hover:bg-gray-800 dark:bg-dark-800 dark:hover:bg-dark-700"
          >
            <span v-if="authenticated && userInitial" class="hidden h-5 w-5 items-center justify-center rounded-full bg-gradient-to-br from-primary-400 to-primary-600 text-[10px] sm:flex">
              {{ userInitial }}
            </span>
            {{ t(authenticated ? 'home.dashboard' : 'home.login') }}
          </router-link>
        </div>
      </nav>
    </header>

    <main class="relative z-10 flex-1 px-4 py-12 sm:px-6 sm:py-16" :class="{ 'grid place-items-center': compact }">
      <div class="mx-auto w-full max-w-6xl">
        <div :class="compact ? 'mx-auto max-w-2xl' : 'mb-12 flex flex-col items-center justify-between gap-12 lg:flex-row lg:gap-16'">
          <div class="min-w-0 flex-1 text-center [overflow-wrap:anywhere]" :class="{ 'lg:text-left': !compact }">
            <img v-if="compact" :src="logo" alt="" class="mx-auto mb-6 h-20 w-20 rounded-2xl object-contain" />
            <h1 class="mb-4 font-bold" :class="compact ? 'text-3xl md:text-4xl' : 'text-4xl md:text-5xl lg:text-6xl'">{{ siteName }}</h1>
            <p class="mb-8 whitespace-pre-wrap text-gray-600 dark:text-dark-300" :class="{ 'text-lg md:text-xl': !compact }">{{ subtitle }}</p>
            <div class="flex flex-wrap justify-center gap-3" :class="{ 'lg:justify-start': !compact }">
              <router-link :to="destination" class="btn btn-primary gap-2 px-5 py-3 shadow-lg shadow-primary-500/30 sm:px-8 sm:text-base">
                {{ t(authenticated ? 'home.goToDashboard' : compact ? 'home.login' : 'home.getStarted') }}
                <Icon name="arrowRight" size="md" :stroke-width="2" />
              </router-link>
              <button v-if="hasContact" type="button" data-testid="contact-button" class="btn btn-secondary gap-2 px-5 py-3 sm:text-base" @click="$emit('contact')">
                <Icon name="chatBubble" size="sm" aria-hidden="true" />{{ t('velora.contact') }}
              </button>
            </div>
          </div>
          <ClassicTerminal v-if="!compact" />
        </div>

        <template v-if="!compact">
          <div class="mb-12 flex flex-wrap justify-center gap-4 md:gap-6">
            <div v-for="item in features" :key="item.tag" class="inline-flex items-center gap-2.5 rounded-full border border-gray-200/50 bg-white/80 px-5 py-2.5 text-sm font-medium text-gray-700 shadow-sm backdrop-blur-sm dark:border-dark-700/50 dark:bg-dark-800/80 dark:text-dark-200">
              <Icon :name="art[item.art].tag" size="sm" class="text-primary-500" />{{ t(item.tag) }}
            </div>
          </div>
          <div class="mb-12 grid gap-6 md:grid-cols-3">
            <article v-for="item in features" :key="item.title" class="group rounded-2xl border border-gray-200/50 bg-white/60 p-6 backdrop-blur-sm transition-shadow hover:shadow-xl hover:shadow-primary-500/10 dark:border-dark-700/50 dark:bg-dark-800/60">
              <div class="mb-4 flex h-12 w-12 items-center justify-center rounded-xl bg-gradient-to-br text-white shadow-lg transition-transform motion-safe:group-hover:scale-110" :class="art[item.art].color">
                <Icon :name="art[item.art].icon" size="lg" />
              </div>
              <h3 class="mb-2 text-lg font-semibold">{{ t(item.title) }}</h3>
              <p class="text-sm leading-relaxed text-gray-600 dark:text-dark-400">{{ t(item.description) }}</p>
            </article>
          </div>
          <section class="text-center">
            <h2 class="mb-3 text-2xl font-bold">{{ t('home.providers.title') }}</h2>
            <p class="mb-8 text-sm text-gray-600 dark:text-dark-400">{{ t('home.providers.description') }}</p>
            <ul class="mb-16 flex flex-wrap justify-center gap-4">
              <li v-for="provider in providers" :key="provider.platform" class="flex items-center gap-2 rounded-xl border border-primary-200 bg-white/60 px-5 py-3 text-sm font-medium text-gray-700 ring-1 ring-primary-500/20 backdrop-blur-sm dark:border-primary-800 dark:bg-dark-800/60 dark:text-dark-200">
                <span class="grid h-8 w-8 place-items-center rounded-lg bg-gradient-to-br text-xs font-bold text-white" :class="badges[provider.platform].color" aria-hidden="true">{{ badges[provider.platform].letter }}</span>
                {{ provider.platform === 'openai' ? 'GPT' : t(provider.label) }}
                <small class="rounded bg-primary-100 px-1.5 py-0.5 text-[10px] text-primary-600 dark:bg-primary-900/30 dark:text-primary-400">{{ t('home.providers.supported') }}</small>
              </li>
              <li class="flex items-center gap-2 rounded-xl border bg-white/40 px-5 py-3 text-sm font-medium opacity-60 dark:bg-dark-800/40">
                <span class="grid h-8 w-8 place-items-center rounded-lg bg-gradient-to-br from-gray-500 to-gray-600 text-white">+</span>
                {{ t('home.providers.more') }}
                <small class="rounded bg-gray-100 px-1.5 py-0.5 text-[10px] dark:bg-dark-700">{{ t('home.providers.soon') }}</small>
              </li>
            </ul>
          </section>
        </template>
      </div>
    </main>
    <footer class="relative flex flex-wrap justify-center gap-4 border-t border-gray-200/50 px-6 py-6 text-center text-sm text-gray-500 dark:border-dark-800/50 dark:text-dark-400">
      <span>&copy; {{ currentYear }} {{ siteName }}. {{ t('home.footer.allRightsReserved') }}</span>
      <a v-if="!compact && docUrl" :href="docUrl" target="_blank" rel="noopener noreferrer" class="hover:text-primary-600">{{ t('home.docs') }}</a>
    </footer>
  </div>
</template>

<script setup lang="ts">
import { useI18n } from 'vue-i18n'
import LocaleSwitcher from '@/components/common/LocaleSwitcher.vue'
import Icon from '@/components/icons/Icon.vue'
import AppearanceSwitch from './AppearanceSwitch.vue'
import ClassicTerminal from './ClassicTerminal.vue'
import { features, providers } from './homeContent'

defineProps<{
  compact: boolean
  siteName: string
  subtitle: string
  logo: string
  docUrl: string
  hasContact: boolean
  destination: string
  authenticated: boolean
  userInitial?: string
}>()
defineEmits<{ contact: [] }>()
const { t } = useI18n()
const currentYear = new Date().getFullYear()
const art = {
  key: { tag: 'swap', icon: 'server', color: 'from-blue-500 to-blue-600 shadow-blue-500/30' },
  shield: { tag: 'shield', icon: 'shield', color: 'from-primary-500 to-primary-600 shadow-primary-500/30' },
  coin: { tag: 'chart', icon: 'creditCard', color: 'from-purple-500 to-purple-600 shadow-purple-500/30' },
} as const
const badges = {
  anthropic: { letter: 'C', color: 'from-orange-400 to-orange-500' },
  openai: { letter: 'G', color: 'from-green-500 to-green-600' },
  gemini: { letter: 'G', color: 'from-blue-500 to-blue-600' },
  antigravity: { letter: 'A', color: 'from-rose-500 to-pink-600' },
}
</script>
