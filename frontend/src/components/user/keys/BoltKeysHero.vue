<template>
  <section class="bk-hero">
    <div class="bk-art" aria-hidden="true">
      <svg viewBox="0 0 640 244" fill="none" class="bk-orbit">
        <defs>
          <linearGradient id="bk-streak" x1=".02" y1=".8" x2="1" y2=".4">
            <stop stop-color="#e5ff75" stop-opacity="0" /><stop offset=".18" stop-color="#e5ff75" />
            <stop offset=".52" stop-color="#e5ff75" stop-opacity=".4" /><stop offset=".82" stop-color="#e5ff75" stop-opacity=".74" />
            <stop offset="1" stop-color="#e5ff75" stop-opacity="0" />
          </linearGradient>
          <path id="bk-star" d="M0-18C2-4 4-2 18 0 4 2 2 4 0 18-2 4-4 2-18 0-4-2-2-4 0-18Z" />
        </defs>
        <g stroke="url(#bk-streak)" stroke-width="1.65">
          <path d="M-16 234C44 206 56 125 261 79S551 13 664 48" />
          <path d="M117 277Q208 208 365 199C486 189 587 159 713 76" />
        </g>
        <g stroke="#e9ddff" stroke-dasharray="4 6" opacity=".55">
          <path d="M28 269C32 165 213 103 315 77Q529 19 696 23" />
          <path d="M-30 232C126 199 277 253 545 139Q615 108 707 95" />
        </g>
        <g transform="translate(171 68) rotate(-9) scale(1.25)">
          <use href="#bk-star" fill="#c1a0fe" /><path d="M0-18Q-2-2-18 0H0ZM0 18Q2 2 18 0H0Z" fill="#fff" />
        </g>
        <g fill="#fff"><use href="#bk-star" transform="translate(198 90) scale(.34)" /><use href="#bk-star" transform="translate(279 191) scale(.44)" /><use href="#bk-star" transform="translate(535 63) scale(.72)" /></g>
        <g fill="#e1ff5c"><use href="#bk-star" transform="translate(65 147) scale(.52)" /><use href="#bk-star" transform="translate(564 182) scale(.68)" /></g>
      </svg>
      <div class="bk-fob"><img :src="keyring" width="1473" height="720" alt="" draggable="false" /></div>
    </div>
    <div class="bk-intro">
      <h2>{{ t('keys.title') }}<svg viewBox="0 0 27 25" aria-hidden="true"><path d="M3 12 7 2m2 14L20 6m-6 15 10-2" stroke="currentColor" fill="none" stroke-linecap="round" stroke-width="3.1" /></svg></h2>
      <p>{{ t('keys.description') }}</p>
      <button type="button" data-tour="keys-create-btn" @click="emit('create')">
        <Icon name="plus" :stroke-width="2.3" />{{ t('keys.createKey') }}
      </button>
    </div>
  </section>
</template>

<script setup lang="ts">
import { useI18n } from 'vue-i18n'
import Icon from '@/components/icons/Icon.vue'
import keyring from '@/assets/velora/bolt-keyring.webp'

const { t } = useI18n()
const emit = defineEmits<{ create: [] }>()
</script>

<style scoped>
.bk-hero {
  position: relative;
  isolation: isolate;
  overflow: hidden;
  width: 100%;
  padding: clamp(23px, 2.1vw, 34px) clamp(26px, 3.2vw, 52px);
  border: var(--v-edge) solid var(--v-line);
  border-radius: 19px;
  background:
    radial-gradient(ellipse 33% 130% at 77% 119%, #9571dd, #6443a77d 42%, transparent 90%),
    radial-gradient(ellipse 33% 164% at 62% -38%, #50435f, #352d4854 65%, transparent),
    linear-gradient(110deg, #232229, #17161d 37%, #241f31 79%, #2d2444);
  color: white;
  box-shadow: inset 0 1px 1px #ffffff29, var(--v-shadow);
}
.bk-hero::before, .bk-hero::after { content: ''; position: absolute; inset: 0; z-index: -2; }
.bk-hero::before { background: url('@/assets/velora/bolt-grain.png') repeat 0 0 / 108px; mix-blend-mode: screen; opacity: .115; }
.bk-hero::after {
  background: radial-gradient(circle, #f5eeff69 0 .75px, transparent 1.4px) 0 0 / 10px 10px;
  mask-image: radial-gradient(ellipse 50% 160% at 90% 48%, black 5%, #000b 50%, transparent);
}
.bk-art { position: absolute; z-index: -1; top: 50%; right: 2%; width: min(66%, 820px); transform: translateY(-50%); pointer-events: none; }
.bk-orbit { display: block; width: 100%; overflow: visible; }
.bk-fob { position: absolute; top: 50%; left: 21%; width: 61%; transform: translateY(-48%); filter: drop-shadow(3px 14px 9px #1008238f) drop-shadow(0 0 16px #b794ff40); }
.bk-fob img { width: 100%; height: auto; }
.bk-fob::before, .bk-fob::after { content: ''; position: absolute; aspect-ratio: 1; background: #fff; clip-path: polygon(50% 0,60% 40%,100% 50%,60% 60%,50% 100%,40% 60%,0 50%,40% 40%); }
.bk-fob::before { width: 6%; left: 46%; top: 6%; }
.bk-fob::after { width: 4.6%; left: 18%; top: 57%; }
.bk-intro { width: 50%; }
.bk-intro h2 { display: flex; gap: .21em; font-size: clamp(32px, 3.05vw, 46px); font-weight: 850; line-height: 1.2; letter-spacing: -.025em; }
.bk-intro h2 svg { width: .8em; flex: none; align-self: flex-start; color: var(--v-pop); }
.bk-intro p { margin: .44em 0 1.55em; color: #dedbe8; font-size: clamp(14px, 1.1vw, 16px); font-weight: 450; text-wrap: balance; }
.bk-intro button {
  display: inline-flex; align-items: center; justify-content: center; gap: .47em;
  height: clamp(41px, 3.2vw, 48px); padding: 0 1.3em 0 1.08em; border-radius: 11px;
  font-size: clamp(14px, 1.15vw, 17px); font-weight: 750; color: #19191d;
  background: linear-gradient(170deg, #edff8b, var(--v-pop) 56%, #d1f931);
  border: 1px solid #d8fc43; box-shadow: inset 0 1px 1px #fff9, inset 0 -2px #bcdf339c, 0 3px #100e18;
}
.bk-intro button:hover { filter: brightness(1.07); }
.bk-intro button:active { transform: translateY(2px); }
@media (hover: hover) and (prefers-reduced-motion: no-preference) {
  .bk-fob { transition: transform .52s cubic-bezier(.2,.75,.2,1.3); }
  .bk-hero:hover .bk-fob { transform: translateY(-49%) rotate(-1.5deg); }
}
@media (max-width: 900px) {
  .bk-art { width: 73%; right: -3%; }
  .bk-intro { width: 40%; }
  .bk-fob { width: 70%; left: 16%; }
}
@media (max-width: 620px) {
  .bk-hero { padding: 18px 15px; border-radius: 16px; }
  .bk-intro { width: 41%; }
  .bk-intro h2 { font-size: clamp(18px, 6vw, 26px); white-space: nowrap; }
  .bk-intro p { font-size: 12px; margin: .65em 0 1.25em; }
  .bk-intro button { padding-inline: .7em .9em; font-size: 13px; white-space: nowrap; }
  .bk-art { width: 76%; right: -6%; }
  .bk-fob { width: 88%; left: 9%; transform: translateY(-49%) rotate(-7deg); }
}
@media (max-width: 475px) {
  .bk-intro p:lang(zh) { max-width: 8.65em; text-wrap: wrap; }
  .bk-intro:lang(en) button { font-size: 12px; padding-inline: .6em; gap: .3em; }
  .bk-intro:lang(en) button svg { width: 15px; }
}
@media (max-width: 365px) {
  .bk-art { right: -9%; }
}
</style>
