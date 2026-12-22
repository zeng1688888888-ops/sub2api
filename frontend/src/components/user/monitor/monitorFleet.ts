import type { MonitorStatus } from '@/api/channelMonitor'

export const periods = ['7d', '15d', '30d'] as const

export function health(status: MonitorStatus) {
  switch (status) {
    case 'operational':
      return 'ok'
    case 'degraded':
      return 'slow'
    case 'error':
    case 'failed':
      return 'down'
    default:
      return 'pending'
  }
}

export const healthLabels = {
  ok: 'monitorCommon.status.operational',
  slow: 'monitorCommon.status.degraded',
  down: 'channelStatus.fleet.fault',
  pending: 'channelStatus.fleet.pending',
}

export function latency(ms: number | null) {
  return ms == null ? '—' : Math.round(ms).toLocaleString('en-US')
}
