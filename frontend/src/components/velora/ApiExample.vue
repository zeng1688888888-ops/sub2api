<template>
  <figure class="terminal-container">
    <figcaption>
      <span class="window-lights" aria-hidden="true"><i></i><i></i><i></i></span>
      {{ t('velora.sample') }}
    </figcaption>
    <img class="sticker" :src="skin === 'bolt' ? bunny : robot" alt="" loading="lazy" />
    <div :key="iteration" class="example">
      <code><b>$</b> curl <span>-X POST</span> <em>/v1/messages</em></code>
      <code># Routing to upstream...</code>
      <code><strong>200 OK</strong> <span>{ "content": <em>"Hello!"</em> }</span></code>
      <code aria-hidden="true"><b>$</b> <i></i></code>
    </div>
    <button type="button" class="replay" @click="iteration++">
      <Icon name="refresh" size="sm" :stroke-width="2" aria-hidden="true" />
      {{ t('velora.replay') }}
    </button>
  </figure>
</template>

<script setup lang="ts">
import { ref } from 'vue'
import { useI18n } from 'vue-i18n'
import Icon from '@/components/icons/Icon.vue'
import { skin } from '@/composables/appearance'
import bunny from '@/assets/velora/bolt-sticker.svg'
import robot from '@/assets/velora/drift.svg'

const { t } = useI18n()
const iteration = ref(0)
</script>

<style scoped>
.terminal-container {
  --prompt: #d7ff32;
  --chrome: #c7adff;
  position: relative;
  isolation: isolate;
  margin: 0 2% 0 0;
  color: #fffef5;
  background: #1b1923;
  border: 3px solid var(--outline);
  border-radius: 18px;
  box-shadow: 7px 8px var(--chrome), 7px 8px 0 3px var(--outline);
  font-size: clamp(15px, 1.28vw, 21px);
}
figcaption {
  position: relative;
  background: var(--chrome);
  color: var(--outline);
  padding: 0.77em 0;
  border-radius: 14px 14px 0 0;
  border-bottom: 3px solid var(--outline);
  text-align: center;
  font-size: 0.88em;
  font-weight: 850;
}
.window-lights {
  position: absolute;
  top: 50%;
  left: 1.35em;
  transform: translateY(-50%);
  display: flex;
  gap: 0.45em;
}
.window-lights i {
  width: 0.88em;
  aspect-ratio: 1;
  border: 2px solid;
  border-radius: 50%;
  background: #ff90b2;
}
.window-lights i:nth-child(2) { background: #ffe25b; }
.window-lights i:last-child { background: var(--prompt); }
.sticker {
  position: absolute;
  width: min(27%, 168px);
  top: 0;
  right: -4%;
  transform: translateY(-46%) rotate(12deg);
  filter: drop-shadow(3px 4px var(--outline));
  pointer-events: none;
}
.example {
  display: grid;
  gap: 0.96em;
  padding: 1.65em 1.9em 1.42em;
}
code {
  font: 600 1em/1.4 var(--mono);
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 0.58em;
}
code b { color: var(--prompt); }
code span { color: #cdb3ff; }
code em { color: #ffe478; font-style: normal; }
code:nth-child(2) { color: #b4afc7; }
code strong {
  background: var(--prompt);
  color: #181720;
  font-size: 0.88em;
  padding: 0.14em 0.48em;
  border-radius: 4px;
}
code i { width: 0.56em; height: 1.05em; background: var(--prompt); }
.replay {
  position: absolute;
  bottom: 1.35em;
  right: 1.6em;
  padding: 0.45em 0.7em;
  display: flex;
  align-items: center;
  gap: 0.5em;
  color: #d2cbe4;
  border: 1px solid #756f88;
  border-radius: var(--v-radius);
  font-size: max(13px, 0.75em);
  font-weight: 650;
}
.replay:is(:hover, :focus-visible) {
  color: #17161a;
  background: var(--prompt);
  border-color: transparent;
}
[data-skin='drift'] .terminal-container {
  --prompt: #7bffe7;
  --chrome: #c6b8ff;
  border-radius: 6px;
  box-shadow: 0 6px #826bcb, 0 6px 0 3px var(--outline), 0 18px 36px #2112422b;
  background: repeating-linear-gradient(transparent 0 3px, #cdbdff06 3px 4px),
    radial-gradient(ellipse at 80% 15%, #3c3264, transparent 72%), #201d3d;
}
[data-skin='drift'] .terminal-container figcaption { border-radius: 3px 3px 0 0; box-shadow: inset 0 3px #ffffff70, inset 0 -3px #30145329; }
[data-skin='drift'] .window-lights i { border-radius: 0; }
[data-skin='drift'] .sticker {
  width: min(20%, 112px);
  transform: translateY(-60%);
  image-rendering: pixelated;
  filter: drop-shadow(0 4px #fef6ff);
}
@media (prefers-reduced-motion: no-preference) {
  code { animation: reveal 0.32s both; }
  code:nth-child(2) { animation-delay: 0.46s; }
  code:nth-child(3) { animation-delay: 1.05s; }
  code:last-child { animation-delay: 1.44s; }
  code i { animation: blink 1.2s steps(1) infinite; }
  .sticker { transition: rotate 0.25s; }
  figure:hover .sticker { rotate: -8deg; }
}
@keyframes reveal {
  from { opacity: 0; translate: 0 5px; }
}
@keyframes blink {
  60% { opacity: 0; }
}
@media (prefers-reduced-motion: reduce) {
  .replay { display: none; }
}
@media (max-width: 980px) {
  .example { padding-inline: 1.28em; }
  .replay { right: 1em; }
}
@media (max-width: 540px) {
  .terminal-container {
    font-size: clamp(12px, 3.65vw, 16px);
    box-shadow: 4px 5px var(--chrome), 4px 5px 0 2px var(--outline);
  }
  figcaption { font-size: 13px; }
  .window-lights { left: 1em; gap: 4px; }
  .replay { bottom: 0.82em; }
}
</style>
