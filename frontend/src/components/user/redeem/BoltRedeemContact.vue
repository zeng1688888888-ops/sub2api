<template>
  <aside v-if="contact.links.length || contact.text" class="card redeem-contact" aria-labelledby="redeem-contact-title">
    <h3 id="redeem-contact-title">
      <img src="@/assets/velora/bolt-redeem-support.svg" alt="" />
      <span>{{ t('redeem.supportTitle') }}</span>
    </h3>
    <div class="contact-options">
      <a v-for="link in contact.links" :key="link.href" :href="link.href" class="contact-link">
        <svg v-if="link.group" class="contact-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" aria-hidden="true">
          <circle cx="9" cy="7.4" r="3.6" />
          <path d="M1.8 20v-1a6 5.4 0 0 1 6-5.4h2.4a6 5.4 0 0 1 6 5.4v1M16 4a3.6 3.6 0 0 1 0 7m1.8 2.8a5 5 0 0 1 4.4 5V20" />
        </svg>
        <svg v-else class="contact-icon" viewBox="0 0 24 24" fill="currentColor" aria-hidden="true">
          <path d="M12 1.2C7.4 1.2 5 4.7 5 9.3c-.5.5-.9 1.4-.8 2.1C2.6 13.5 1 18 2.4 18.8c.6.3 1.7-.7 2.7-2 .6 1.3 1.3 2.2 2.3 2.9-2.9.6-3.6 1.5-2.5 2.2 1.4.9 5.3.9 7.1.2 1.8.7 5.7.7 7.1-.2 1.1-.7.4-1.6-2.5-2.2 1-.7 1.7-1.6 2.3-2.9 1 1.3 2.1 2.3 2.7 2 1.4-.8-.2-5.3-1.8-7.4.1-.7-.3-1.6-.8-2.1 0-4.6-2.4-8.1-7-8.1Z" />
        </svg>
        <span>{{ t(link.group ? 'velora.qqGroup' : 'redeem.qqSupport') }}</span>
        <strong>{{ link.number }}</strong>
        <svg class="arrow" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
          <path d="M5 19 19 5M6 5h13v13" />
        </svg>
      </a>
      <p v-if="contact.text">{{ contact.text }}</p>
    </div>
  </aside>
</template>

<script setup lang="ts">
import { computed } from 'vue'
import { useI18n } from 'vue-i18n'
import { isMobileDevice } from '@/utils/device'
import { parseSiteContact } from '@/utils/siteContact'

const props = defineProps<{ contactInfo: string }>()
const { t } = useI18n()
const contact = computed(() => parseSiteContact(props.contactInfo, isMobileDevice()))
</script>

<style scoped>
.redeem-contact, h3, .contact-options, .contact-link {
  display: flex;
  align-items: center;
}
.card.redeem-contact {
  position: relative;
  isolation: isolate;
  justify-content: space-between;
  gap: 12px;
  padding: clamp(11px, 1.45cqw, 17px) clamp(14px, 2.35cqw, 30px);
  color: var(--v-ink);
  border-radius: calc(var(--v-radius) - 3px);
  background: linear-gradient(112deg, var(--tint), color-mix(in srgb, var(--v-panel) 61%, var(--tint)) 52%, var(--tint));
}
.redeem-contact::before {
  content: '';
  position: absolute;
  inset: 0;
  z-index: -1;
  border-radius: inherit;
  background: radial-gradient(color-mix(in srgb, var(--v-focus) 20%, transparent) .93px, transparent 1px) 0 0 / 7px 7px;
  mask-image: linear-gradient(112deg, #000, transparent 16%, transparent 35%, #0006 48%, transparent 63%, transparent 90%, #000);
}
h3 {
  flex: none;
  gap: clamp(7px, 1.2cqw, 16px);
  font-size: clamp(16px, 1.95cqw, 22px);
  font-weight: 800;
  line-height: 1.35;
}
h3 img { width: clamp(45px, 5.65cqw, 65px); }
h3 span { position: relative; }
h3 span::after {
  content: '';
  position: absolute;
  z-index: -1;
  inset: auto 11% .08em 0;
  height: .35em;
  background: var(--v-pop);
  transform: rotate(-2deg);
  clip-path: polygon(0 24%, 100% 0, 97% 71%, 25% 98%, 3% 81%);
}
.dark h3 span::after { opacity: .3; }
.contact-options {
  flex-wrap: wrap;
  justify-content: flex-end;
  min-width: 0;
  gap: clamp(10px, 1.3cqw, 16px);
}
.contact-options p {
  overflow-wrap: anywhere;
  white-space: pre-line;
  font-size: clamp(13px, 1.45cqw, 16px);
  font-weight: 600;
}
.contact-link {
  gap: clamp(6px, .78cqw, 9px);
  min-height: clamp(40px, 4.9cqw, 52px);
  padding: 0 clamp(9px, 1.55cqw, 21px);
  border-radius: 11px;
  border: var(--v-edge) solid var(--v-line);
  box-shadow: 1px 2px var(--shadow);
  background: var(--v-panel);
  white-space: nowrap;
  color: var(--v-ink);
  font-size: clamp(12.5px, 1.45cqw, 16px);
  font-weight: 650;
  line-height: 1.25;
}
.contact-icon { width: 1.38em; height: 1.38em; color: var(--v-focus); }
.contact-link strong { font: 700 1.1em/1.2 'Segoe UI', Arial, sans-serif; font-variant-numeric: tabular-nums; color: var(--v-focus); }
.arrow { width: 1em; height: 1em; margin-left: .35em; }
.contact-link:focus-visible { outline: 3px solid var(--v-focus); outline-offset: 3px; }
.contact-link:hover { background: color-mix(in srgb, var(--v-panel) 94%, var(--v-focus)); box-shadow: 2px 3px var(--shadow); }
.contact-link:active { box-shadow: none; }
@media (prefers-reduced-motion: no-preference) {
  .contact-link, .arrow { transition: transform .15s, background .15s, box-shadow .15s; }
  .contact-link:hover { transform: translateY(-1px); }
  .contact-link:hover .arrow { transform: translate(1px, -1px); }
  .contact-link:active { transform: translate(1px, 2px); }
}
@container redeem (width < 660px) {
  .card.redeem-contact { flex-direction: column; gap: 10px; padding: 9px 12px 13px; }
  h3 { font-size: 15px; }
  h3 img { width: 36px; }
  .contact-options { justify-content: center; gap: 8px; width: 100%; }
  .contact-link {
    display: grid;
    grid-template-columns: auto auto auto;
    justify-content: center;
    flex: 1 1 115px;
    min-width: max-content;
    min-height: 48px;
    padding: 6px 4px;
    gap: 2px 6px;
    font-size: 12px;
  }
  .contact-link strong { grid-area: 2 / 2; font-size: 13.5px; }
  .contact-icon { grid-area: 1 / 1 / 3; }
  .arrow { grid-area: 1 / 3 / 3; margin: 0; }
}
@container redeem (width < 345px) {
  .arrow { display: none; }
  .contact-link { grid-template-columns: auto auto; }
}
</style>
