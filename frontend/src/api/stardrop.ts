import { apiClient } from './client'

export interface StarRules {
  period_id: number
  name: string
  started_at?: string
  paused_at?: string
  ended_at?: string
  inherit: boolean
  version: number
  enabled: boolean
  codes_enabled: boolean
  admin_enabled: boolean
  threshold_cents: number
  min_cents: number
  max_cents: number
  user_limit: number
  total_limit: number
}
export interface StarPeriod extends StarRules {
  issued: number
  opened: number
  paid_cents: number
  reserved_cents: number
  supply_mismatch: boolean
  pending: number
  first_pending?: string
}
export interface StarWallet {
  period_id: number
  name: string
  started: boolean
  ended: boolean
  current_threshold_cents: number
  enabled: boolean
  codes_enabled: boolean
  admin_enabled: boolean
  full: boolean
  pending: boolean
  progress: string
  threshold_cents: number
  boxes: { period_id: number; id: number; issued_at: string; opened_at?: string; cents?: number }[]
}
export interface Award { count: number; cents: number }
export interface StarFilter {
  period_id?: number
  kind: 'boxes' | 'checkin'
  start?: string
  end?: string
  source?: string
  user?: string
  state?: string
  id?: number
  issues?: boolean
}
export interface StarRow {
  period_id?: number
  user_id: number
  username: string
  email: string
  date: string
  streak?: number
  source: string
  event_id?: number
  code_id?: number
  box_id?: number
  state: string
  issue: string
  amount?: string
  prior?: string
  remainder?: string
  step_cents?: number
  count?: number
  created_at?: string
  issued_at?: string
  opened_at?: string
  cents: number
}
export interface StarReport {
  periods?: StarPeriod[]
  today: string
  start: string
  end: string
  rows: StarRow[]
  total: number
  cents: number
  issues: number
  unverified: number
  spend_mismatch: string[]
  issued: number
  reserved_cents: number
  supply_mismatch: boolean
}

const admin = '/admin/stardrop'
export async function wallet() {
  return (await apiClient.get<StarWallet>('/user/stardrop')).data
}
export async function openBoxes(ids: number[]) {
  return (await apiClient.post<Award>('/user/stardrop/open', { ids })).data
}
export async function settings() {
  return (await apiClient.get<StarRules>(`${admin}/settings`)).data
}
export async function saveSettings(rules: StarRules) {
  return (await apiClient.put<StarRules>(`${admin}/settings`, rules)).data
}
export async function endPeriod(period_id: number, version: number) {
  return (await apiClient.post<StarRules>(`${admin}/end`, { period_id, version })).data
}
export async function nextPeriod(period_id: number, version: number, name: string, inherit: boolean) {
  return (await apiClient.post<StarRules>(`${admin}/next`, { period_id, version, name, inherit })).data
}
export async function report(filter: StarFilter, page: number) {
  return (await apiClient.get<StarReport>(`${admin}/report`, { params: { ...filter, page } })).data
}
export async function settle(event_id: number) {
  return (await apiClient.post(`${admin}/retry`, { event_id })).data
}
