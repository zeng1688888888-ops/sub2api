<template>
  <BoltProfileHero
    v-if="bolt" data-testid="profile-overview-hero"
    :user="user" :name="displayName" :email="maskEmail(email)" :initials="initials" @edit="panel = 'edit'"
  />
  <PixelHero v-else kind="profile" data-testid="profile-overview-hero">
    <div class="identity">
      <button type="button" class="avatar" :aria-label="t('profile.basicsTitle')" @click="panel = 'edit'">
        <img v-if="user?.avatar_url?.trim()" :src="user.avatar_url" alt="" />
        <img v-else class="pixel-icon" :src="art.profile" alt="" />
      </button>
      <div class="min-w-0">
        <div class="identity-name">
          <h2 class="truncate" :title="displayName">{{ displayName }}</h2>
          <span v-if="user">{{ t(user.role === 'admin' ? 'profile.administrator' : 'profile.user') }}</span>
        </div>
        <div v-if="user" class="identity-meta">
          <span v-if="email" class="truncate">{{ maskEmail(email) }}</span>
          <span>ID {{ user.id }}</span>
        </div>
        <button type="button" class="pixel-link" @click="panel = 'edit'">
          {{ t('profile.summary.edit') }} <Icon name="edit" size="sm" />
        </button>
      </div>
    </div>
  </PixelHero>

  <section class="card account-panel account-overview" data-testid="profile-basics-panel">
    <h3>
      <img v-if="bolt" src="@/assets/velora/bolt-profile-id.svg" alt="" />
      <img v-else class="pixel-icon" :src="art.profile" alt="" />
      {{ t(bolt ? 'profile.overviewTitle' : 'nav.profile') }}
    </h3>
    <dl>
      <div class="account-detail"><dt>{{ t('profile.username') }}</dt><dd>{{ user?.username || '—' }}</dd></div>
      <div class="account-detail">
        <dt>{{ t('profile.summary.status') }}</dt>
        <dd v-if="user" :class="[bolt ? 'bolt-status' : 'account-status', { active: user.status === 'active' }]">
          {{ t(user.status === 'active' ? 'profile.summary.active' : 'common.disabled') }}
        </dd>
        <dd v-else>—</dd>
      </div>
      <div class="account-detail" data-testid="profile-overview-metric-member-since">
        <dt>{{ t('profile.memberSince') }}</dt><dd>{{ formatDateOnly(user?.created_at) }}</dd>
      </div>
      <div class="account-detail" data-testid="profile-overview-metric-concurrency">
        <dt>{{ t('profile.concurrencyLimit') }}</dt><dd>{{ user?.concurrency ?? '—' }}</dd>
      </div>
      <div class="account-detail" data-testid="profile-overview-metric-balance">
        <dt>{{ t('profile.accountBalance') }}</dt>
        <dd><button type="button" :aria-label="t(balanceMasked ? 'velora.reveal' : 'velora.hide')" @click="balanceMasked = !balanceMasked">
          {{ balanceMasked ? '••••••' : user?.balance != null ? `$${user.balance.toFixed(2)}` : '—' }}
          <Icon :name="balanceMasked ? 'eyeOff' : 'eye'" size="xs" />
        </button></dd>
      </div>
    </dl>
    <div class="account-setting account-bindings" data-testid="profile-auth-bindings-panel">
      <Icon v-if="bolt" name="link" class="security-icon" aria-hidden="true" />
      <div>
        <strong>{{ t('profile.summary.bindings') }}</strong>
        <p>{{ t(emailBound ? 'profile.summary.emailBound' : 'profile.summary.emailUnbound') }}</p>
        <p v-for="hint in sourceHints" :key="hint.key">{{ hint.text }}</p>
      </div>
      <button type="button" :class="bolt ? 'account-action' : 'pixel-link'" @click="panel = 'bindings'">
        {{ t('profile.summary.manage') }} <Icon name="chevronRight" size="sm" />
      </button>
    </div>
  </section>

  <BaseDialog
    :show="panel !== null" :title="t(panel === 'bindings' ? 'profile.summary.bindings' : 'profile.basicsTitle')"
    :overlay-class="bolt ? 'bolt-profile-dialog' : undefined"
    :close-label="t('common.close')" width="wide" trap-focus @close="panel = null"
  >
    <div v-if="panel === 'edit'" class="grid gap-5 md:grid-cols-2" :class="bolt ? 'bolt-editors' : 'pixel-editors'">
      <ProfileAvatarCard :user="user" :fallback-image="bolt ? undefined : art.profile" :fallback-initials="initials" embedded />
      <ProfileEditForm :initial-username="user?.username || ''" embedded />
    </div>
    <slot v-else-if="panel === 'bindings'" />
    <section v-if="sourceHints.length" class="mt-5 border-t pt-4 text-sm dark:border-dark-700">
      <h4 class="font-semibold">{{ t('profile.linkedProfileSources') }}</h4>
      <p>{{ t('profile.linkedProfileSourcesDescription') }}</p>
      <p v-for="hint in sourceHints" :key="hint.key">{{ hint.text }}</p>
    </section>
  </BaseDialog>
</template>

<script setup lang="ts">
import { computed, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import BaseDialog from '@/components/common/BaseDialog.vue'
import { Icon } from '@/components/icons'
import { balanceMasked, skin } from '@/composables/appearance'
import { formatDateOnly } from '@/utils/format'
import type { User } from '@/types'
import PixelHero from '../drift/PixelHero.vue'
import BoltProfileHero from './BoltProfileHero.vue'
import { art } from '../drift/pixelArt'
import ProfileAvatarCard from './ProfileAvatarCard.vue'
import ProfileEditForm from './ProfileEditForm.vue'
import { maskEmail } from './maskEmail'

const props = defineProps<{
  user: User | null
  email: string
  emailBound: boolean
  sourceHints: { key: string; text: string }[]
}>()
const { t } = useI18n()
const bolt = computed(() => skin.value === 'bolt')
const panel = ref<'edit' | 'bindings' | null>(null)
const displayName = computed(() => props.user?.username?.trim() || maskEmail(props.email) || t('profile.user'))
const initials = computed(() => Array.from(displayName.value).slice(0, 2).join('').toUpperCase())
</script>

<style scoped>
.identity, .identity-name, .identity-meta { display: flex; align-items: center; gap: 12px; }
.identity { gap: clamp(10px, 1.4vw, 21px); }
.avatar {
  flex: none; width: clamp(62px, 5.6vw, 84px); aspect-ratio: 1; display: grid; place-items: center;
  overflow: hidden; background: var(--px-aura); border-radius: 17%; border: 1px solid var(--v-pop);
  box-shadow: 0 3px color-mix(in srgb, var(--v-pop) 55%, var(--v-line)), inset 0 2px var(--px-gloss);
}
.avatar:hover { transform: translateY(-2px); }
.avatar img { width: 100%; height: 100%; object-fit: cover; }
.avatar .pixel-icon { width: 74%; height: 74%; object-fit: contain; }
.pixel-editors > div { padding: 16px; background: var(--px-wash); border: 1px solid var(--px-rule); border-radius: 11px; }
.pixel-editors :deep(.h-16) { background: var(--px-aura); box-shadow: 0 2px var(--px-rim); }
.identity-name span { flex: none; color: var(--v-focus); background: var(--v-soft); padding: 3px 8px; border-radius: 6px; font-size: 13px; font-weight: 700; }
.identity-meta { gap: 6px; margin: 8px 0; color: var(--px-muted); font-size: 13px; }
.identity-meta span:last-child { flex: none; }
.identity-meta span + span::before { content: '·'; margin-right: 6px; }
.account-status { display: flex; align-items: center; gap: 6px; padding: 2px 8px; border-radius: 6px; font-size: 13px; background: var(--px-wash); }
.account-status::before { content: ''; width: 7px; height: 7px; background: currentColor; border-radius: 2px; }
.account-status.active { background: #d9f8ef; color: #09765e; }
.dark .account-status.active { background: #133d40; color: #8cedcf; }
@media (max-width: 560px) {
  .avatar { width: 43px; }
  .identity-name { gap: 6px; flex-wrap: wrap; }
  .identity-name span { font-size: 11px; padding: 1px 5px; }
  .identity-meta { flex-wrap: wrap; font-size: 12px; gap: 2px 6px; }
}
</style>
