import { formatDateLocalInput, formatTokensK } from '@/utils/format'
import type { ModelStat, TrendDataPoint } from '@/types'

export const metrics = {
  requests: 'dashboard.requests',
  total_tokens: 'dashboard.tokens',
  actual_cost: 'velora.cost',
} as const
export type UsageMetric = keyof typeof metrics

export function dashboardRange(days: number) {
  const date = new Date()
  const end = formatDateLocalInput(date)
  date.setDate(date.getDate() - days + 1)
  return { start: formatDateLocalInput(date), end }
}

// The API returns calendar labels, not instants. UTC arithmetic keeps DST out of the day count.
const dayMs = 86400000
export function calendarDays(start: string, end: string) {
  return Math.max(1, (Date.parse(end) - Date.parse(start)) / dayMs + 1) || 1
}

export function getGranularityForRange(start: string, end: string): 'day' | 'hour' {
  return calendarDays(start, end) <= 2 ? 'hour' : 'day'
}

export function trendSeries(
  rows: TrendDataPoint[],
  metric: UsageMetric,
  start: string,
  end: string,
  hourly: boolean,
) {
  if (!rows.length) return []
  const values = new Map(rows.map((row) => [row.date, row[metric]]))
  const now = new Date()
  const remainingHours = hourly && end === formatDateLocalInput(now) ? 23 - now.getHours() : 0
  const count = calendarDays(start, end) * (hourly ? 24 : 1) - remainingHours
  // Bound the work for unusually long custom ranges.
  if (count > 10000 || !Number.isFinite(Date.parse(start))) {
    return rows.map((row) => ({ date: row.date, value: row[metric] }))
  }
  const first = Date.parse(start)
  return Array.from({ length: count }, (_, i) => {
    const iso = new Date(first + i * (hourly ? 3600000 : dayMs)).toISOString()
    const date = hourly ? iso.slice(0, 16).replace('T', ' ') : iso.slice(0, 10)
    return { date, value: values.get(date) ?? 0 }
  })
}

export function metricValue(value: number, metric: UsageMetric) {
  if (metric === 'actual_cost') {
    if (value > 0 && value < 0.0001) return '<$0.0001'
    const amount = value > 0 && value < 0.01 ? value.toFixed(4) : value.toFixed(2)
    return `$${amount}`
  }
  if (metric === 'total_tokens' || value >= 1000000) return formatTokensK(value)
  return Math.round(value).toLocaleString()
}

const colors = ['#9062f5', '#bbe748', '#ff946c', '#709aff', '#50cbc0', '#ea79bb', '#ffca67', '#8493ba']
export function modelShares(models: ModelStat[], metric: UsageMetric) {
  const rows = models
    .map((row) => ({ model: row.model, value: row[metric] }))
    .filter((row) => row.value > 0)
    .sort((a, b) => b.value - a.value)
  const total = rows.reduce((sum, row) => sum + row.value, 0)
  return rows.map((row, index) => {
    const share = (row.value * 100) / total
    return {
      ...row,
      share,
      percent: share < 0.1 ? '<0.1%' : `${+share.toFixed(1)}%`,
      color: colors[index] ?? `hsl(${(index * 137.5) % 360} 60% 58%)`,
    }
  })
}
