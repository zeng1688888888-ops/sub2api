import { apiClient } from './client'

export interface CheckinRules {
  enabled: boolean
  min_cents: number
  max_cents: number
  min_recharge_cents: number
  milestones: { days: number; cents: number }[]
  monthly_cap_cents: number
  daily_budget_cents: number
}

export interface CheckinEntry {
  date: string
  source: 'web' | 'qq' | 'legacy'
  streak: number
  base_cents: number
  bonus_cents: number
  limited: boolean
}

export interface CheckinCalendar {
  today: string
  month: string
  checked_today: boolean
  recharge_shortfall_cents: number
  streak: number
  days: number
  total_cents: number
  rules: Omit<CheckinRules, 'daily_budget_cents'>
  entries: CheckinEntry[]
}

export interface CheckinReceipt extends CheckinEntry {
  already_checked_in: boolean
  total_reward_cents: number
}

export interface CheckinReportFilter {
  date?: string
  user?: string
}

export interface CheckinAccount {
  user_id: number
  username?: string
  email?: string
}

export interface CheckinReport {
  today: string
  date: string
  rules: CheckinRules
  count: number
  spent_cents: number
  entries: (CheckinEntry & CheckinAccount)[]
  more: boolean
}

export async function getCalendar(month?: string) {
  const { data } = await apiClient.get<CheckinCalendar>('/user/checkin', { params: { month } })
  return data
}

export async function claimToday() {
  const { data } = await apiClient.post<CheckinReceipt>('/user/checkin')
  return data
}

export async function getCheckinReport(page: number, filters: CheckinReportFilter = {}) {
  const { data } = await apiClient.get<CheckinReport>('/admin/checkin', { params: { page, ...filters } })
  return data
}

export async function saveCheckinRules(rules: CheckinRules) {
  const { data } = await apiClient.put<CheckinRules>('/admin/checkin', rules)
  return data
}
