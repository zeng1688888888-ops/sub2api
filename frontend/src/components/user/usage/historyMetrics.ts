import type { UsageLog } from '@/types'
import { calendarDays } from '../dashboard/usageMetrics'

// The server includes both dates, starting at local midnight. Don't count future hours today.
export function requestAverage(requests: number, start: string, end: string, hourly: boolean, now = new Date()) {
  const from = new Date(start + 'T00:00:00')
  const until = new Date(end + 'T00:00:00')
  until.setDate(until.getDate() + 1)
  const hours = (Math.min(now.getTime(), until.getTime()) - from.getTime()) / 3600000
  const units = hourly ? Math.max(1, hours) : calendarDays(start, end)
  return +(requests / units).toFixed(1)
}

export function tokenCount(value = 0) {
  if (value >= 1e9) return `${(value / 1e9).toFixed(2)}B`
  if (value >= 1e6) return `${(value / 1e6).toFixed(2)}M`
  if (value >= 1e3) return `${(value / 1e3).toFixed(2)}K`
  return value.toLocaleString()
}

export function cost(value = 0, digits = 4) {
  if (value > 0 && value < 10 ** -digits) return `<$${(10 ** -digits).toFixed(digits)}`
  return `$${value.toFixed(digits)}`
}

export function duration(ms: number | null) {
  if (ms == null) return '—'
  return ms < 1000 ? `${Math.round(ms)}ms` : `${(ms / 1000).toFixed(2)}s`
}

// Only the mean is available for the entire query. Keep the percentile and bars scoped to the page.
export function pageLatency(logs: Pick<UsageLog, 'duration_ms'>[]) {
  const samples = logs.map(r => r.duration_ms).filter((n): n is number => n != null && Number.isFinite(n) && n >= 0)
  if (!samples.length) return null
  const sorted = [...samples].sort((a, b) => a - b)
  const peak = sorted[sorted.length - 1] || 1
  const step = Math.ceil(samples.length / 16)
  const bars: number[] = []
  for (let i = 0; i < samples.length; i += step) {
    bars.push(Math.max(...samples.slice(i, i + step)) / peak * 100)
  }
  return { p95: sorted[Math.ceil(samples.length * 0.95) - 1], bars }
}
