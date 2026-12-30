import { apiClient } from './client'

export interface QQPairing {
  id: string
  state: 'pending' | 'linked' | 'conflict'
  expires_in: number
}

export interface QQBindingStatus {
  group_id: string
  bot_id?: string
  pairing?: QQPairing
  bound: boolean
  masked_qq?: string
  checked_today: boolean
  streak: number
}

const path = '/user/qq-binding'

export async function getQQBinding(): Promise<QQBindingStatus> {
  const { data } = await apiClient.get<QQBindingStatus>(path)
  return data
}

export async function startQQPairing(replace: boolean): Promise<QQPairing & { code: string }> {
  const { data } = await apiClient.post(`${path}/pairing`, { replace })
  return data
}

export async function cancelQQPairing(id: string): Promise<void> {
  await apiClient.delete(`${path}/pairing`, { data: { id } })
}

export async function bindQQ(qq: string, code: string, replace = false): Promise<void> {
  await apiClient.post(path, { qq, code, replace })
}

export async function unbindQQ(): Promise<void> {
  await apiClient.delete(path)
}
