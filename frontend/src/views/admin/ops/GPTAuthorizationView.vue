<template>
  <AppLayout>
    <div class="authorization-workspace">
      <header class="mb-6 flex flex-wrap items-center justify-between gap-4">
        <div class="flex items-center gap-4">
          <span class="flex h-14 w-14 shrink-0 items-center justify-center rounded-2xl bg-teal-50 text-teal-700 dark:bg-teal-950/30">
            <Icon name="shield" size="lg" />
          </span>
          <div>
            <h1 class="text-2xl font-semibold">{{ t('openaiRelogin.navigation.workspace') }}</h1>
            <p class="mt-1 text-sm text-gray-500 dark:text-gray-400">{{ t('openaiRelogin.workspace.description') }}</p>
          </div>
        </div>
        <RouterLink to="/admin/accounts" class="btn btn-secondary">{{ t('admin.accounts.title') }}</RouterLink>
      </header>

      <CredentialOperationsNav active="import" class="mb-6" />

      <div class="mb-6 grid gap-4 md:grid-cols-3">
        <article v-for="(step, index) in steps" :key="step" class="authorization-step">
          <span class="step-number">{{ index + 1 }}</span>
          <div><h2 class="font-semibold">{{ t(`openaiRelogin.workspace.${step}`) }}</h2><p class="mt-1 text-sm text-gray-500 dark:text-gray-400">{{ t(`openaiRelogin.workspace.${step}Hint`) }}</p></div>
        </article>
      </div>

      <p v-if="leaveBlocked" role="alert" class="mb-4 rounded-xl bg-amber-50 p-4 text-sm text-amber-800 dark:bg-amber-950/30 dark:text-amber-200">{{ t('openaiRelogin.workspace.busy') }}</p>
      <p v-if="completed" role="status" class="mb-4 rounded-xl bg-teal-50 p-4 text-sm text-teal-800 dark:bg-teal-950/30 dark:text-teal-200">{{ t('openaiRelogin.workspace.completed', { count: completed }) }}</p>

      <section class="authorization-card">
        <h2 class="mb-5 text-lg font-semibold">{{ t('openaiRelogin.twoFA.title') }}</h2>
        <p v-if="loading" role="status">{{ t('common.loading') }}</p>
        <div v-else-if="loadFailed" role="alert" class="space-y-3">
          <p>{{ t('openaiRelogin.workspace.optionsFailed') }}</p>
          <button type="button" class="btn btn-secondary" @click="loadOptions">{{ t('common.tryAgain') }}</button>
        </div>
        <template v-else>
          <details class="mb-5 rounded-xl border border-gray-200 p-4 dark:border-dark-600">
            <summary class="cursor-pointer text-sm font-medium">{{ t('openaiRelogin.workspace.settings') }}</summary>
            <p class="mb-4 mt-2 text-sm text-gray-500 dark:text-gray-400">{{ t('openaiRelogin.workspace.settingsHint') }}</p>
            <fieldset :disabled="busy" class="space-y-4" :class="{ 'opacity-60': busy }">
              <div class="grid gap-4 sm:grid-cols-2">
                <div>
                  <label for="gpt-import-name" class="input-label">{{ t('openaiRelogin.workspace.namePrefix') }}</label>
                  <input id="gpt-import-name" v-model="form.name" class="input" :placeholder="t('openaiRelogin.workspace.namePlaceholder')" />
                </div>
                <div>
                  <label class="input-label">{{ t('admin.accounts.proxy') }}</label>
                  <ProxySelector v-model="form.proxy_id" :proxies="proxies" :disabled="busy" />
                </div>
              </div>
              <GroupSelector v-model="form.group_ids" :groups="groups" platform="openai" />
              <div>
                <label for="gpt-import-notes" class="input-label">{{ t('admin.accounts.notes') }}</label>
                <textarea id="gpt-import-notes" v-model="form.notes" class="input" rows="2" />
              </div>
            </fieldset>
          </details>
          <OpenAITwoFAImport :import-credential="importCredential" @busy="setBusy" />
        </template>
      </section>
    </div>
  </AppLayout>
</template>

<script setup lang="ts">
import { onBeforeUnmount, onMounted, reactive, ref } from 'vue'
import { RouterLink, onBeforeRouteLeave } from 'vue-router'
import { useI18n } from 'vue-i18n'
import AppLayout from '@/components/layout/AppLayout.vue'
import Icon from '@/components/icons/Icon.vue'
import CredentialOperationsNav from '@/components/account/CredentialOperationsNav.vue'
import OpenAITwoFAImport from '@/components/account/OpenAITwoFAImport.vue'
import GroupSelector from '@/components/common/GroupSelector.vue'
import ProxySelector from '@/components/common/ProxySelector.vue'
import { getByPlatform } from '@/api/admin/groups'
import { getAllWithCount } from '@/api/admin/proxies'
import { importOpenAITwoFA } from '@/utils/importOpenAITwoFA'
import type { OpenAIReloginCredentials } from '@/api/admin/openaiRelogin'
import type { AdminGroup, Proxy } from '@/types'

const { t } = useI18n()
const steps = ['login', 'import', 'relogin'] as const
const proxies = ref<Proxy[]>([])
const groups = ref<AdminGroup[]>([])
const loading = ref(true)
const loadFailed = ref(false)
const busy = ref(false)
const leaveBlocked = ref(false)
const completed = ref(0)
const form = reactive({ name: '', notes: '', proxy_id: null as number | null, group_ids: [] as number[] })

async function loadOptions() {
  loading.value = true
  loadFailed.value = false
  try {
    const [proxyList, groupList] = await Promise.all([getAllWithCount(), getByPlatform('openai')])
    proxies.value = proxyList
    groups.value = groupList
  } catch {
    loadFailed.value = true
  } finally {
    loading.value = false
  }
}

async function importCredential(credential: Record<string, unknown>, email: string, login: OpenAIReloginCredentials, signal?: AbortSignal) {
  const result = await importOpenAITwoFA(credential, email, login, {
    name: form.name,
    notes: form.notes || null,
    proxy_id: form.proxy_id,
    group_ids: [...form.group_ids]
  }, signal)
  completed.value++
  return result
}

function setBusy(value: boolean) {
  busy.value = value
  if (!value) leaveBlocked.value = false
}

onBeforeRouteLeave(() => {
  if (busy.value) {
    leaveBlocked.value = true
    return false
  }
})

function preventUnload(event: BeforeUnloadEvent) {
  if (!busy.value) return
  event.preventDefault()
  event.returnValue = ''
}

onMounted(() => {
  void loadOptions()
  window.addEventListener('beforeunload', preventUnload)
})
onBeforeUnmount(() => window.removeEventListener('beforeunload', preventUnload))
</script>

<style scoped>
.authorization-workspace { max-width: 1440px; margin: 0 auto; }
.authorization-step { display: flex; align-items: center; gap: 14px; padding: 20px; border: 1px solid #e0e8ed; border-radius: 16px; background: #fff; }
.step-number { display: flex; align-items: center; justify-content: center; flex-shrink: 0; width: 36px; height: 36px; border-radius: 12px; background: #e9f7f3; color: #008f83; font-weight: 700; }
.authorization-card { padding: 24px; border: 1px solid #e0e8ed; border-radius: 18px; background: #fff; }
:global(.dark) .authorization-step, :global(.dark) .authorization-card { border-color: #2e4047; background: #172329; }
:global(.dark) .step-number { background: #203c3b; color: #73dacb; }
@media (max-width: 640px) { .authorization-card { padding: 16px; } }
</style>
