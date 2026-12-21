// A single local database powers both the dashboard queries and Data Trust.
import type { AsyncDuckDBConnection } from '@duckdb/duckdb-wasm'

declare const __DUCKDB_RUNTIME__: string

async function openConnection(): Promise<AsyncDuckDBConnection> {
  const duckdb = await import('@duckdb/duckdb-wasm')
  const runtime = new URL('./' + __DUCKDB_RUNTIME__ + '/', document.baseURI)
  const response = await fetch(new URL('engine.bin', runtime), { signal: AbortSignal.timeout(60_000) })
  if (!response.ok || !response.body) throw Error('Local analytics engine is unavailable')
  const stream = response.body.pipeThrough(new DecompressionStream('gzip'))
  const moduleUrl = URL.createObjectURL(new Blob([await new Response(stream).blob()], { type: 'application/wasm' }))
  let db: InstanceType<typeof duckdb.AsyncDuckDB> | undefined
  let worker: Worker | undefined
  let timer: ReturnType<typeof setTimeout> | undefined
  try {
    worker = new Worker(new URL('worker.js', runtime))
    db = new duckdb.AsyncDuckDB(new duckdb.VoidLogger(), worker)
    const start = async () => {
      await db!.instantiate(moduleUrl)
      for (const [alias, file] of Object.entries({ sales: 'mart_sales_daily.parquet', risk: 'mart_inventory_risk.parquet' })) {
        await db!.registerFileURL(alias + '.parquet', new URL('./data/' + file, document.baseURI).href,
          duckdb.DuckDBDataProtocol.HTTP, false)
      }
      const con = await db!.connect()
      const extensions = new URL('extensions', runtime).href.replaceAll("'", "''")
      await con.query(`SET custom_extension_repository = '${extensions}'`)
      await con.query('LOAD parquet') // keep DuckDB's default extension-signature verification intact
      return con
    }
    // Covers worker startup, connecting and loading the Parquet extension.
    let workerFailed: (() => void) | undefined
    try {
      return await Promise.race([
        start(),
        new Promise<never>((_, reject) => {
          timer = setTimeout(() => reject(Error('Local analytics engine timed out')), 60_000)
          workerFailed = () => reject(Error('Local analytics worker failed'))
          worker!.addEventListener('error', workerFailed)
        }),
      ])
    } finally { if (workerFailed) worker.removeEventListener('error', workerFailed) }
  } catch (error) {
    if (db) await db.terminate(); else worker?.terminate()
    throw error
  } finally {
    if (timer) clearTimeout(timer)
    URL.revokeObjectURL(moduleUrl)
  }
}

let opening: Promise<AsyncDuckDBConnection> | undefined
export function connection() {
  return opening ??= openConnection().catch(error => { opening = undefined; throw error })
}
