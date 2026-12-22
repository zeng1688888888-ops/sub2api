<template>
  <button ref="robot" type="button" class="robot" :class="{ banner }" :aria-label="t('velora.robot')">
    <span class="floatbot">
      <span class="sprite">
        <img draggable="false" src="@/assets/velora/visor.png" alt="" />
        <i class="pupil first"></i>
        <i class="pupil second"></i>
        <i class="blush"></i>
        <i class="antenna"></i>
      </span>
    </span>
    <span class="bubble" aria-live="polite"></span>
  </button>
</template>

<script setup lang="ts">
import { onBeforeUnmount, onMounted, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import { robotMotion } from './motions'
import './motion.css'

const props = defineProps<{ banner?: boolean }>()
const { t } = useI18n()
const robot = ref<HTMLButtonElement>()
const controller = new AbortController()

onMounted(() => {
  if (robot.value) robotMotion(robot.value, controller.signal, t, props.banner)
})
onBeforeUnmount(() => controller.abort())
</script>

<style scoped>
.robot {
  position: absolute;
  z-index: 2;
  display: block;
  aspect-ratio: 83 / 98;
  container-type: inline-size;
  padding: 0;
  border: 0;
  background: transparent;
  cursor: pointer;
  touch-action: manipulation;
  user-select: none;
  filter: drop-shadow(0 8px #2e1d4e24) drop-shadow(0 10px 15px #4b277a32);
  transition: filter 0.3s;
  isolation: isolate;
}
.robot.banner {
  filter: drop-shadow(0 4px #39285938) drop-shadow(0 0 12px #fff6ce5e);
}
.robot:hover,
.robot:focus-visible {
  filter: drop-shadow(0 0 16px #fffcce88);
}
.robot:focus-visible {
  outline: 3px solid #7657dc;
  outline-offset: 3px;
  border-radius: 8px;
}
.robot.happy {
  z-index: 3;
}
.floatbot,
.sprite,
.sprite img {
  position: absolute;
  display: block;
  inset: 0;
  width: 100%;
  height: 100%;
  pointer-events: none;
  image-rendering: pixelated;
}
.floatbot {
  height: auto;
  aspect-ratio: 83 / 98;
  margin-block: auto;
  animation: sp-float 3.55s ease-in-out infinite;
}
.pupil {
  position: absolute;
  left: 19.28%;
  top: 29.59%;
  width: 6.02%;
  height: 10.2%;
  background: linear-gradient(#67fff7 0 10%, #e0ffff 10% 30%, #67fff7 30%);
  clip-path: polygon(
    20% 0,
    80% 0,
    80% 10%,
    100% 10%,
    100% 90%,
    80% 90%,
    80% 100%,
    20% 100%,
    20% 90%,
    0 90%,
    0 10%,
    20% 10%
  );
  translate: calc(var(--ex, 0) * 48%) calc(var(--ey, 0) * 18%);
  transition: translate 0.15s;
  animation: sp-blink 4.55s linear infinite;
}
.second {
  left: 40.96%;
}
.blush {
  position: absolute;
  left: 16.8%;
  top: 40.8%;
  height: 1%;
  width: 7.23%;
  background: #ffa7bd;
  box-shadow: 21.68cqw 0 #ffa7bd;
}
.antenna {
  position: absolute;
  top: 3.3%;
  left: 57%;
  border-radius: 100%;
  width: 5%;
  height: 4.3%;
  box-shadow: 0 0 13px 5px #fc6447;
  animation: sp-led 1.8s steps(4) infinite;
}
.robot.happy .pupil {
  animation: none;
  clip-path: polygon(
    0 70%,
    0 36%,
    20% 36%,
    20% 17%,
    80% 17%,
    80% 36%,
    100% 36%,
    100% 70%,
    74% 70%,
    74% 44%,
    26% 44%,
    26% 70%
  );
  background: #83fffa;
  translate: 0 0;
  scale: 1.35 1;
}
.robot .sprite:after {
  content: '';
  position: absolute;
  left: 30.12%;
  top: 37.75%;
  width: 7.2%;
  height: 2.04%;
  background: #93f4ff;
  clip-path: polygon(
    0 0,
    17% 0,
    17% 50%,
    83% 50%,
    83% 0,
    100% 0,
    100% 50%,
    83% 50%,
    83% 100%,
    17% 100%,
    17% 50%,
    0 50%
  );
}
.bubble {
  display: none;
  position: absolute;
  pointer-events: none;
  white-space: nowrap;
  left: 90%;
  bottom: 121%;
  translate: -50% 0;
  background: #fffcec;
  border: 3px solid #332454;
  color: #352656;
  padding: 7px 16px;
  box-shadow: 0 4px #352656;
  font: 740 clamp(16px, 1.45vw, 23px)/1.4 monospace;
  border-radius: 5px;
}
.bubble::after {
  content: '';
  position: absolute;
  left: 22%;
  top: 100%;
  width: 11px;
  height: 11px;
  border: solid #332454;
  border-width: 0 3px 3px 0;
  transform: translateY(-4px) rotate(45deg);
  background: inherit;
}
.happy .bubble {
  display: block;
}
@media (max-width: 760px) {
  .bubble {
    font-size: 16px;
    left: 0;
    bottom: 96%;
    translate: -79% 0;
  }
  .bubble::after {
    left: 77%;
  }
}
/* The console banner clips its scenery, so keep the speech bubble inside it. */
.banner .bubble {
  left: auto;
  right: calc(100% + 14px);
  top: 4%;
  bottom: auto;
  translate: none;
  padding: 5px 12px;
  border-width: 2px;
  box-shadow: 0 3px #352656;
  font-size: clamp(13px, 1.1vw, 17px);
  transform-origin: right center;
}
.banner .bubble::after {
  left: 100%;
  top: 50%;
  width: 9px;
  height: 9px;
  border-width: 0 2px 2px 0;
  transform: translate(-3px, -50%) rotate(-45deg);
}
@media (max-width: 700px) {
  .banner .bubble {
    right: 0;
    top: auto;
    bottom: calc(100% + 12px);
    font-size: 12px;
    padding: 2px 7px;
    box-shadow: 0 2px #352656;
    transform-origin: 65% bottom;
  }
  .banner .bubble::after {
    left: 60%;
    top: 100%;
    transform: translateY(-3px) rotate(45deg);
  }
}
@media (prefers-reduced-motion: reduce) {
  .robot,
  .robot * {
    animation: none;
    transition: none;
  }
}
</style>
