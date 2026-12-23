<template>
  <section class="pixel-hero card" :class="kind">
    <div class="pixel-copy">
      <slot />
    </div>
    <img v-if="kind === 'subscriptions'" src="@/assets/velora/pixel/express.png" class="express" alt="" />
    <img v-else-if="kind === 'gift'" :src="art.gift" class="present" alt="" />
    <PixelRobot v-else-if="kind === 'dashboard' || kind === 'keys' || kind === 'profile'" banner class="companion" />
    <i
      v-for="n in 8"
      :key="n"
      aria-hidden="true"
      :style="{
        left: `${35 + ((n * 17) % 63)}%`,
        top: `${6 + ((n * 31) % 60)}%`,
        animationDelay: `${n * -0.4}s`,
      }"
    />
  </section>
</template>
<script setup lang="ts">
import PixelRobot from '@/components/velora/PixelRobot.vue'
import { art } from './pixelArt'
defineProps<{ kind: 'dashboard' | 'keys' | 'gift' | 'profile' | 'subscriptions' | 'affiliate' }>()
</script>
<style scoped>
.pixel-shell .pixel-hero {
  --scenery: var(--px-scene);
  --fade: #fbf7ff;
  --shimmer: #fff9;
  --tint: #ffe1e946;
  position: relative;
  isolation: isolate;
  overflow: hidden;
  display: flex;
  align-items: center;
  min-width: 0;
  width: 100%;
  min-height: clamp(158px, 13.7vw, 214px);
  padding: clamp(18px, 1.65vw, 28px) clamp(22px, 2.3vw, 40px);
  background: linear-gradient(115deg, var(--fade), var(--v-soft));
  border-color: color-mix(in srgb, var(--v-pop) 32%, var(--v-line));
  box-shadow: 0 2px var(--px-rim), 0 9px 22px -9px #53369426;
}
.dark .pixel-shell .pixel-hero {
  --fade: #2b274c;
  --shimmer: #cbc9ff29;
  --tint: #241e4846;
}
.pixel-hero::before, .pixel-hero::after {
  content: '';
  position: absolute;
  inset: 0;
  z-index: -1;
  pointer-events: none;
  border-radius: inherit;
}
/* Keep the horizon and foreground sprites square on both very wide and tall banners. */
.pixel-hero::before {
  background: var(--scenery) right 60% / cover no-repeat;
  image-rendering: pixelated;
}
.pixel-hero::after {
  background: linear-gradient(100deg, var(--fade) 1%, color-mix(in srgb, var(--fade) 72%, transparent) 22%, var(--tint) 42%, transparent 60%);
  box-shadow: inset 0 2px var(--shimmer), inset 0 -3px #5646981a;
}
.pixel-shell .pixel-hero:not(.dashboard,.gift) {
  min-height: clamp(122px, 9vw, 154px);
}
.pixel-hero:not(.dashboard,.gift)::before {
  left: 27%;
  background-position: right 58%;
  mask-image: linear-gradient(90deg, transparent, black 37%);
}
.pixel-hero.profile::before, .pixel-hero.affiliate::before {
  background-image: var(--px-trees), var(--scenery);
  background-size: auto 150%, cover;
  background-position: right 40%, right 58%;
}
.pixel-shell .pixel-hero.profile {
  min-height: clamp(148px, 10.8vw, 174px);
  padding-block: 20px;
}
.profile .pixel-copy :deep(h2) { margin: 0; }
.pixel-hero.subscriptions::before {
  background-position: center 59%;
}
.express {
  position: absolute;
  bottom: -3%;
  right: 0;
  width: auto;
  max-width: none;
  height: 40%;
  mask-image: linear-gradient(90deg, transparent, #000 25%);
  image-rendering: pixelated;
}
.dark .express { filter: brightness(.87) saturate(1.2); }
.pixel-shell .gift {
  --scenery: var(--px-bay);
  min-height: 208px;
}
.pixel-hero.gift::before { background-position: 80% 57%; }
.pixel-copy { position: relative; z-index: 1; min-width: 0; max-width: 68%; }
.pixel-copy :deep(h2) {
  font-size: clamp(24px, 2.2vw, 36px);
  font-weight: 800;
  line-height: 1.24;
  margin-top: 7px;
  letter-spacing: -.025em;
  text-shadow: 0 2px var(--shimmer);
  overflow-wrap: anywhere;
}
.dashboard :deep(h2), .gift :deep(h2) { margin-bottom: 16px; }
.dashboard :deep(h2 img) { width: .82em; height: .82em; vertical-align: -.03em; }
.pixel-copy :deep(.pixel-row) { font-size: 14px; font-weight: 650; gap: 10px; }
.pixel-copy :deep(.pixel-row:first-child:not(:only-child)) { color: var(--v-focus); font-size: 13px; gap: 7px; }
.keys :deep(.pixel-row) { gap: 16px; }
.keys :deep(.pixel-row > img) { filter: drop-shadow(0 3px #6257b53d); }
.keys :deep(.pixel-row b) { font-size: 16px; }
.keys :deep(.pixel-row button) { color: var(--v-focus); font-size: 14px; }
.keys :deep(.pixel-row button:hover) { text-decoration: underline; text-underline-offset: 4px; }
.gift :deep(h2) { font-size: clamp(32px, 3vw, 48px); }
.gift :deep(.pixel-row:last-child) {
  width: fit-content;
  background: color-mix(in srgb, var(--v-panel) 70%, transparent);
  border: 1px solid var(--v-line);
  border-radius: 7px;
  padding: 5px 10px;
  font-size: 13px;
}
.companion {
  right: 13%;
  bottom: 12%;
  height: 72%;
  max-width: 15%;
}
.present {
  position: absolute;
  right: 9%;
  height: 46%;
  max-width: 25%;
  bottom: 23%;
  object-fit: contain;
  image-rendering: pixelated;
  filter: drop-shadow(0 4px #39285938) drop-shadow(0 0 12px #fff6ce5e);
}
.pixel-hero > i {
  position: absolute;
  width: 2px;
  height: 8px;
  background: white;
  pointer-events: none;
  box-shadow: 0 0 7px #fff7;
}
.pixel-hero > i::after { position: absolute; content: ''; inset: 3px -3px; background: inherit; }
@keyframes float-pixel { 50% { translate: 0 -7px; } }
@keyframes shine-pixel { 50% { opacity: 0; } }
@media (prefers-reduced-motion: no-preference) {
  .present { animation: float-pixel 3.6s steps(9) infinite; }
  .pixel-hero > i { animation: shine-pixel 2.7s steps(4) infinite; }
}
@media (max-width: 900px) {
  .pixel-hero.gift::before { background-size: auto 135%; }
  .express { max-width: 70%; height: auto; }
}
@media (max-width: 700px) {
  .pixel-shell .pixel-hero { padding: 16px; }
  .pixel-hero::before, .pixel-hero:not(.dashboard,.gift)::before { left: 0; background-position: 73% bottom; }
  .pixel-hero.profile::before, .pixel-hero.affiliate::before { background-position: right center, 73% bottom; }
  .pixel-hero.gift::before { background-size: cover; }
  .pixel-hero::after { background: linear-gradient(90deg, var(--fade), color-mix(in srgb, var(--fade) 75%, transparent) 36%, transparent 96%); }
  .companion {
    right: 4%;
    top: calc(50% + 16px);
    bottom: auto;
    translate: 0 -50%;
    height: min(22vw, calc(100% - 55px));
    max-width: 21%;
  }
  .pixel-copy { max-width: 78%; }
  .pixel-copy :deep(h2) { font-size: 21px; }
  .pixel-copy :deep(.pixel-row), .pixel-copy :deep(.pixel-row:first-child:not(:only-child)) { font-size: 12px; gap: 6px; }
  .pixel-copy :deep(.pixel-button) { padding: 7px 8px; font-size: 12px; }
  .keys :deep(.pixel-row > img) { width: 28px !important; height: 28px !important; }
  .keys :deep(.pixel-row > div) { max-width: calc(100% - 35px); }
  .keys :deep(.pixel-row b) { font-size: 14px; }
  .keys :deep(.pixel-row button) { font-size: 11px; }
  .pixel-shell .gift { min-height: 155px; }
  .gift :deep(h2) { font-size: 30px; }
  .express { width: 94%; max-width: 470px; right: 0; bottom: -2%; mask-image: linear-gradient(90deg, transparent 12%, black 50%); }
}
@media (max-width: 370px) {
  .keys :deep(.pixel-row > img) { display: none; }
  .keys :deep(.pixel-row > div) { max-width: 100%; }
  .pixel-copy :deep(.pixel-button) { padding-inline: 6px; font-size: 11px; gap: 4px; }
  .dashboard .pixel-copy { max-width: 84%; }
}
</style>
