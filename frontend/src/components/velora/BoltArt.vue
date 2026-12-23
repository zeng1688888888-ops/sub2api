<template>
  <div ref="anchor" class="bolt-art" :class="{ banner }">
    <div class="poster">
      <div class="inkdots"></div>
      <div class="trackring"></div>
      <div class="trackring outerring"></div>
      <div class="quake"></div>
      <svg class="thunder" viewBox="0 0 146 185">
        <path
          fill="#fffef6"
          stroke="#19171d"
          stroke-width="5.5"
          stroke-linejoin="round"
          d="M82 4L4 110L59 103L35 180L141 66L83 73L139 12Z"
        />
      </svg>
      <div class="toyfuzz"></div>
      <button type="button" class="bunny" :aria-label="t('velora.bunny')">
        <img draggable="false" src="@/assets/velora/rabbit.webp" alt="" /><canvas
          width="816"
          height="944"
          aria-hidden="true"
        ></canvas>
      </button>
      <div class="kapow" aria-hidden="true"></div>
      <svg class="smiley" viewBox="0 0 116 116" fill="none" stroke="#151519" stroke-width="4">
        <circle cx="58" cy="58" r="55" fill="#ffde43" />
        <g fill="#19181d" stroke="none">
          <ellipse cx="44" cy="43" rx="5" ry="13" />
          <ellipse cx="72" cy="43" rx="5" ry="13" />
        </g>
        <path d="M23 65Q57 121 94 65M18 69l10-8m61 1 10 8" stroke-width="5" stroke-linecap="round" />
      </svg>
      <div class="bloom">
        <svg
          viewBox="0 0 120 120"
          class="flare"
          fill="currentColor"
          stroke="#1c1922"
          stroke-linejoin="round"
          stroke-width="2.4"
        >
          <polygon
            points="118.0,60.0 95.5,70.4 108.8,91.4 84.2,88.0 84.1,112.8 65.3,96.6 51.7,117.4 44.6,93.7 22.0,103.8 28.9,80.0 4.3,76.3 23.0,60.0 4.3,43.7 28.9,40.0 22.0,16.2 44.6,26.3 51.7,2.6 65.3,23.4 84.1,7.2 84.2,32.0 108.8,28.6 95.5,49.6"
          /></svg
        ><span>AI</span>
      </div>
      <svg
        class="rays"
        viewBox="0 0 76 81"
        fill="none"
        stroke="#17171a"
        stroke-width="8"
        stroke-linecap="round"
      >
        <path d="M8 34L8 5M33 41L51 16M43 66L72 61" />
      </svg>
    </div>
  </div>
</template>
<script setup lang="ts">
import { rabbitMotion } from './motions'
import './motion.css'
import { ref, onMounted, onBeforeUnmount } from 'vue'
import { useI18n } from 'vue-i18n'
const { t } = useI18n()
const props = defineProps<{ banner?: boolean }>()
const anchor = ref<HTMLElement>()
const controller = new AbortController()
onBeforeUnmount(() => controller.abort())
onMounted(() => {
  const site = props.banner ? anchor.value?.parentElement : anchor.value?.closest<HTMLElement>('.world-cover')
  if (site && window.ResizeObserver) rabbitMotion(site, controller.signal)
})
</script>
<style scoped>
.bolt-art {
  aspect-ratio: 735/640;
  width: 100%;
  position: relative;
  user-select: none;
}
.poster {
  position: absolute;
  left: 0;
  top: 0;
  transform-origin: left top;
  width: 735px;
  height: 640px;
  isolation: isolate;
}
.poster .inkdots {
  position: absolute;
  /* Extend the halftone beyond the poster so it fades out even on wide screens. */
  inset: 0 -25% 0 0;
  background: radial-gradient(currentColor 24%, transparent 31%) 0 0/9px 9px;
  color: #3b2454a8;
  mask-image: radial-gradient(ellipse 50% 50% at 49% 50%, black 34%, transparent);
}
.dark .bolt-art .inkdots {
  color: #c4dbaba8;
}
@media (max-width: 760px) {
  .poster .inkdots {
    background-size: 12px 12px;
  }
}
.poster .trackring {
  width: 680px;
  height: 460px;
  border: 3px solid #16151a;
  background: #d3c0ff;
  border-radius: 100%;
  position: absolute;
  left: 39px;
  top: 87px;
  transform: rotate(-32deg);
}
.poster .outerring {
  width: 840px;
  height: 292px;
  left: -38px;
  top: 159px;
  background: transparent;
  transform: rotate(-25deg);
  border-width: 2px;
}
.poster .quake {
  position: absolute;
  top: 307px;
  left: 48px;
  width: 674px;
  height: 94px;
  background: conic-gradient(#19171b 90deg, #fcfbf5 90deg 180deg, #19171b 180deg 270deg, #fcfbf5 270deg)
    0 0/48px 48px;
  transform: rotate(-18deg) skew(-13deg);
  border-block: 2px solid #19171b;
}
.poster .thunder {
  position: absolute;
  top: 75px;
  left: 90px;
  width: 98px;
  transform: rotate(-8deg);
}
.poster .smiley {
  position: absolute;
  top: 447px;
  right: 48px;
  width: 116px;
  transform: rotate(19deg);
  filter: drop-shadow(4px 5px 0 #151519);
}
.poster .bloom {
  display: grid;
  place-items: center;
  width: 151px;
  height: 151px;
  color: var(--v-pop);
  position: absolute;
  bottom: 32px;
  left: 26px;
  transform: rotate(-13deg);
  filter: drop-shadow(3px 4px 0 #19191c);
}
.bloom .flare {
  width: 100%;
  position: absolute;
  inset: 0;
}
.bloom span {
  font:
    italic 900 54px/1 Impact,
    'Arial Black',
    sans-serif;
  letter-spacing: -1px;
  color: #19191c;
  z-index: 1;
}
.poster .rays {
  position: absolute;
  top: 49px;
  right: 102px;
  width: 70px;
  transform: rotate(15deg);
}
.poster .toyfuzz {
  position: absolute;
  bottom: 10px;
  width: 510px;
  height: 63px;
  left: 96px;
  background: radial-gradient(ellipse, #45374c36, transparent 69%);
  transform: rotate(-3deg);
}
.poster .bunny {
  width: 502px;
  position: absolute;
  top: 22px;
  left: 109px;
  transform: rotate(-10deg);
  filter: drop-shadow(6px 9px 0 #2b1b5024) drop-shadow(3px 12px 10px #6d4ab02e);
}

.poster {
  --lean: 0;
  --look: 0;
  user-select: none;
}
.poster .bunny {
  display: block;
  height: 580px;
  cursor: grab;
  touch-action: none;
  user-select: none;
  animation: sp-rock 5.8s ease-in-out infinite;
  transform-origin: 50% 55%;
}
.poster .bunny.held {
  cursor: grabbing;
  animation-play-state: paused;
}
.bunny img {
  display: block;
  width: 100%;
  height: 100%;
  pointer-events: none;
}
.bunny canvas {
  position: absolute;
  pointer-events: none;
  width: 137.3%;
  height: 137.5%;
  left: -18.65%;
  top: -18.75%;
  display: none;
}
.bunny.rendered canvas {
  display: block;
}
.bunny.rendered img {
  visibility: hidden;
}
.poster .quake {
  translate: calc(var(--lean) * -9px) calc(var(--look) * -3px);
}
.poster .smiley,
.poster .bloom,
.poster .rays,
.poster .thunder,
.poster .inkdots {
  pointer-events: none;
}
.poster .rays {
  translate: calc(var(--lean) * 20px) calc(var(--look) * 12px);
}
.poster .bloom {
  translate: calc(var(--lean) * -16px) calc(var(--look) * -9px);
}
.poster .smiley {
  translate: calc(var(--lean) * 14px) calc(var(--look) * 13px);
}
.poster .thunder {
  translate: calc(var(--lean) * -13px) calc(var(--look) * -10px);
}
.poster .kapow {
  position: absolute;
  top: 155px;
  right: 17px;
  pointer-events: none;
  transform: rotate(13deg);
  font:
    italic 64px/0.96 Impact,
    'Arial Black',
    sans-serif;
  letter-spacing: 1px;
  color: #d7ff34;
  -webkit-text-stroke: 2.5px #1a1820;
  text-shadow: 4px 5px #1a1820;
}
.bunny canvas {
  max-width: none;
}
.bunny.held {
  cursor: grabbing;
}
.bunny {
  padding: 0;
}
.poster .kapow {
  z-index: 6;
}
.dark .bolt-art .rays {
  filter: invert(1);
}
.banner .poster :is(.trackring, .quake, .inkdots, .bloom, .smiley, .rays, .thunder, .toyfuzz) { display: none; }
.banner .poster .bunny { transform: rotate(-7deg); touch-action: pan-y; }
.banner .poster .kapow { right: -18px; top: 78px; }
@media (prefers-reduced-motion: reduce) {
  .banner .poster .bunny { animation: none; }
}
</style>
