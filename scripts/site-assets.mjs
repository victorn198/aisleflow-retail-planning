// Only reviewed assets are staged. Vite must never copy an arbitrary public/ tree.
import { copyFileSync, existsSync, lstatSync, mkdirSync, mkdtempSync, readFileSync, renameSync, rmSync, writeFileSync } from 'node:fs'
import { createHash } from 'node:crypto'
import { createRequire } from 'node:module'
import { tmpdir } from 'node:os'
import { basename, dirname, join } from 'node:path'
import { gzipSync } from 'node:zlib'

export const DATA_FILES = ['dashboard.json', 'forecast_evaluation.json', 'forecast_horizon28.json', 'planning-opening.json',
  'snapshot_provenance.json', 'mart_sales_daily.parquet', 'mart_inventory_risk.parquet']
export const MAX_ASSET = 25 * 1024 * 1024 // Cloudflare Pages per-file limit
const EXT_PATH = 'v1.4.3/wasm_mvp/parquet.duckdb_extension.wasm'
const EXT_SHA256 = '0785c6c95d003eff4faa7b3b4b660f02c9c92f6d68d135ddf330d42e3a650600'
const EXT_BYTES = 2_867_304

function regularFile(path) {
  const stat = lstatSync(path)
  if (!stat.isFile()) throw Error('Not a regular file: ' + basename(path))
  return stat
}
function copyReviewed(path, target) {
  if (regularFile(path).size > MAX_ASSET) throw Error('File exceeds the Pages limit: ' + basename(path))
  copyFileSync(path, target)
}
export function stageData(root, output) {
  const data = join(root, 'public', 'data')
  if (!lstatSync(join(root, 'public')).isDirectory() || !lstatSync(data).isDirectory()) throw Error('Data asset root must be a local directory')
  mkdirSync(output)
  for (const file of DATA_FILES) copyReviewed(join(data, file), join(output, file))
}
function checkedExtension(bytes) {
  if (bytes.length !== EXT_BYTES || createHash('sha256').update(bytes).digest('hex') !== EXT_SHA256)
    throw Error('Parquet extension does not match the reviewed DuckDB v1.4.3 artifact. Replace the offline cache.')
  return bytes
}
export async function extensionBytes(cache, offlineFile = process.env.AISLEFLOW_PARQUET_EXTENSION) {
  const final = join(cache, EXT_SHA256 + '.wasm')
  const existing = offlineFile || (existsSync(final) ? final : undefined)
  if (existing) {
    if (regularFile(existing).size !== EXT_BYTES) throw Error('Incorrect size for pinned Parquet extension')
    return checkedExtension(readFileSync(existing))
  }
  // Build/dev setup may fetch a pinned executable, but the user's browser never calls upstream.
  const response = await fetch('https://extensions.duckdb.org/' + EXT_PATH, { signal: AbortSignal.timeout(60_000) })
  if (!response.ok || !response.body) throw Error('DuckDB extension unavailable; see scripts/vendor/duckdb/README.md')
  const chunks = []
  let size = 0
  for await (const chunk of response.body) {
    size += chunk.length
    if (size > EXT_BYTES) throw Error('Oversized DuckDB extension download')
    chunks.push(chunk)
  }
  const data = checkedExtension(Buffer.concat(chunks, size))
  mkdirSync(cache, { recursive: true })
  const staging = mkdtempSync(join(cache, '.install-'))
  try {
    const candidate = join(staging, 'checked.wasm')
    writeFileSync(candidate, data)
    if (!existsSync(final)) renameSync(candidate, final)
  } finally { rmSync(staging, { recursive: true, force: true }) }
  return data
}
export async function stageSiteAssets(root) {
  const dist = dirname(createRequire(import.meta.url).resolve('@duckdb/duckdb-wasm'))
  const { version } = JSON.parse(readFileSync(join(dist, '..', 'package.json'), 'utf8'))
  if (version !== '1.32.0') throw Error('Review the engine and signed Parquet extension together before upgrading')
  const runtime = 'runtime/duckdb-' + version
  const folder = mkdtempSync(join(tmpdir(), 'aisleflow-public-'))
  const cleanup = () => rmSync(folder, { recursive: true, force: true })
  try {
    stageData(root, join(folder, 'data'))
    mkdirSync(join(folder, runtime), { recursive: true })
    copyReviewed(join(dist, 'duckdb-browser-mvp.worker.js'), join(folder, runtime, 'worker.js'))
    const packed = gzipSync(readFileSync(join(dist, 'duckdb-mvp.wasm')), { level: 6 })
    if (packed.length > MAX_ASSET) throw Error('Compressed DuckDB exceeds the Pages limit')
    // These are application-level gzip bytes, NOT HTTP Content-Encoding.
    writeFileSync(join(folder, runtime, 'engine.bin'), packed)
    const extension = join(folder, runtime, 'extensions', EXT_PATH)
    mkdirSync(dirname(extension), { recursive: true })
    writeFileSync(extension, await extensionBytes(join(root, 'node_modules', '.cache', 'aisleflow')))
    copyReviewed(join(root, 'scripts', 'vendor', 'duckdb', 'LICENSE'), join(folder, runtime, 'LICENSE.txt'))
    return { publicDir: folder, runtime, cleanup }
  } catch (error) { cleanup(); throw error }
}
