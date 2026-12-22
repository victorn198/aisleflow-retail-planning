import type { MartResult } from './martQuery'

async function jsonFile(name: string, signal: AbortSignal) {
  const response = await fetch(`./data/${name}`, { signal, cache: 'no-cache' })
  if (!response.ok) throw Error(`Unavailable planning artifact: ${name}`)
  return response.json()
}

// Only the opening Command scope can use this materialized result. The build
// compares every cell to the same query used for arbitrary browser scopes.
export async function loadPlanningOpening(signal: AbortSignal): Promise<MartResult> {
  const [opening, provenance] = await Promise.all([
    jsonFile('planning-opening.json', signal), jsonFile('snapshot_provenance.json', signal),
  ])
  const source = opening?.source_sha256, published = provenance?.output_sha256
  for (const [label,file] of [['sales','mart_sales_daily.parquet'],['risk','mart_inventory_risk.parquet']]) {
    if (!/^[0-9a-f]{64}$/.test(source?.[label] ?? '') || source[label] !== published?.[file])
      throw Error('Opening does not match the published marts')
  }
  const result = opening.result
  if (opening.schema !== 1 || opening.page !== 'command' || opening.period !== '30' ||
      !Number.isFinite(result?.current?.sales) || !Number.isFinite(result?.previous?.sales) ||
      !result?.context?.currentStart || !result?.context?.currentEnd ||
      ![result.trend,result.breakdown,result.detail].every(Array.isArray)) throw Error('Invalid opening scope')
  return result as MartResult
}
