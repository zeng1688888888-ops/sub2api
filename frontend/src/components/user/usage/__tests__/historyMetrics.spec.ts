import { describe, expect, it } from 'vitest'
import { cost, pageLatency, requestAverage } from '../historyMetrics'

describe('usage history metrics', () => {
  it('averages the requested calendar interval without counting future hours', () => {
    const noon = new Date(2026, 11, 18, 12)
    expect(requestAverage(144, '2026-12-17', '2026-12-18', true, noon)).toBe(4)
    expect(requestAverage(144, '2026-12-16', '2026-12-17', true, noon)).toBe(3)
    expect(requestAverage(144, '2026-12-17', '2026-12-18', false, noon)).toBe(72)
    expect(requestAverage(0, '2026-12-18', '2026-12-18', true, new Date(2026, 11, 18))).toBe(0)
  })

  it('computes nearest-rank P95 from valid page samples without reordering the chart', () => {
    const samples = [null, -1, ...Array.from({ length: 20 }, (_, i) => 20 - i)]
    const result = pageLatency(samples.map(duration_ms => ({ duration_ms })))
    expect(result?.p95).toBe(19)
    expect(result?.bars[0]).toBe(100)
    expect(result?.bars.at(-1)).toBe(10)
    expect(pageLatency([{ duration_ms: null }])).toBeNull()
  })

  it('distinguishes tiny charges from free usage', () => {
    expect(cost(0.000003)).toBe('<$0.0001')
    expect(cost(0.000003, 6)).toBe('$0.000003')
    expect(cost(0)).toBe('$0.0000')
  })
})
