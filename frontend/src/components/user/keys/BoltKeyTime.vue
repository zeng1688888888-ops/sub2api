<template>
  <time class="bk-time" :datetime="value">
    {{ formatDateOnly(value) }}
    <small>{{ formatTime(value) }}</small>
  </time>
</template>

<script setup lang="ts">
import { formatDateOnly, formatTime } from '@/utils/format'

defineProps<{ value: string }>()
</script>
