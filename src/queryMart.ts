import { connection } from './duckdbClient'
import { runMartQuery, type DrillItem, type FilterState, type MartResult } from './martQuery'
export type { DrillItem, FilterState, MartResult } from './martQuery'

let queryQueue: Promise<void> = Promise.resolve()
export function queryMart(filters: FilterState, pageId: string, drillPath: DrillItem[] = []): Promise<MartResult> {
  const result = queryQueue.then(async () => runMartQuery(await connection(), filters, pageId, drillPath))
  queryQueue = result.then(() => undefined, () => undefined)
  return result
}
