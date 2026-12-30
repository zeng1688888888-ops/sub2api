<template>
  <component :is="skin === 'drift' ? PixelHero : 'section'" v-bind="skin === 'drift' ? { kind: 'profile' } : {}"
    class="club-hero card" :class="`hero-${skin}`">
    <template v-if="skin === 'bolt'">
      <div class="illustration" aria-hidden="true">
        <svg viewBox="0 0 600 230" fill="none" preserveAspectRatio="none">
          <g transform="rotate(-15 300 115)">
            <ellipse cx="300" cy="115" rx="308" ry="70" stroke="#deff51" stroke-width="1.6" />
            <ellipse cx="300" cy="115" rx="270" ry="63" stroke="#fffb" stroke-dasharray="3 5" />
          </g>
          <path fill="#fff" d="M80 36q12 0 12-15 0 15 12 15-12 0-12 15 0-15-12-15M542 99q11 0 11-15 0 15 11 15-11 0-11 15 0-15-11-15M65 188q8 0 8-11 0 11 8 11-8 0-8 11 0-11-8-11" />
          <path fill="#deff51" d="M96 116q17 0 17-19 0 19 17 19-17 0-17 19 0-19-17-19" />
        </svg>
        <img class="coin" src="@/assets/velora/bolt-redeem-coin.svg" alt="" />
        <img class="rabbit" src="@/assets/velora/rabbit.webp" alt="" draggable="false" />
        <img class="coin large" src="@/assets/velora/bolt-redeem-coin.svg" alt="" />
      </div>
      <div class="club-mark"><Icon name="bolt" size="sm" /> VELORA QQ CLUB</div>
    </template>
    <div v-if="skin === 'drift'" class="pixel-row">
      <img class="pixel-icon" :src="art.robot" alt="" />{{ t('nav.qqBinding') }}
    </div>
    <h2>{{ t('qqClub.hero') }}<span>{{ t('qqClub.heroAccent') }}</span></h2>
    <p v-if="skin !== 'drift'">{{ t('qqClub.groupHint') }}</p>
    <div class="group-links">
      <a class="btn btn-secondary" :href="qqGroupHref(groupId)">
        <Icon name="users" size="sm" />{{ t('qqClub.join') }}<Icon name="externalLink" size="sm" />
      </a>
      <button type="button" class="copy-group" :aria-label="`${t('qqClub.groupAction')} ${groupId}`"
        :title="t('qqClub.groupAction')" @click="copyToClipboard(groupId)">
        {{ t('velora.qqGroup') }} <strong class="group-number">{{ groupId }}</strong> <Icon name="copy" size="sm" />
      </button>
    </div>
  </component>
</template>

<script setup lang="ts">
import { useI18n } from 'vue-i18n'
import Icon from '@/components/icons/Icon.vue'
import PixelHero from '@/components/user/drift/PixelHero.vue'
import { art } from '@/components/user/drift/pixelArt'
import { skin } from '@/composables/appearance'
import { useClipboard } from '@/composables/useClipboard'
import { qqGroupHref } from '@/utils/siteContact'

defineProps<{ groupId: string }>()
const { t } = useI18n()
const { copyToClipboard } = useClipboard()
</script>

<style scoped>
.club-hero { width: 100%; min-width: 0; color: var(--v-ink); }
.club-hero:not(.hero-drift) { padding: clamp(22px, 2.6vw, 38px) clamp(21px, 3.25vw, 50px); }
.hero-classic { max-width: 1080px; margin: auto; }
.hero-classic h2 { font-weight: 700; font-size: 26px; }
.club-hero h2 span { color: var(--v-focus); }
.club-hero p { margin-top: 9px; font-size: 14px; line-height: 1.7; opacity: .88; }
.group-links, .group-links > *, .club-mark { display: flex; align-items: center; gap: 8px; }
.group-links { margin-top: 22px; gap: 6px 21px; flex-wrap: wrap; font-size: 14px; }
.copy-group { min-height: 34px; font-variant-numeric: tabular-nums; }
.copy-group:hover { text-decoration: underline; text-underline-offset: 4px; }
.hero-drift .group-links { margin-top: 15px; }
.club-hero.hero-bolt {
  position: relative; isolation: isolate; overflow: hidden; border-radius: 18px; color: white;
  background: radial-gradient(ellipse 32% 150% at 77% 116%, #b48aff, #7542ce 32%, #43297788 64%, transparent),
    linear-gradient(108deg, #26262f 0%, #131218 40%, #352a4d);
}
.hero-bolt::before, .hero-bolt::after { content: ''; position: absolute; inset: 0; z-index: -2; }
.hero-bolt::before { background: url('@/assets/velora/bolt-grain.png') 0 0 / 112px; mix-blend-mode: screen; opacity: .115; }
.hero-bolt::after {
  background: radial-gradient(#fffaff99 .9px, transparent 1.4px) 0 0 / 10px 10px;
  mask-image: radial-gradient(ellipse 36% 130% at 74% 64%, #000, transparent 100%);
}
.club-mark { color: var(--v-pop); font: italic 900 12px/1.3 Arial, sans-serif; letter-spacing: 1.5px; }
.club-mark svg { fill: currentColor; }
.club-mark::after { content: ''; height: 8px; width: 42px; background: repeating-linear-gradient(-60deg, currentColor 0 2px, transparent 2px 5px); mask-image: linear-gradient(90deg, #000, transparent); }
.hero-bolt h2 { margin-top: 14px; font-size: clamp(29px, 3.45vw, 54px); line-height: 1.2; letter-spacing: -.035em; font-weight: 900; transform: skew(-6deg); }
.hero-bolt h2 span { color: var(--v-pop); }
.hero-bolt :is(h2, p, .group-links) { width: 55%; }
.hero-bolt .group-links a { color: white; border-color: #ffffff70; background: #ffffff10; box-shadow: none; font-weight: 650; }
.hero-bolt .group-links a:hover { background: #ffffff25; }
.illustration { position: absolute; inset: 0 0 0 auto; width: 55%; z-index: -1; pointer-events: none; }
.illustration svg { position: absolute; width: 100%; height: 100%; }
.rabbit { position: absolute; height: 159%; width: auto; top: 5%; left: 55%; transform: translateX(-50%) rotate(5deg); filter: drop-shadow(2px 9px 9px #0c072638); }
.coin { position: absolute; width: 9%; left: 23%; top: 10%; transform: rotate(-35deg); }
.coin.large { left: 83%; top: 54%; width: 12%; transform: rotate(31deg); }
@media (prefers-reduced-motion: no-preference) {
  .rabbit, .coin { transition: translate .35s ease-out; }
  .club-hero:hover .rabbit { translate: 0 -5px; }
  .club-hero:hover .coin { translate: 0 6px; }
}
@media (max-width: 820px) {
  .group-links { font-size: 13px; gap: 5px 14px; margin-top: 14px; }
  .group-links a { padding: 8px 12px; font-size: 13px; }
  .hero-bolt :is(h2, p, .group-links) { width: 63%; }
  .hero-bolt p { width: 55%; text-wrap: balance; }
  .illustration { width: 47%; right: -2%; }
  .rabbit { height: 155%; max-width: 90%; object-fit: contain; object-position: top; top: 6%; }
  .coin:not(.large) { display: none; }
}
@media (max-width: 590px) {
  .hero-bolt h2 { font-size: clamp(22px, 5.9vw, 31px); margin-top: 10px; }
  .hero-bolt h2 span { display: block; }
  .hero-bolt p { display: none; }
  .illustration { width: 57%; right: -6%; }
  .rabbit { height: min(65vw, 135%); max-width: 103%; object-fit: contain; object-position: top; width: auto; bottom: auto; top: 18%; }
  .coin.large { left: 31%; top: 4%; width: 16%; }
  .club-mark { font-size: 10px; }
  .copy-group { gap: 5px; font-size: 12px; }
}
@media (max-width: 365px) {
  .club-hero.hero-bolt { padding: 19px 16px; }
  .hero-bolt .group-links { width: 100%; }
  .hero-bolt .group-links a { font-size: 12px; gap: 5px; padding: 9px; }
  .hero-bolt .group-links a svg:last-child, .club-mark::after { display: none; }
  .hero-bolt h2 { font-size: 20px; }
  .illustration { width: 51%; right: -4%; }
  .rabbit { top: 22%; }
  .copy-group { flex-basis: 100%; }
}
</style>
