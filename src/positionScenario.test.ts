import { describe, expect, it } from 'vitest'
import { positionScenario } from './positionScenario'

const pair = (avg_daily_demand: number, on_hand: number, extra: Record<string, unknown> = {}) =>
  ({avg_daily_demand, on_hand, ...extra})

describe('visible, position-level replenishment', () => {
  it('does not let surplus units in a different store or SKU erase a shortfall', () => {
    const result = positionScenario([pair(1, 100), pair(1, 1)], 7, 100)
    expect(result).toMatchObject({eligible: 2, review: 0, target: 14, shortage: 6})
  })
  it('ceilings unit targets per pair, not after the sum, and does not round velocity', () => {
    expect(positionScenario([pair(1/28, 0, {inventory_observed: true}), pair(1/28, 0, {inventory_observed: 1})], 7, 100).shortage).toBe(2)
    expect(positionScenario([pair(0.1, 0, {inventory_observed: 1})], 30, 100).shortage).toBe(3)
  })
  it('separates unknowns, signed adjustments and absent rows from observed zero stock', () => {
    const result = positionScenario([pair(1,-1), pair(-1,1), pair(1,0), pair(1,0,{inventory_observed: false}),
      {avg_daily_demand: 1, on_hand: null}, pair(1,0,{inventory_observed: 1}),
      {on_hand: 10}, pair(0,3), pair(1,10,{risk_status:'Review data'}), pair(1,10,{inventory_evidence:'unknown'})], 14, 100)
    expect(result).toMatchObject({rows: 10, eligible: 2, review: 8, shortage: 14})
    expect(positionScenario([], 14, 100)).toMatchObject({rows: 0, eligible: 0})
  })
  it('changes with explicit days and demand; zero demand yields no recommendation', () => {
    expect(positionScenario([pair(1,1)], 10,120).shortage).toBe(11)
    expect(positionScenario([pair(0,1)], 10,120).shortage).toBe(0)
    expect(() => positionScenario([], -1,100)).toThrow()
  })
})
