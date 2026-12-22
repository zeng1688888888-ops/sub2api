<template>
  <div class="horizon" aria-hidden="true">
    <div class="world">
      <div class="viewlayer heaven">
        <img class="lightland" src="@/assets/velora/sky.webp" alt="" /><img
          class="darkland"
          src="@/assets/velora/stars.webp"
          alt=""
        />
      </div>
      <div class="viewlayer extension">
        <img class="lightland" src="@/assets/velora/extsky.webp" alt="" /><img
          class="darkland"
          src="@/assets/velora/extstars.webp"
          alt=""
        />
      </div>
      <i
        v-for="i in 24"
        :key="i"
        class="glint"
        :style="{
          left: ((3 + i * 17.73) % 98) + '%',
          top: ((i * 31.68 + 4) % 57) + '%',
          '--n': (i % 6) * 0.34 + 's',
        }"
      ></i>
      <div class="viewlayer clouds">
        <img class="lightland" src="@/assets/velora/cloud.webp" alt="" /><img
          class="darkland"
          src="@/assets/velora/ncloud.webp"
          alt=""
        />
      </div>
      <div class="viewlayer town">
        <img class="lightland" src="@/assets/velora/city.webp" alt="" /><img
          class="darkland"
          src="@/assets/velora/ncity.webp"
          alt=""
        />
      </div>
      <i
        v-for="i in 12"
        :key="'wave' + i"
        class="ripple"
        :style="{
          left: ((i * 7.91) % 36) + 30 + '%',
          bottom: ((i * 3.67) % 12) + 14 + '%',
          '--n': i * 0.53 + 's',
        }"
      ></i>
      <div class="viewlayer trees">
        <img class="lightland" src="@/assets/velora/hill.webp" alt="" /><img
          class="darkland"
          src="@/assets/velora/nhill.webp"
          alt=""
        />
      </div>
    </div>
    <i
      v-for="i in 17"
      :key="'petal' + i"
      class="petal"
      :style="{
        '--l': ((i * 17.3) % 99) + 15 + '%',
        '--t': 7 + (i % 6) + 's',
        '--d': -i * 0.86 + 's',
        '--s': 3 + (i % 4) + 'px',
      }"
    ></i>
  </div>
  <PixelRobot />
</template>
<script setup lang="ts">
import PixelRobot from './PixelRobot.vue'
</script>
<style scoped>
.horizon {
  position: absolute;
  inset: 0;
  --mx: 0;
  --my: 0;
  background: #352962;
  overflow: hidden;
  pointer-events: none;
  user-select: none;
}
.world,
.viewlayer,
.viewlayer img {
  position: absolute;
  inset: 0;
  width: 100%;
  height: 100%;
  image-rendering: pixelated;
}
.horizon::after {
  content: '';
  position: absolute;
  inset: 0;
  background: radial-gradient(ellipse at 55% 54%, #ffefd826, transparent 44%),
    linear-gradient(to bottom, #3410771a, transparent 23% 74%, #30175429);
}
.dark .horizon::after {
  background: radial-gradient(ellipse at 50% 42%, #858cf421, transparent 54%),
    linear-gradient(0deg, #17113955, transparent 40%);
}
.viewlayer img {
  display: block;
}
.viewlayer {
  transition: translate 0.55s ease-out;
}
.viewlayer .darkland {
  transition: opacity 0.91s;
  opacity: 0;
}
.viewlayer .lightland {
  opacity: 1;
  transition: opacity 0.05s 0.86s;
}
.heaven .lightland,
.extension .lightland {
  transition: none;
}
.viewlayer.extension {
  display: none;
}
.clouds {
  inset: -1.8%;
  width: 103.6%;
  height: 103.6%;
  translate: calc(var(--mx) * -7px) calc(var(--my) * -3px);
  animation: sp-cloud 29s ease-in-out infinite alternate;
}
.town {
  inset: 0 -1%;
  width: 102%;
  translate: calc(var(--mx) * 5px) calc(var(--my) * 1px);
}
.trees {
  inset: -1.2% -1.6%;
  width: 103.2%;
  height: 102.4%;
  translate: calc(var(--mx) * 14px) calc(var(--my) * 6px);
}
.glint,
.ripple,
.petal {
  position: absolute;
  background: #fff;
  pointer-events: none;
}
.glint {
  width: 3px;
  height: 13px;
  animation: sp-glint 3.5s linear var(--n) infinite;
}
.glint:after {
  content: '';
  background: inherit;
  width: 11px;
  height: 3px;
  position: absolute;
  left: -4px;
  top: 5px;
}
.ripple {
  width: 24px;
  height: 2px;
  animation: sp-surf 5.3s ease-in-out var(--n) infinite both;
}
.petal {
  width: calc(var(--s) * 1.55);
  height: var(--s);
  left: var(--l);
  top: -11px;
  background: #ff86ad;
  box-shadow: -2px 2px #ffd9de;
  animation: sp-fall var(--t) linear var(--d) infinite;
}
.petal:nth-child(3n) {
  background: #fff5e9;
  box-shadow: 3px 2px #ff8eb9;
}
.robot {
  left: 65.9%;
  top: 42.12%;
  width: min(14.82%, 28vh);
}
.dark .world .darkland {
  opacity: 1;
}
.dark .world .viewlayer:not(.heaven, .extension) .lightland {
  opacity: 0;
}
.dark .horizon .petal {
  background: #d996ff;
  box-shadow: -3px 2px #88c7ff;
}
@media (min-width: 761px) and (max-aspect-ratio: 4/3) {
  .world {
    width: max(100%, 134svh);
    inset-inline: 50% auto;
    transform: translateX(-50%);
  }
  .robot { top: 49%; width: 18%; left: 68%; }
}
@media (max-width: 760px) {
  .world {
    width: 1008px;
    height: 80.5%;
    top: auto;
    bottom: 0;
    left: calc(50% - 607px);
  }
  .viewlayer.extension {
    display: block;
    height: 67%;
    top: -24.24%;
  }
  .robot {
    left: calc(50% + 10px);
    width: min(39vw, 172px);
    top: 54%;
  }
}
</style>
