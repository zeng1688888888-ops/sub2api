<template>
  <button
    class="bk-copy"
    type="button"
    :class="{ 'bk-copied': copied }"
    :aria-label="`${label} · ${name}`"
    :title="label"
    @click="emit('copy')"
  >
    <code>{{ maskApiKey(value) }}</code>
    <Icon :name="copied ? 'check' : 'copy'" size="sm" :stroke-width="2" />
  </button>
</template>

<script setup lang="ts">
import { computed } from 'vue'
import { useI18n } from 'vue-i18n'
import Icon from '@/components/icons/Icon.vue'
import { maskApiKey } from '@/utils/maskApiKey'

const props = defineProps<{ value: string; copied: boolean; name: string }>()
const emit = defineEmits<{ copy: [] }>()
const { t } = useI18n()
const label = computed(() => t(props.copied ? 'keys.copied' : 'keys.copyToClipboard'))
</script>
