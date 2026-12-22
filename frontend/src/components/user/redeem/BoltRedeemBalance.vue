<template>
  <div class="balance-banner">
    <div class="foil" aria-hidden="true" />
    <div class="art" aria-hidden="true">
      <svg class="orbit" viewBox="0 0 300 245" fill="none">
        <path d="M38 209Q-13 203 35 139C85 74 232-6 279 33Q299 53 259 113" stroke="#ede8ff" stroke-width="1.2" stroke-dasharray="4 5" opacity=".62" />
        <path d="M17 176c-6 29 34 19 67 10Q207 154 272 89" stroke="#e6ff85" stroke-width="1.9" opacity=".76" />
      </svg>
      <img class="coin first" :src="coin" alt="" />
      <img class="coin second" :src="coin" alt="" />
      <i v-for="n in 4" :key="n" :class="`star star-${n}`" />
      <div class="mascot">
        <img src="@/assets/velora/rabbit.webp" alt="" draggable="false" />
        <i class="star glint" />
      </div>
      <img class="coin third" :src="coin" alt="" />
    </div>
    <div class="details">
      <div class="caption flex items-center">
        <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
          <path d="M20 10V7.4Q20 6 18 6H5C2.2 6 2.4 3 5 3h11M3 4.5v14A2.5 2.5 0 0 0 5.5 21h12q2.5 0 2.5-2.5V16M22 10.5h-5a2.8 2.8 0 0 0 0 5.6h5zM17.5 13.25h.1" />
        </svg>
        {{ t('redeem.currentBalance') }}
        <button
          type="button"
          class="eye grid place-items-center"
          :aria-label="t(balanceMasked ? 'velora.reveal' : 'velora.hide')"
          @click="balanceMasked = !balanceMasked"
        >
          <Icon :name="balanceMasked ? 'eyeOff' : 'eye'" :stroke-width="2" aria-hidden="true" />
        </button>
      </div>
      <div class="amount" :style="{ '--digits': amount.length }"><span>$</span>{{ amount }}</div>
      <div class="concurrency flex items-center">
        <Icon name="bolt" class="shrink-0 fill-current" aria-hidden="true" />
        <span>{{ t('redeem.concurrencyLimit') }} <strong>{{ concurrency }}</strong> {{ t('redeem.requests') }}</span>
      </div>
      <div class="signature" aria-hidden="true"><b>velora</b></div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { computed } from 'vue'
import { useI18n } from 'vue-i18n'
import { balanceMasked } from '@/composables/appearance'
import Icon from '@/components/icons/Icon.vue'
import coin from '@/assets/velora/bolt-redeem-coin.svg'

const props = defineProps<{ balance: number; concurrency: number }>()
const { t } = useI18n()
const amount = computed(() => balanceMasked.value ? '••••••' : props.balance.toFixed(2))
</script>

<style scoped>
.balance-banner {
  container-type: inline-size;
  position: relative;
  isolation: isolate;
  display: flex;
  overflow: hidden;
  color: white;
  border-radius: 16px 0 0 16px;
  background:
    radial-gradient(ellipse 48% 84% at 85% 88%, #aa79ff 0%, #7146c3 34%, transparent 100%),
    radial-gradient(ellipse 44% 60% at 78% 31%, #594888, transparent 88%),
    radial-gradient(ellipse 93% 95% at 5% -25%, #43434b, transparent 88%),
    linear-gradient(120deg, #19191f 4%, #111016 51%, #211b32);
  box-shadow: inset 1px 1px 0 #ffffff26, inset 0 -2px 4px #0804142e;
}
.balance-banner::before, .balance-banner::after {
  content: '';
  position: absolute;
  inset: 0;
  pointer-events: none;
}
.balance-banner::before {
  background: radial-gradient(#f7efffa6 .87px, transparent 1.24px) 0 0 / 10px 10px;
  mask-image: linear-gradient(112deg, #0003, transparent 24%, #0001 32%, #000b 56%, #000 87%, #0006);
}
.balance-banner::after {
  z-index: -1;
  opacity: .2;
  mix-blend-mode: soft-light;
  background-image: url('@/assets/velora/bolt-grain.png');
}
.foil {
  position: absolute;
  inset: 0;
  background: url('@/assets/velora/bolt-ticket-foil.svg') center / 100% 100% no-repeat;
  pointer-events: none;
}
.details {
  position: relative;
  display: flex;
  flex-direction: column;
  align-items: flex-start;
  padding: clamp(20px, 7.5cqw, 42px) 0 clamp(18px, 6cqw, 34px) clamp(18px, 8.5cqw, 48px);
}
.caption {
  font-size: clamp(13px, 3.1cqw, 17px);
  font-weight: 600;
  gap: clamp(5px, 1.5cqw, 8px);
  color: #f6f3fd;
}
.caption > svg, .concurrency svg { width: 1.15em; height: 1.15em; color: var(--v-pop); }
.eye { width: 2em; height: 2em; margin: -.25em 0 -.25em -.18em; color: #c2becc; }
.eye svg { width: 1.14em; height: 1.14em; }
.eye:hover { color: var(--v-pop); }
.amount {
  display: flex;
  align-items: baseline;
  gap: .09em;
  margin: .24em 0 .38em;
  /* Keep the entire amount on the clear side of the illustration. */
  font: 700 min(11.3cqw, 64px, calc(70cqw / var(--digits))) / 1 Arial, sans-serif;
  letter-spacing: -.04em;
  text-shadow: 0 2px 0 #b5b0c755, 0 5px 14px #07031555;
}
.amount span { font-size: .72em; color: var(--v-pop); text-shadow: 0 0 22px #bcff3930; }
.concurrency {
  gap: 7px;
  max-width: 41cqw;
  padding: 7px 12px 7px 10px;
  font-size: clamp(12px, 2.55cqw, 14px);
  line-height: 1.25;
  color: #eeecf3;
  background: linear-gradient(115deg, #ffffff21, #ffffff09 88%), #221f2ba6;
  border: 1px solid #ffffff2b;
  box-shadow: inset 0 1px #ffffff16, 0 3px 9px #05030c35;
  border-radius: 10px;
}
.concurrency svg { filter: drop-shadow(0 0 5px #daff4266); }
.concurrency strong { font-size: 1.18em; margin-inline: .2em; color: var(--v-pop); }
.signature {
  display: flex;
  align-items: center;
  gap: 10px;
  color: #ecebf7e0;
  padding-top: 16px;
  margin-top: auto;
}
.signature b {
  font: italic 1000 clamp(17px, 4cqw, 22px) / 1.05 Arial, sans-serif;
  transform: skew(-3deg);
  letter-spacing: -.075em;
  -webkit-text-stroke: .3px currentColor;
}
.signature::after {
  content: '';
  height: 14px;
  width: 15cqw;
  opacity: .69;
  background: repeating-linear-gradient(to right, currentColor 0 1px, transparent 1px 3px, currentColor 3px 5px, transparent 5px 7px, currentColor 7px 8px, transparent 8px 10px, currentColor 10px 14px, transparent 14px 16px, currentColor 16px 17px, transparent 17px 19px, currentColor 19px 22px, transparent 22px 25px);
}
.art { position: absolute; inset: 0 0 0 43%; pointer-events: none; }
.art > *, .star { position: absolute; }
.orbit { width: 116%; height: 105%; max-width: none; right: 1%; top: -2%; }
.mascot {
  width: 95%;
  top: 8%;
  right: -5%;
  transform-origin: 50% 80%;
  transform: rotate(5deg);
  filter: drop-shadow(0 -1px 1px #e7d1ff80) drop-shadow(-5px 12px 11px #13072688);
}
.mascot img { width: 100%; filter: contrast(1.055) saturate(1.06); }
.coin { filter: drop-shadow(0 4px 4px #190a215e) drop-shadow(0 0 8px #ffb2222b); }
.first { width: 15%; top: 8%; left: 9%; transform: rotate(-27deg) skewY(-6deg); }
.second { width: 11%; right: 6%; top: 29%; transform: rotate(29deg); }
.third { width: 22%; bottom: 4%; left: 0; transform: rotate(16deg) skewX(-8deg); }
.star {
  aspect-ratio: 1;
  background: currentColor;
  clip-path: polygon(50% 0, 62% 37%, 100% 50%, 62% 62%, 50% 100%, 37% 62%, 0 50%, 37% 37%);
}
.star-1 { top: 34%; left: 23%; width: 6%; color: var(--v-pop); }
.star-2 { top: 15%; right: 11%; width: 7%; }
.star-3 { bottom: 29%; left: -3%; width: 6%; color: #eadfff; }
.star-4 { top: 7%; left: 35%; width: 3%; }
.glint { width: 8%; top: 28%; left: 54%; }
@media (hover: hover) and (prefers-reduced-motion: no-preference) {
  .mascot, .coin, .glint { transition: transform .38s ease, translate .38s ease; }
  .balance-banner:hover .mascot { transform: translateY(-3px) rotate(2deg); }
  .balance-banner:hover .first { translate: -2px -4px; }
  .balance-banner:hover .third { translate: 3px -5px; }
  .balance-banner:hover .glint { transform: rotate(90deg) scale(1.2); }
}
@container redeem (width < 760px) {
  .details { padding-left: 18px; }
  .mascot { top: 16%; }
}
@container redeem (width < 660px) {
  .balance-banner { border-radius: 16px 16px 0 0; }
  .art { left: auto; width: min(57%, 290px); }
  .details { padding: clamp(15px, 6cqw, 30px) 0 clamp(15px, 5cqw, 21px) clamp(15px, 6cqw, 28px); }
  .amount { font-size: min(11cqw, 53px, calc(70cqw / var(--digits))); margin-bottom: .32em; }
  .signature { padding-top: 8px; }
  .mascot { top: 9%; width: min(94%, 247px); right: -4%; }
  .third { bottom: 6%; width: 21%; }
  .star-3 { left: 6%; }
}
@container (width < 430px) {
  .concurrency { padding: 5px 7px; gap: 4px; max-width: 45cqw; }
  .concurrency strong { margin-inline: 0; }
}
@container (width < 350px) {
  .caption { font-size: 12px; gap: 4px; }
  .first { left: 21%; width: 13%; }
  .mascot { right: -7%; }
  .concurrency { font-size: 11px; }
}
</style>
