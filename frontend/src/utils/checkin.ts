import { type CheckinEntry } from '@/api/checkin'

export function rewardAmount(cents: number): string {
  return `$${(cents / 100).toFixed(2)}`
}

export function earned(entry: CheckinEntry): string {
  return rewardAmount(entry.base_cents + entry.bonus_cents)
}

// The server draws one integer cent, not a segment. Repeat only full sets of
// prizes, and group large ranges without enumerating up to a million values.
export function wheelSectors(min: number, max: number) {
  const count = max - min + 1
  if (!Number.isInteger(min) || !Number.isInteger(max) || min < 1 || max > 1_000_000 || count < 1) return []
  const grouped = count > 10
  const size = grouped ? Math.min(10, Math.floor(count / 2)) : Math.floor(10 / count) * count
  const boundary = (i: number) => Math.floor(i * count / size)
  const firstHalf = grouped ? boundary(1) * 180 / count : 180 / size
  return Array.from({ length: size }, (_, i) => {
    const from = grouped ? boundary(i) : (i + count - 1) % count
    const to = grouped ? boundary(i + 1) : from + 1
    const angle = grouped ? (from + to) * 180 / count - firstHalf : i * 360 / size
    const width = grouped ? (to - from) * 360 / count : 360 / size
    return { low: min + from, high: min + to - 1, angle, width }
  })
}

// Calendar dates are supplied by the server in Beijing time. Use UTC arithmetic
// on those date labels, not the browser's local timezone or wall clock.
export function calendarMonth(month: string, offset = 0) {
  const start = new Date(`${month}-01T00:00:00Z`)
  start.setUTCMonth(start.getUTCMonth() + offset)
  const end = new Date(start)
  end.setUTCMonth(end.getUTCMonth() + 1, 0)
  return {
    label: start.toISOString().slice(0, 7),
    blanks: (start.getUTCDay() + 6) % 7,
    days: end.getUTCDate(),
  }
}
