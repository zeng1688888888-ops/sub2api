<template>
  <div class="home-details">
    <section class="gateway" aria-labelledby="gateway-title">
      <div class="intro">
        <div class="gateway-heading">
          <h2 id="gateway-title">
            {{ t('velora.switchModels') }}
            <span>
              {{ t('velora.keepKey') }}
              <svg aria-hidden="true" viewBox="0 0 328 23" preserveAspectRatio="none">
                <path d="M4 16Q138-7 319 7c12 1 9 6 0 6Q207 8 69 22l65-10Q46 17 7 22q-12 0-3-6Z" />
              </svg>
            </span>
          </h2>
          <svg class="sketch" viewBox="0 0 216 104" aria-hidden="true" fill="none">
            <path
              d="M7 69C51 16 107 31 94 58 79 89 45 60 92 32 134 7 176 24 204 56m-5-32 9 37-39-4"
              stroke="currentColor"
              stroke-width="4.5"
              stroke-linecap="round"
              stroke-linejoin="round"
            />
            <path fill="var(--highlight)" d="m138 63 5 13 13 4-13 4-5 13-4-13-13-4 13-4ZM40 3l3 8 8 3-8 3-3 8-3-8-8-3 8-3Z" />
          </svg>
        </div>
        <p>{{ t('home.heroDescription') }}</p>
        <ul class="benefits">
          <li v-for="item in features" :key="item.tag">
            <Icon name="check" size="sm" :stroke-width="3.2" aria-hidden="true" />
            {{ t(item.tag) }}
          </li>
        </ul>
      </div>
      <ApiExample />
    </section>

    <div class="features">
      <article v-for="(item, index) in features" :key="item.title" :class="item.art">
        <div class="sticker-art" aria-hidden="true"></div>
        <span class="issue" aria-hidden="true">0{{ index + 1 }}</span>
        <h3>{{ t(item.title) }}</h3>
        <p>{{ t(item.description) }}</p>
      </article>
    </div>

    <section class="models" aria-labelledby="models-title">
      <div class="models-heading">
        <h2 id="models-title">{{ t('home.providers.title') }}</h2>
        <p>{{ t('home.providers.description') }}</p>
      </div>
      <ul class="model-list">
        <li v-for="provider in providers" :key="provider.platform" :class="provider.platform">
          <PlatformIcon :platform="provider.platform" size="lg" aria-hidden="true" />
          <div>
            <strong>{{ provider.platform === 'openai' ? 'GPT' : t(provider.label) }}</strong>
            <small>{{ t('home.providers.supported') }}</small>
          </div>
        </li>
        <li class="more-models">
          <Icon name="plus" size="lg" aria-hidden="true" />
          <div>
            <strong>{{ t('home.providers.more') }}</strong>
            <small>{{ t('home.providers.soon') }}</small>
          </div>
        </li>
      </ul>
    </section>

    <footer>
      <div class="signature">
        <img :src="logo" alt="" />
        <span>&copy; {{ currentYear }} {{ siteName }}. {{ t('home.footer.allRightsReserved') }}</span>
      </div>
      <a v-if="docUrl" :href="docUrl" target="_blank" rel="noopener noreferrer">
        {{ t('home.docs') }} <Icon name="arrowUp" size="sm" aria-hidden="true" />
      </a>
    </footer>
  </div>
</template>

<script setup lang="ts">
import { useI18n } from 'vue-i18n'
import Icon from '@/components/icons/Icon.vue'
import PlatformIcon from '@/components/common/PlatformIcon.vue'
import ApiExample from './ApiExample.vue'
import { features, providers } from './homeContent'

defineProps<{ siteName: string; logo: string; docUrl: string }>()
const { t } = useI18n()
const currentYear = new Date().getFullYear()
</script>

<style scoped>
.home-details {
  --outline: #17151c;
  --detail-accent: #7243c6;
  --detail-text: #494452;
  --highlight: #c8a8ff;
  --rule: color-mix(in srgb, var(--v-ink) 24%, transparent);
  --dots: radial-gradient(currentColor 22%, transparent 30%) 0 0 / 9px 9px;
  --space: clamp(46px, 5.2vw, 88px);
  width: min(87.4%, 1450px);
  margin-inline: auto;
}
.dark .home-details {
  --detail-accent: var(--v-pop);
  --detail-text: #e4e0f3;
  --highlight: #ad8aff;
}
.gateway {
  position: relative;
  isolation: isolate;
  display: grid;
  grid-template-columns: 44% 49%;
  align-items: center;
  justify-content: space-between;
  padding-block: clamp(74px, 6.5vw, 112px) var(--space);
}
.gateway::before {
  content: '';
  position: absolute;
  z-index: -1;
  inset: 0 -5% 0 40%;
  opacity: 0.29;
  background: var(--dots);
  mask-image: radial-gradient(ellipse 50% 51%, #000 40%, transparent);
}
.gateway-heading {
  display: flex;
  align-items: center;
  gap: 5%;
  margin-right: -7%;
}
.sketch {
  min-width: 0;
  flex: 1;
  max-width: 33%;
  margin-top: 0.65em;
}
.intro h2 {
  font-size: clamp(38px, 4vw, 68px);
  font-weight: 950;
  letter-spacing: -0.055em;
  line-height: 1.21;
}
.intro h2 span {
  display: block;
  position: relative;
  width: fit-content;
  color: var(--detail-accent);
}
.intro h2 svg {
  position: absolute;
  width: 92%;
  left: -1%;
  bottom: -0.25em;
  height: 0.31em;
  fill: var(--highlight);
}
.intro p {
  max-width: 28em;
  font-size: clamp(15px, 1.23vw, 20px);
  margin-top: 1.9em;
  line-height: 1.74;
  color: var(--detail-text);
}
.intro p, .features p {
  font-weight: 500;
  white-space: pre-line;
  text-wrap: balance;
}
.benefits, .benefits li {
  display: flex;
  align-items: center;
}
.benefits {
  flex-wrap: wrap;
  margin-top: 1.35em;
  gap: 0.7em 1.65em;
  font-size: clamp(14px, 1.04vw, 17px);
  font-weight: 700;
}
.benefits li { gap: 0.5em; }
.benefits svg {
  width: 1.23em;
  height: 1.23em;
  color: var(--outline);
  background: var(--v-pop);
  border-radius: 50%;
  box-shadow: 0 0 0 1.5px var(--outline);
  padding: 1px;
}
.features {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: clamp(18px, 2vw, 34px);
}
.features article {
  position: relative;
  isolation: isolate;
  border: 3px solid;
  border-radius: 18px;
  padding: clamp(20px, 2vw, 32px);
  box-shadow: 5px 6px var(--outline);
  color: var(--outline);
}
.key { background-color: #c5a9ff; }
.shield { background-color: #d7ff50; }
.coin { background-color: #ffb9ce; }
.sticker-art {
  position: absolute;
  top: 5%;
  right: 3%;
  width: 32%;
  max-width: 156px;
  aspect-ratio: 150/120;
  background: center/contain no-repeat;
  z-index: -1;
}
.sticker-art::before {
  content: '';
  position: absolute;
  inset: -10% -10% -12% -18%;
  z-index: -1;
  opacity: 0.26;
  background: var(--dots);
  background-size: 6px 6px;
  mask-image: radial-gradient(ellipse, transparent 36%, black 45%, transparent 72%);
}
.key .sticker-art { background-image: url('@/assets/velora/bolt-key.svg'); }
.shield .sticker-art { background-image: url('@/assets/velora/bolt-shield.svg'); }
.coin .sticker-art { background-image: url('@/assets/velora/bolt-coin.svg'); }
.issue {
  display: flex;
  align-items: center;
  gap: 0.58em;
  font: italic 1000 clamp(19px, 1.5vw, 26px)/1 'Arial Black', Arial, sans-serif;
  letter-spacing: -0.06em;
}
.issue::after {
  content: '';
  width: 1.48em;
  height: 0.55em;
  transform: skew(-23deg);
  background: linear-gradient(90deg, currentColor 19%, transparent 19% 40%, currentColor 40% 60%, transparent 60% 81%, currentColor 81%);
}
.features h3 {
  margin-block: 0.84em 0.42em;
  font-size: clamp(22px, 1.91vw, 32px);
  font-weight: 900;
  letter-spacing: -0.045em;
  line-height: 1.25;
  max-width: 70%;
}
.features p {
  font-size: clamp(14px, 1.05vw, 17px);
  line-height: 1.72;
}
.models { margin-block: var(--space); }
.models-heading {
  display: flex;
  align-items: center;
  gap: 1.5em;
}
.models-heading h2 {
  font-size: clamp(22px, 2vw, 34px);
  font-weight: 900;
  letter-spacing: -0.04em;
}
.models-heading p {
  color: var(--detail-text);
  font-size: clamp(14px, 1.07vw, 18px);
}
.models-heading::before {
  content: '';
  flex: 1;
  order: 1;
  border-top: 2px solid var(--rule);
}
.models-heading::after {
  content: '';
  order: 2;
  width: 5em;
  height: 1em;
  font-size: clamp(16px, 1.35vw, 20px);
  background: conic-gradient(currentColor 25%, transparent 0 50%, currentColor 0 75%, transparent 0) 0 0 / 1em 1em;
}
.model-list {
  display: flex;
  justify-content: space-between;
  margin-top: clamp(24px, 2.5vw, 42px);
}
.model-list li {
  display: flex;
  justify-content: center;
  align-items: center;
  gap: clamp(10px, 1.15vw, 20px);
  flex: 1;
}
.model-list li + li { border-left: 1.5px solid var(--rule); }
.model-list svg {
  width: clamp(32px, 2.85vw, 48px);
  height: auto;
  color: var(--detail-accent);
}
.anthropic svg { color: #d1582f; }
.gemini svg { color: #4f67d3; }
.antigravity svg { color: #975ac2; }
.dark .anthropic svg { color: #ff956f; }
.dark .gemini svg { color: #8ac7ff; }
.dark .antigravity svg { color: #c8a7ff; }
.model-list strong {
  display: block;
  font: 800 clamp(17px, 1.52vw, 25px)/1.35 Arial, sans-serif;
  letter-spacing: -0.04em;
}
.model-list small {
  display: block;
  margin-top: 0.22em;
  font-size: clamp(13px, 0.95vw, 16px);
  color: var(--detail-text);
}
.more-models svg {
  color: var(--detail-text);
  border: 2px dashed var(--rule);
  border-radius: 50%;
  padding: 5px;
}
footer, .signature, footer a {
  display: flex;
  align-items: center;
}
footer {
  border-top: 2px solid var(--rule);
  gap: 1.6em;
  padding-block: 2em;
  font-size: clamp(14px, 1vw, 16px);
}
.signature {
  gap: 0.9em;
  margin-right: auto;
  overflow-wrap: anywhere;
  color: var(--detail-text);
}
.signature img {
  width: 2.25em;
  height: 2.25em;
  object-fit: contain;
  background: var(--v-pop);
  border-radius: 7px;
  transform: rotate(-8deg);
}
footer a { font-weight: 750; gap: 0.3em; }
footer a:hover { color: var(--detail-accent); }
footer a svg { transform: rotate(45deg); }

[data-skin='drift'] .home-details {
  --outline: #352653;
  --detail-accent: #6f43bd;
  --highlight: #ff93ad;
  --detail-text: #544977;
}
.dark[data-skin='drift'] .home-details {
  --detail-accent: #ffdc70;
  --detail-text: #e0dbff;
}
[data-skin='drift'] .intro h2 { text-shadow: 0 4px var(--v-soft); }
[data-skin='drift'] .intro h2 svg,
[data-skin='drift'] .sketch { display: none; }
[data-skin='drift'] .intro h2 span::after {
  content: '';
  position: absolute;
  left: 0;
  bottom: -0.18em;
  width: 90%;
  height: 0.13em;
  background: repeating-linear-gradient(90deg, var(--highlight) 0 0.27em, transparent 0.27em 0.35em);
}
[data-skin='drift'] .gateway::before {
  background: linear-gradient(90deg, var(--rule) 1px, transparent 1px),
    linear-gradient(var(--rule) 1px, transparent 1px);
  background-size: 24px 24px;
}
[data-skin='drift'] .benefits svg { border-radius: 2px; }
[data-skin='drift'] .features article {
  border-radius: 11px;
  box-shadow: inset 0 -6px #49307b26, inset 0 4px #fffc, 0 5px var(--outline), 0 16px 28px -8px #37206e30;
  background: linear-gradient(135deg, #ffffff54, transparent 75%), var(--tile);
}
[data-skin='drift'] .features article::before {
  content: '';
  position: absolute;
  inset: 0;
  z-index: -2;
  border-radius: inherit;
  background: conic-gradient(from 90deg, var(--outline) 25%, transparent 0) 0 0 / 10px 10px;
  mask-image: radial-gradient(ellipse at right top, #0003, transparent 55%);
}
[data-skin='drift'] .key { --tile: #d3c3ff; }
[data-skin='drift'] .shield { --tile: #9ee9e7; }
[data-skin='drift'] .coin { --tile: #ffc7db; }
[data-skin='drift'] .model-list {
  background: color-mix(in srgb, var(--v-panel) 83%, transparent);
  border: 1px solid var(--v-line);
  border-radius: 12px;
  padding: clamp(16px, 2.2vw, 30px) 0;
  box-shadow: inset 0 2px #ffffff1c, 0 3px var(--v-line), 0 8px 16px #30206009;
}
@media (max-width: 740px) {
  [data-skin='drift'] .model-list { padding: 20px 4%; column-gap: 8px; }
  [data-skin='drift'] .model-list li { min-width: 0; gap: 6px; overflow-wrap: anywhere; }
  [data-skin='drift'] .model-list strong { font-size: clamp(13px, 3.8vw, 16px); }
}
[data-skin='drift'] .issue { font: 900 1.3rem/1 var(--mono); }
[data-skin='drift'] .issue::after { transform: none; }
[data-skin='drift'] .sticker-art {
  width: 29%;
  background: url('@/assets/velora/drift-items.png') left / 300% 100%;
  image-rendering: pixelated;
}
[data-skin='drift'] .shield .sticker-art { background-position: center; }
[data-skin='drift'] .coin .sticker-art { background-position: right; }
[data-skin='drift'] .sticker-art::before { content: none; }
[data-skin='drift'] .signature img { transform: none; }

@media (hover: hover) and (prefers-reduced-motion: no-preference) {
  .sticker-art { transition: transform 0.24s ease; }
  .features article:hover .sticker-art { transform: translateY(-4px) rotate(6deg); }
  [data-skin='drift'] .features article:hover .sticker-art { transform: translateY(-6px); }
}
@media (max-width: 1120px) {
  .home-details { width: 90%; }
  .gateway { grid-template-columns: 45% 50%; }
  .benefits { column-gap: 1em; }
  .features h3 { font-size: 22px; }
  .features p { font-size: 14px; white-space: normal; }
}
@media (max-width: 880px) {
  .gateway { grid-template-columns: 44% 53%; }
  .gateway-heading { margin-right: 0; }
  .intro h2 { font-size: 4.2vw; }
  .intro p { font-size: 14px; }
  .benefits { font-size: 13px; }
  .features { gap: 14px; }
  .features article { padding: 16px; }
  .features h3 { max-width: none; margin-top: 1.24em; font-size: 20px; }
  .sticker-art { width: 29%; }
  .model-list li { gap: 7px; }
  .model-list strong { font-size: 16px; }
  .model-list svg { width: 26px; }
}
@media (max-width: 740px) {
  .home-details { width: min(88%, 510px); }
  .gateway { grid-template-columns: 100%; gap: 68px; padding-top: 46px; }
  .gateway::before { inset: 44% -5% 0; }
  .intro { text-align: center; }
  .gateway-heading { display: block; }
  .sketch { display: none; }
  .intro h2 { font-size: clamp(32px, 9.3vw, 47px); }
  .intro h2 span { margin-inline: auto; }
  .intro p { margin: 1.85em auto 0; }
  .benefits { justify-content: center; font-size: clamp(12px, 3.28vw, 15px); }
  .benefits li { gap: 0.36em; }
  .features { grid-template-columns: 1fr; gap: 20px; }
  .features article { padding: 19px 22px 22px; }
  .features h3 { font-size: clamp(20px, 5.9vw, 23px); margin-top: 0.7em; max-width: 72%; }
  .features p { white-space: pre-line; }
  .sticker-art { width: 29%; max-width: 108px; }
  .models-heading { flex-wrap: wrap; gap: 0.45em 1em; }
  .models-heading::before { display: none; }
  .models-heading::after { margin-left: auto; }
  .models-heading p { width: 100%; order: 3; }
  .model-list { display: grid; grid-template-columns: repeat(2, 1fr); gap: 20px 16px; }
  .model-list li { justify-content: start; gap: 0.8em; }
  .model-list li + li { border: none; }
  .model-list svg { width: 31px; }
  .model-list .more-models { grid-column: 1 / -1; justify-content: center; }
  .more-models div { display: flex; align-items: baseline; gap: 0.7em; }
  footer { flex-wrap: wrap; justify-content: center; gap: 1.2em; font-size: 13px; }
  .signature { width: 100%; justify-content: center; }
}
@media (max-width: 370px) {
  .models-heading::after { width: 2em; }
  .benefits { column-gap: 0.65em; }
  .features article { padding-inline: 16px; }
  .model-list { column-gap: 8px; }
  .model-list li { gap: 6px; }
  .model-list svg { width: 26px; }
}
</style>
