<template>
  <AppLayout>
    <div
      data-testid="profile-shell"
      :class="themed ? (pixel ? 'pixel-profile' : 'bolt-profile') : 'mx-auto max-w-[950px] space-y-6'"
    >
      <ProfileInfoCard
        :user="user"
        :linuxdo-enabled="linuxdoOAuthEnabled"
        :dingtalk-enabled="dingtalkOAuthEnabled"
        :oidc-enabled="oidcOAuthEnabled"
        :oidc-provider-name="oidcOAuthProviderName"
        :wechat-enabled="wechatOAuthEnabled"
        :wechat-open-enabled="wechatOAuthOpenEnabled"
        :wechat-mp-enabled="wechatOAuthMPEnabled"
      />

      <section v-if="themed" class="card account-panel account-security">
        <h3>
          <img v-if="pixel" class="pixel-icon" :src="art.keys" alt="" />
          <img v-else src="@/assets/velora/bolt-shield.svg" alt="" />
          {{ t('profile.summary.security') }}
        </h3>
        <div class="account-setting">
          <Icon v-if="!pixel" name="lock" class="security-icon" aria-hidden="true" />
          <div>
            <strong>{{ t('profile.summary.password') }}</strong>
            <p>{{ t('profile.passwordHint') }}</p>
          </div>
          <button type="button" :class="actionClass" @click="passwordOpen = true">{{ t('profile.changePassword') }}</button>
        </div>
        <ProfileTotpCard compact :action-class="actionClass">
          <Icon v-if="!pixel" name="shield" class="security-icon" aria-hidden="true" />
        </ProfileTotpCard>
        <ProfilePasskeyCard compact :action-class="actionClass" :enabled="passkeyEnabled">
          <Icon v-if="!pixel" name="key" class="security-icon" aria-hidden="true" />
        </ProfilePasskeyCard>
        <BaseDialog
          :show="passwordOpen" :title="t('profile.summary.password')" :close-label="t('common.close')"
          :overlay-class="pixel ? undefined : 'bolt-profile-dialog'"
          trap-focus @close="passwordOpen = false"
        >
          <ProfilePasswordForm embedded @saved="passwordOpen = false" />
        </BaseDialog>
      </section>

      <div
        v-if="!themed && contactInfo"
        class="card border-primary-200 bg-primary-50 p-6 dark:bg-primary-900/20"
      >
        <div class="flex items-center gap-4">
          <div class="rounded-xl bg-primary-100 p-3 text-primary-600">
            <Icon name="chat" size="lg" />
          </div>
          <div>
            <h3 class="font-semibold text-primary-800 dark:text-primary-200">
              {{ t('common.contactSupport') }}
            </h3>
            <p class="text-sm font-medium">{{ contactInfo }}</p>
          </div>
        </div>
      </div>

      <ProfilePasswordForm v-if="!themed" />

      <ProfileBalanceNotifyCard
        v-if="user && balanceLowNotifyEnabled"
        :compact="themed"
        :action-class="pixel ? 'pixel-link' : 'account-action'"
        :enabled="user.balance_notify_enabled ?? true"
        :threshold="user.balance_notify_threshold"
        :percentage="themed && user.balance_notify_threshold_type === 'percentage' && (user.total_recharged ?? 0) > 0"
        :extra-emails="user.balance_notify_extra_emails ?? []"
        :system-default-threshold="systemDefaultThreshold"
        :user-email="user.email"
      >
        <template v-if="skin === 'bolt'" #icon><img src="@/assets/velora/bolt-coin.svg" alt="" /></template>
      </ProfileBalanceNotifyCard>

      <aside v-if="themed && (contact.links.length || contact.text)" class="card account-panel account-contact">
        <h3>
          <img v-if="pixel" class="pixel-icon" :src="art.robot" alt="" />
          <img v-else src="@/assets/velora/bolt-redeem-support.svg" alt="" />
          {{ t('velora.contact') }}
        </h3>
        <a v-for="link in contact.links" :key="link.href" class="account-detail" :href="link.href">
          <span>{{ link.group ? t('velora.qqGroup') : 'QQ' }}</span>
          <b>{{ link.number }} <Icon name="chevronRight" size="xs" /></b>
        </a>
        <p v-if="contact.text" class="whitespace-pre-wrap">{{ contact.text }}</p>
      </aside>

      <template v-if="!themed">
        <ProfileTotpCard />
        <ProfilePasskeyCard :enabled="passkeyEnabled" />
      </template>
    </div>
  </AppLayout>
</template>

<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { Icon } from '@/components/icons'
import { skin } from '@/composables/appearance'
import BaseDialog from '@/components/common/BaseDialog.vue'
import { parseSiteContact } from '@/utils/siteContact'
import { isMobileDevice } from '@/utils/device'
import { art } from '@/components/user/drift/pixelArt'
import AppLayout from '@/components/layout/AppLayout.vue'
import ProfileBalanceNotifyCard from '@/components/user/profile/ProfileBalanceNotifyCard.vue'
import ProfileInfoCard from '@/components/user/profile/ProfileInfoCard.vue'
import ProfilePasswordForm from '@/components/user/profile/ProfilePasswordForm.vue'
import ProfileTotpCard from '@/components/user/profile/ProfileTotpCard.vue'
import ProfilePasskeyCard from '@/components/user/profile/ProfilePasskeyCard.vue'
import '@/components/user/profile/boltProfile.css'
import { isWeChatWebOAuthEnabled } from '@/api/auth'
import { useAppStore } from '@/stores/app'
import { useAuthStore } from '@/stores/auth'

const { t } = useI18n()
const appStore = useAppStore()
const authStore = useAuthStore()
const user = computed(() => authStore.user)

const contactInfo = ref('')
const pixel = computed(() => skin.value === 'drift')
const themed = computed(() => skin.value !== 'classic')
const actionClass = computed(() => pixel.value ? 'pixel-button' : 'account-action')
const contact = computed(() => parseSiteContact(contactInfo.value, isMobileDevice()))
const passwordOpen = ref(false)
watch(skin, () => { passwordOpen.value = false })
const balanceLowNotifyEnabled = ref(false)
const systemDefaultThreshold = ref(0)
const linuxdoOAuthEnabled = ref(false)
const dingtalkOAuthEnabled = ref(false)
const wechatOAuthEnabled = ref(false)
const wechatOAuthOpenEnabled = ref<boolean | undefined>(undefined)
const wechatOAuthMPEnabled = ref<boolean | undefined>(undefined)
const oidcOAuthEnabled = ref(false)
const oidcOAuthProviderName = ref('OIDC')
const passkeyEnabled = ref(false)

onMounted(async () => {
  const profileRefresh = authStore.refreshUser().catch((error) => {
    console.error('Failed to refresh profile:', error)
  })

  const settingsLoad = appStore.fetchPublicSettings()
    .then((settings) => {
      if (!settings) {
        return
      }
      contactInfo.value = settings.contact_info?.trim() ?? ''
      balanceLowNotifyEnabled.value = settings.balance_low_notify_enabled ?? false
      systemDefaultThreshold.value = settings.balance_low_notify_threshold ?? 0
      linuxdoOAuthEnabled.value = settings.linuxdo_oauth_enabled ?? false
      dingtalkOAuthEnabled.value = settings.dingtalk_oauth_enabled ?? false
      wechatOAuthEnabled.value = isWeChatWebOAuthEnabled(settings)
      wechatOAuthOpenEnabled.value = typeof settings.wechat_oauth_open_enabled === 'boolean'
        ? settings.wechat_oauth_open_enabled
        : undefined
      wechatOAuthMPEnabled.value = typeof settings.wechat_oauth_mp_enabled === 'boolean'
        ? settings.wechat_oauth_mp_enabled
        : undefined
      oidcOAuthEnabled.value = settings.oidc_oauth_enabled ?? false
      oidcOAuthProviderName.value = settings.oidc_oauth_provider_name || 'OIDC'
      passkeyEnabled.value = settings.passkey_enabled === true
    })
    .catch((error) => {
      console.error('Failed to load settings:', error)
    })

  await Promise.all([profileRefresh, settingsLoad])
})
</script>

<style scoped>
.account-security :deep(.security-heading + p) { text-wrap: balance; }
.account-security :deep(.security-heading) {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 5px 12px;
}
.account-security :deep(.security-heading > span) {
  padding: 2px 8px;
  border-radius: 6px;
  font-size: 12px;
  color: var(--profile-muted, var(--px-muted));
  background: color-mix(in srgb, var(--v-ink) 6%, var(--v-panel));
}
.account-security :deep(.security-heading > .is-active) {
  background: color-mix(in srgb, #10b981 14%, var(--v-panel));
  color: color-mix(in srgb, #10b981 48%, var(--v-ink));
}
</style>
