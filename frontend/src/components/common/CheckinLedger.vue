<template>
  <div v-if="entries.length" class="ledger">
    <table>
      <thead>
        <tr>
          <th>{{ t('checkin.date') }}</th>
          <th v-if="admin">{{ t('checkin.user') }}</th>
          <th>{{ t('checkin.source') }}</th>
          <th>{{ t('checkin.streak') }}</th>
          <th class="money">{{ t('checkin.base') }}</th>
          <th class="money">{{ t('checkin.bonus') }}</th>
          <th class="money">{{ t('checkin.amount') }}</th>
        </tr>
      </thead>
      <tbody>
        <tr v-for="entry in entries" :key="`${entry.date}-${entry.user_id ?? ''}`">
          <td>{{ entry.date }}</td>
          <td v-if="admin" class="account">
            <div>
              <span v-if="entry.username" class="account-name" :title="entry.username">{{ entry.username }}</span>
              <span class="account-id" :title="t('checkin.userID')">#{{ entry.user_id }}</span>
            </div>
            <span v-if="entry.email" class="account-email" :title="entry.email">{{ entry.email }}</span>
          </td>
          <td>{{ t(`checkin.${entry.source}`) }}</td>
          <td>{{ t('checkin.days', { count: entry.streak }) }}</td>
          <td class="money">{{ rewardAmount(entry.base_cents) }}</td>
          <td class="money">{{ entry.bonus_cents ? `+${rewardAmount(entry.bonus_cents)}` : '—' }}</td>
          <td class="money">
            <span v-if="entry.limited" :title="t('checkin.limited')" :aria-label="t('checkin.limited')">* </span>
            <strong>{{ earned(entry) }}</strong>
          </td>
        </tr>
      </tbody>
    </table>
    <p v-if="entries.some(entry => entry.limited)">* {{ t('checkin.limited') }}</p>
  </div>
  <p v-else class="empty">{{ t(admin ? 'checkin.noEntries' : 'checkin.empty') }}</p>
</template>

<script setup lang="ts">
import { useI18n } from 'vue-i18n'
import type { CheckinAccount, CheckinEntry } from '@/api/checkin'
import { earned, rewardAmount } from '@/utils/checkin'

defineProps<{ entries: (CheckinEntry & Partial<CheckinAccount>)[]; admin?: boolean }>()
const { t } = useI18n()
</script>

<style scoped>
.ledger { overflow-x: auto; margin-top: 14px; }
table { width: 100%; font-size: 14px; white-space: nowrap; font-variant-numeric: tabular-nums; }
th, td { padding: 12px 10px; text-align: left; border-bottom: 1px solid color-mix(in srgb, currentColor 12%, transparent); }
th, p { font-size: 13px; opacity: .72; font-weight: 500; }
tr:last-child td { border: 0; }
.account > div { display: flex; align-items: center; gap: 6px; }
.account-name, .account-email { display: block; overflow: hidden; white-space: nowrap; text-overflow: ellipsis; }
.account-name { max-width: 10rem; font-weight: 600; }
.account-id { font-size: 12px; color: var(--v-focus); font-weight: 600; }
.account-email { margin-top: 2px; max-width: 14rem; font-size: 12px; opacity: .76; }
.money { text-align: right; }
strong { color: var(--v-focus); }
.empty { text-align: center; padding: 32px 0 18px; }
</style>
