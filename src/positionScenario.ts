// A replenishment scenario operates at store × product grain. The displayed queue
// is a sample; a surplus in one position never cancels a shortage in another.
export function positionScenario(rows: Record<string, unknown>[], days: number, demandPct: number) {
  if (!Number.isFinite(days) || days < 0 || !Number.isFinite(demandPct) || demandPct < 0) {
    throw new RangeError('Scenario days and demand percentage must be finite and non-negative.')
  }
  let eligible = 0, review = 0, onHand = 0, daily = 0, target = 0, shortage = 0
  for (const row of rows) {
    const rate = row.avg_daily_demand, stock = row.on_hand, observed = row.inventory_observed
    const evidence = row.inventory_evidence
    const unverified = evidence != null && evidence !== 'observed' && evidence !== 'legacy_reported'
    const missing = unverified || observed === false || observed === 0 || /unknown|review/i.test(String(row.risk_status ?? ''))
    // Historical data coalesced missing stock to zero: do not assume that zero is observed.
    const ambiguousZero = stock === 0 && observed !== true && observed !== 1
    if (typeof rate !== 'number' || !Number.isFinite(rate) || rate < 0 ||
        typeof stock !== 'number' || !Number.isFinite(stock) || stock < 0 || missing || ambiguousZero) {
      review++
      continue
    }
    const unrounded = rate * days * (demandPct / 100)
    const nearest = Math.round(unrounded)
    const need = Math.abs(nearest - unrounded) <= 4 * Number.EPSILON * Math.max(1, unrounded)
      ? nearest : Math.ceil(unrounded)
    eligible++
    onHand += stock
    daily += rate
    target += need
    shortage += Math.max(0, need - stock)
  }
  return { eligible, review, rows: rows.length, onHand, daily, target, shortage }
}
