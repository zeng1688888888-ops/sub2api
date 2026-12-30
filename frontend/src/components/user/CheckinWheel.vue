<template>
  <div class="wheel-scene" :class="{ turning }">
    <img class="scene-art" :src="stage" alt="" />
    <svg class="wheel-art" viewBox="0 0 720 400" aria-hidden="true" stroke="#21192a" stroke-linejoin="round">
      <g transform="translate(321 201)">
        <g ref="disc" class="wheel-disc" :style="{ transform: `rotate(${-landed}deg)` }">
          <g v-for="(sector, i) in sectors" :key="i" class="wheel-sector" :transform="`rotate(${sector.angle})`">
            <path :d="wedge(sector.width)" :fill="i % 2 ? '#c3a7ff' : '#fffced'" stroke-width="2.15" />
            <g :transform="upright(sector.angle) ? undefined : 'rotate(180 0 -110)'" fill="#251830" stroke="none" text-anchor="middle">
              <text v-if="sector.low === sector.high" y="-103" :font-size="labelSize(sector.high)">{{ rewardAmount(sector.low) }}</text>
              <text v-else :font-size="Math.min(16, labelSize(sector.high) * Math.min(1, sector.width / 36) - 1)">
                <tspan x="0" y="-112">{{ rewardAmount(sector.low) }}</tspan>
                <tspan x="0" y="-95">~{{ rewardAmount(sector.high) }}</tspan>
              </text>
            </g>
            <image :href="coin" x="-16" y="-88" width="32" height="32" :transform="upright(sector.angle) ? undefined : 'rotate(180 0 -72)'" />
          </g>
        </g>
        <circle r="146" stroke-width="4" fill="none" />
        <circle r="141.5" stroke-width="4" stroke="#52208e" opacity=".16" fill="none" />
        <circle r="47" cy="4" fill="#48237e" stroke-width="4.5" />
        <circle r="46" fill="#d6ff36" stroke-width="4.2" />
        <circle r="37" stroke="#93bf21" stroke-width="1.8" fill="none" />
        <path d="M-39-7A40 40 0 0 1-12-38M-5-39h2M29 28l5-6" stroke="#fff" stroke-width="4.4" fill="none" stroke-linecap="round" />
        <path v-if="checked" d="M-20 0 -6 14 20-14" stroke-linecap="round" stroke-width="9" fill="none" />
        <g v-else-if="locked" stroke-width="5">
          <path d="M-12 0V-10a12 12 0 0 1 24 0V0" fill="none" />
          <rect x="-18" y="-5" width="36" height="26" rx="5" fill="#21192a" />
          <path d="M0 5v6" stroke="#d6ff36" stroke-linecap="round" />
        </g>
        <path v-else d="M7-26 -21 6H-2L-6 26 25-8H5L12-26Z" stroke-width="3" fill="#20182b" />
        <image v-if="!checked || match(entry)" :href="pointer" x="-26" y="-193" width="52" height="62" class="wheel-needle" />
      </g>
    </svg>
    <button v-if="!checked" type="button" class="hub" :aria-label="t('checkin.wheel')" :disabled="disabled || locked" @click="emit('claim')" />
  </div>
</template>

<script setup lang="ts">
import { computed, onBeforeUnmount, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import type { CheckinEntry } from '@/api/checkin'
import coin from '@/assets/velora/checkin/coin.svg'
import pointer from '@/assets/velora/checkin/pointer.svg'
import stage from '@/assets/velora/checkin/stage.svg'
import { rewardAmount, wheelSectors } from '@/utils/checkin'

const props = defineProps<{
  min: number
  max: number
  entry?: CheckinEntry
  disabled: boolean
  checked: boolean
  locked?: boolean
}>()
const emit = defineEmits<{ claim: [] }>()
const { t } = useI18n()
const disc = ref<SVGGElement>()
const turning = ref(false)
const sectors = computed(() => wheelSectors(props.min, props.max))

// Only the base reward determines the pointer. Never imply a prize for an
// exhausted budget, a legacy entry or a receipt outside the current rules.
function match(entry?: CheckinEntry) {
  if (!entry?.base_cents || entry.source === 'legacy') return undefined
  const hits = sectors.value.filter(s => s.low <= entry.base_cents && entry.base_cents <= s.high)
  return hits.length ? hits[entry.streak % hits.length] : undefined
}
const landed = computed(() => match(props.entry)?.angle ?? 0)
function upright(angle: number) {
  const relative = (angle - landed.value + 360) % 360
  return relative <= 90 || relative >= 270
}
function labelSize(cents: number) {
  return Math.min(21, 105 / rewardAmount(cents).length)
}
function wedge(width: number) {
  const half = width * Math.PI / 360
  const x = 146 * Math.sin(half), y = -146 * Math.cos(half)
  return `M0 0 L${-x} ${y} A146 146 0 0 1 ${x} ${y} Z`
}

let motion: Animation | undefined
async function spin(entry: CheckinEntry) {
  const target = match(entry)
  if (!target || !disc.value?.animate || document.hidden || window.matchMedia?.('(prefers-reduced-motion: reduce)').matches) return
  turning.value = true
  try {
    motion = disc.value.animate([
      { transform: 'rotate(0deg)' },
      { transform: `rotate(${1800 - target.angle}deg)` },
    ], { duration: 2450, easing: 'cubic-bezier(.16,.65,.12,1)' })
    await motion.finished
  } catch {
    // A cancelled animation never invalidates a successful server receipt.
  } finally {
    turning.value = false
    motion = undefined
  }
}
onBeforeUnmount(() => motion?.cancel())
defineExpose({ spin })
</script>

<style scoped>
.wheel-scene { position: relative; aspect-ratio: 1.8; }
.scene-art, .wheel-art { position: absolute; inset: 0; width: 100%; height: 100%; user-select: none; pointer-events: none; }
.wheel-art { font-family: Arial, sans-serif; font-weight: 900; letter-spacing: -.6px; }
.wheel-disc { transform-origin: 0 0; transform-box: view-box; }
.wheel-needle { transform-origin: 0 -176px; }
.turning .wheel-needle { animation: wheel-tick .16s ease-in-out 10 alternate; }
.hub { position: absolute; left: 38.1%; top: 38.5%; width: 13%; height: 23%; border-radius: 50%; background: transparent; border: none; }
.hub:disabled { cursor: default; }
@keyframes wheel-tick { to { transform: rotate(-14deg); } }
@media (prefers-reduced-motion: reduce) { .turning .wheel-needle { animation: none; } }
</style>
