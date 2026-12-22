<template>
  <nav class="credential-nav" :aria-label="t('openaiRelogin.navigation.label')">
    <RouterLink v-for="item in items" :key="item.key" :to="item.to"
      :aria-current="current === item.key ? 'page' : undefined"
      :class="{ active: current === item.key }">{{ t(item.label) }}</RouterLink>
  </nav>
</template>

<script setup lang="ts">
import { computed } from 'vue'
import { RouterLink, useRoute } from 'vue-router'
import { useI18n } from 'vue-i18n'
type Section = 'import' | 'credentials' | 'rules'
const props = defineProps<{ active?: Section }>()
const { t } = useI18n()
const route = useRoute()
const current = computed(() => props.active ?? (route.path === '/admin/token-guard-v2'
  ? (route.query.section === 'rules' ? 'rules' : 'credentials')
  : 'import'))
const items = [
  { key: 'import', to: '/admin/accounts/gpt-authorization', label: 'openaiRelogin.navigation.import' },
  { key: 'credentials', to: '/admin/token-guard-v2', label: 'tokenGuardV2.title' },
  { key: 'rules', to: '/admin/token-guard-v2?section=rules', label: 'tokenGuardV2.rulesTab' }
]
</script>

<style scoped>
.credential-nav { display:flex; width:fit-content; max-width:100%; gap:4px; overflow-x:auto; padding:5px; border:1px solid #dfe8ee; border-radius:16px; background:#f5f8fb; }
.credential-nav a { flex-shrink:0; padding:10px 15px; border-radius:11px; color:#536780; font-size:14px; font-weight:600; white-space:nowrap; transition:background .15s,color .15s; }
.credential-nav a:hover { background:#e9f5f2; color:#008f83; }
.credential-nav a.active { background:#fff; color:#008f83; box-shadow:0 1px 5px #1d425014; }
:global(.dark) .credential-nav { background:#172329; border-color:#2e4047; }
:global(.dark) .credential-nav a { color:#a7bec5; }
:global(.dark) .credential-nav a.active { background:#203c3b; color:#73dacb; }
</style>
