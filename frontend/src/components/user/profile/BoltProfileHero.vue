<template>
  <section class="bolt-profile-hero">
    <div class="identity">
      <button type="button" class="avatar" :aria-label="t('profile.basicsTitle')" @click="emit('edit')">
        <img v-if="user?.avatar_url?.trim()" :src="user.avatar_url" alt="" />
        <span v-else>{{ initials }}</span>
        <svg viewBox="0 0 24 24" aria-hidden="true">
          <path d="M9 4h6l2 3h3q2 0 2 2v9q0 2-2 2H4q-2 0-2-2V9q0-2 2-2h3Z" />
          <circle cx="12" cy="13" r="4" />
        </svg>
      </button>
      <div class="identity-name">
        <h2 class="truncate" :title="name">{{ name }}</h2>
        <span v-if="user">{{ t(user.role === 'admin' ? 'profile.administrator' : 'profile.user') }}</span>
      </div>
      <div v-if="user" class="identity-meta">
        <span v-if="email" class="truncate">{{ email }}</span>
        <span>ID {{ user.id }}</span>
      </div>
      <button type="button" class="edit-profile" @click="emit('edit')">
        <Icon name="edit" size="sm" :stroke-width="2" />{{ t('profile.summary.edit') }}
      </button>
    </div>
    <div class="track" aria-hidden="true" />
    <BoltArt banner />
    <div class="ticket-stub" aria-hidden="true"><Icon name="bolt" /><i /></div>
  </section>
</template>

<script setup lang="ts">
import { useI18n } from 'vue-i18n'
import { Icon } from '@/components/icons'
import BoltArt from '@/components/velora/BoltArt.vue'
import type { User } from '@/types'

defineProps<{ user: User | null; name: string; email: string; initials: string }>()
const emit = defineEmits<{ edit: [] }>()
const { t } = useI18n()
</script>

<style scoped>
.bolt-profile-hero {
  --center: 73%;
  --height: clamp(184px, 14.2vw, 216px);
  container-type: inline-size;
  position: relative;
  isolation: isolate;
  overflow: hidden;
  display: flex;
  align-items: center;
  min-height: var(--height);
  color: #fff;
  border: var(--v-edge) solid var(--v-line);
  border-radius: 18px;
  background:
    radial-gradient(ellipse 32% 156% at 74% 119%, #b489ff, #7852c4 35%, #4b377d66 70%, transparent),
    radial-gradient(ellipse 44% 110% at 94% -12%, #65518399, transparent),
    radial-gradient(ellipse 30% 140% at 3% -40%, #504e5b, transparent),
    linear-gradient(111deg, #24232a, #14131a 39%, #242032 72%, #1d192a);
  box-shadow: inset 0 1px 0 #ffffff36, inset 0 -2px 5px #0a081529, var(--v-shadow);
}
.bolt-profile-hero::before, .bolt-profile-hero::after {
  content: ''; position: absolute; inset: 0; z-index: -2; pointer-events: none;
}
.bolt-profile-hero::before {
  background: url('@/assets/velora/bolt-grain.png') 0 0 / 104px;
  mix-blend-mode: screen;
  opacity: .095;
}
.bolt-profile-hero::after {
  background: radial-gradient(#fffaff99 .85px, transparent 1.3px) 0 0 / 10px 10px;
  mask-image: radial-gradient(ellipse 34% 142% at var(--center) 60%, black 11%, transparent 97%);
}
.track, .bolt-art {
  position: absolute;
  top: 0;
  left: var(--center);
  transform: translateX(-50%);
}
.track {
  z-index: -1;
  width: min(68%, calc(var(--height) * 3.65));
  height: 100%;
  background: url('@/assets/velora/bolt-profile-track.svg') center / 100% 100% no-repeat;
  pointer-events: none;
}
.bolt-profile-hero .bolt-art { width: min(40%, calc(var(--height) * 1.62)); top: 2%; }
.ticket-stub {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  position: absolute;
  inset: 0 0 0 auto;
  width: 7.3%;
  gap: 10px;
  background: #100f197d;
  border-left: 1px dashed #ffffff73;
}
.ticket-stub::before, .ticket-stub::after {
  content: ''; position: absolute; width: 18px; height: 18px; left: -10px; border-radius: 50%;
  background: var(--v-paper); box-shadow: 0 0 0 1.5px var(--v-line);
}
.ticket-stub::before { top: -10px; }
.ticket-stub::after { bottom: -10px; }
.ticket-stub svg { fill: var(--v-pop); color: var(--v-pop); }
.ticket-stub i {
  width: 39%; height: 54%; color: #fffafaaf;
  background: repeating-linear-gradient(transparent 0 2px, currentColor 2px 4px, transparent 4px 7px, currentColor 7px 8px, transparent 8px 10px, currentColor 10px 14px, transparent 14px 16px, currentColor 16px 17px, transparent 17px 19px, currentColor 19px 20px);
}
.identity {
  position: relative;
  z-index: 1;
  display: grid;
  grid-template-columns: auto minmax(0,1fr);
  align-items: center;
  width: 51%;
  padding: 20px 0 20px clamp(24px, 3.3cqw, 50px);
  gap: 6px clamp(18px, 2.2cqw, 34px);
}
.avatar {
  display: grid;
  grid-row: 1 / 4;
  place-items: center;
  width: clamp(74px, 7.6cqw, 110px);
  aspect-ratio: 1;
  position: relative;
  border-radius: 25%;
  border: 2px solid #141319;
  outline: 2px solid #fffdf6;
  color: #1d1923;
  background: linear-gradient(145deg, #ecff8e, var(--v-pop) 53%, #bbec19);
  box-shadow: inset 0 3px #ffffff83, inset 0 -4px #6c8f1744, 1px 6px 0 #0c0a14, 1px 12px 22px #0004;
  transform: rotate(-5deg);
  transition: transform .2s;
}
.avatar:hover { transform: rotate(0) translateY(-2px); }
.avatar span { font-size: clamp(26px, 3.3cqw, 46px); font-weight: 900; letter-spacing: -.05em; line-height: 1; }
.avatar img { width: 100%; height: 100%; border-radius: inherit; object-fit: cover; position: absolute; }
.avatar svg {
  position: absolute;
  width: 36%;
  right: -9%;
  bottom: -5%;
  padding: 6%;
  background: #d1b4ff;
  border: 1.5px solid #19161f;
  border-radius: 38%;
  box-shadow: 0 2px #141219;
  transform: rotate(11deg);
  fill: none; stroke: currentColor; stroke-width: 2;
}
.identity-name, .identity-meta, .edit-profile { display: flex; align-items: center; gap: 12px; }
.identity-name h2 { font-size: clamp(27px, 2.8cqw, 40px); font-weight: 800; letter-spacing: -.03em; line-height: 1.26; }
.identity-name span {
  flex: none; border-radius: 6px; padding: 2px 9px;
  color: #25163f; background: #d7baff; font-size: 12px; font-weight: 700;
}
.identity-meta { font-size: 14px; color: #e0dee8; gap: 10px; }
.identity-meta span:last-child { flex: none; font: 13px/1.2 var(--mono); letter-spacing: .03em; }
.identity-meta span + span { padding-left: 10px; border-left: 1px solid #fff5; }
.edit-profile {
  width: fit-content;
  margin-top: 9px;
  padding: 8px 17px;
  border-radius: 9px;
  background: var(--v-pop);
  color: #1a171f;
  font-size: 14px;
  font-weight: 730;
  gap: 7px;
  box-shadow: inset 0 2px 1px #ffffff91, inset 0 -2px #90af1e59, 1px 3px 0 #09080f;
  transition: transform .16s, background .16s;
}
.edit-profile:hover { transform: translateY(-2px); background: #e5ff77; }
.edit-profile:active { transform: translateY(1px); }
.bolt-profile-hero :deep(button:focus-visible) { outline: 3px solid #fff; outline-offset: 4px; }
@container (max-width: 740px) {
  .ticket-stub { display: none; }
  .identity { width: 59%; }
  .track, .bolt-profile-hero .bolt-art { left: 79%; }
  .bolt-profile-hero .bolt-art { width: min(44%, 285px); }
}
@container (max-width: 560px) {
  .identity { width: 62%; gap: 14px 12px; padding: 20px 0 20px 18px; }
  .avatar { grid-row: auto; width: 46px; border-width: 1px; }
  .avatar span { font-size: 18px; }
  .avatar svg { width: 42%; }
  .identity-name { display: block; min-width: 0; }
  .identity-name h2 { font-size: 21px; }
  .identity-name span { font-size: 11px; padding: 1px 6px; }
  .identity-meta, .edit-profile { grid-column: 1/-1; }
  .identity-meta { font-size: 12px; gap: 6px; }
  .identity-meta span:last-child { font-size: 11px; }
  .identity-meta span + span { padding-left: 6px; }
  .edit-profile { margin: 0; font-size: 13px; padding: 8px 12px; }
  .track {
    width: 100%; left: 84%; background-size: auto 85%;
    mask-image: linear-gradient(90deg, transparent 19%, black 35%);
  }
  .bolt-profile-hero .bolt-art {
    width: min(48%, 206px); top: 50%; left: 80.5%; transform: translate(-50%, -50%);
  }
}
@container (max-width: 335px) {
  .identity { gap: 10px; }
  .identity-meta { flex-direction: column; align-items: flex-start; }
  .identity-meta span { max-width: 100%; }
  .identity-meta span + span { padding-left: 0; border-left: none; }
}
@media (prefers-reduced-motion: reduce) {
  .avatar, .edit-profile { transition: none; }
}
</style>
