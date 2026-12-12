import { apiClient } from '../client'
import type { AccountSVGProbeResult } from '@/types'

export interface SVGProbeSettings {
  model: string
  reasoning_effort: string
  prompts: string[]
  use_egress_pool?: boolean
}
export async function getSVGProbeSettings(): Promise<SVGProbeSettings> {
  return (await apiClient.get<SVGProbeSettings>('/admin/accounts/svg-probe/settings')).data
}
export async function getSVGProbeReasoningEfforts(model: string, signal?: AbortSignal): Promise<string[]> {
  return (await apiClient.get<string[]>('/admin/accounts/svg-probe/reasoning-efforts', { params: { model }, signal })).data
}
export async function saveSVGProbeSettings(settings: SVGProbeSettings): Promise<SVGProbeSettings> {
  return (await apiClient.put<SVGProbeSettings>('/admin/accounts/svg-probe/settings', settings)).data
}
export async function runSVGProbe(id: number, signal?: AbortSignal): Promise<AccountSVGProbeResult> {
  const { data } = await apiClient.post<AccountSVGProbeResult>(
    '/admin/accounts/' + id + '/svg-probe', {}, { params: { keepalive: '1' }, timeout: 16 * 60_000, signal }
  )
  // A proxy can close a 200 response after a heartbeat but before its JSON result.
  if (!data?.id || (data.status !== 'generated' && data.status !== 'failed')) {
    throw Object.assign(new Error('Incomplete pelican test response'), { code: 'SVG_PROBE_INCOMPLETE_RESPONSE' })
  }
  return data
}
export async function getSVGProbeImage(id: number, resultId: string, signal?: AbortSignal): Promise<Blob> {
  return (await apiClient.get('/admin/accounts/' + id + '/svg-probe/' + encodeURIComponent(resultId) + '/image', {
    responseType: 'blob', signal
  })).data
}
