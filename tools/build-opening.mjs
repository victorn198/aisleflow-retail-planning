// Static first paint is a snapshot of the *same* Command query, not a second KPI implementation.
import { createHash, randomUUID } from 'node:crypto'
import { readFile, rename, unlink, writeFile } from 'node:fs/promises'
import { existsSync } from 'node:fs'
import { spawnSync } from 'node:child_process'
import { dirname, join, resolve } from 'node:path'
import { fileURLToPath, pathToFileURL } from 'node:url'
import { runMartQuery } from '../src/martQuery.ts'

const root = dirname(dirname(fileURLToPath(import.meta.url)))
const bridge = join(root, 'tools', 'opening_query.py')
export const dataDir = join(root, 'public', 'data')
export const name = 'planning-opening.json'
const inputs = { sales: 'mart_sales_daily.parquet', risk: 'mart_inventory_risk.parquet' }

export function pythonBin() {
  if (process.env.AISLEFLOW_PYTHON) return process.env.AISLEFLOW_PYTHON
  if (process.env.VIRTUAL_ENV) return join(process.env.VIRTUAL_ENV, process.platform === 'win32' ? 'Scripts/python.exe' : 'bin/python')
  const local = join(root, '.venv', process.platform === 'win32' ? 'Scripts/python.exe' : 'bin/python')
  return existsSync(local) ? local : 'python'
}

async function sourceDigests(directory) {
  const pair = await Promise.all(Object.entries(inputs).map(async ([key, file]) =>
    [key, createHash('sha256').update(await readFile(join(directory, file))).digest('hex')]))
  return Object.fromEntries(pair)
}

export function sameSnapshot(expected, saved, path = '$') {
  const fail = () => { throw new Error(`Opening differs at ${path}; regenerate from these marts.`) }
  if (typeof expected === 'number') {
    if (typeof saved !== 'number' || !Number.isFinite(saved) || !Number.isFinite(expected)) fail()
    // Integer evidence, e.g. row counts, must match exactly. For measured doubles
    // permit only tiny accumulation differences, not a changed unit, cent or percentage.
    const tolerance = Number.isInteger(expected) ? 0 : Math.max(1e-12, 64 * Number.EPSILON * Math.abs(expected))
    if (Math.abs(expected - saved) > tolerance) fail()
  } else if (Array.isArray(expected)) {
    if (!Array.isArray(saved) || expected.length !== saved.length) fail()
    expected.forEach((v, i) => sameSnapshot(v, saved[i], `${path}[${i}]`))
  } else if (expected !== null && typeof expected === 'object') {
    if (saved === null || typeof saved !== 'object' || Array.isArray(saved)) fail()
    const keys = Object.keys(expected).sort()
    const other = Object.keys(saved).sort()
    if (keys.length !== other.length || !keys.every((k,i) => k === other[i])) fail()
    for (const key of keys) sameSnapshot(expected[key], saved[key], `${path}.${key}`)
  } else if (expected !== saved) fail()
}

export async function computeOpening(directory = dataDir) {
  const source_sha256 = await sourceDigests(directory)
  const con = {
    async query(sql) {
      // Independent SELECTs over two immutable Parquets; no database server, temp database, HTTP or WASM.
      const run = spawnSync(pythonBin(), [bridge], { cwd: directory, input: sql, encoding: 'utf8', timeout: 30000, maxBuffer: 4 * 1024 * 1024 })
      if (run.error) throw run.error
      if (run.status !== 0) throw new Error(`Native opening query failed: ${run.stderr.trim()}`)
      const rows = JSON.parse(run.stdout)
      if (!Array.isArray(rows)) throw new TypeError('Expected row objects from DuckDB.')
      return { get: (i) => rows[i], toArray: () => rows }
    },
  }
  const result = await runMartQuery(con, { channel: '', device: '', country: '', period: '30' }, 'command', [])
  sameSnapshot(source_sha256, await sourceDigests(directory), 'unchanged source files')
  // JSON omit-undefined matches the browser. Never serialize a broken metric as null/zero.
  const portable = JSON.parse(JSON.stringify(result, (_, v) => {
    if (typeof v === 'number' && !Number.isFinite(v)) throw new Error('Non-finite opening metric.')
    return v
  }))
  return { schema: 1, page: 'command', period: '30', source_sha256, result: portable }
}

export async function handleOpening(mode, directory = dataDir) {
  if (!['--write', '--check'].includes(mode)) throw new Error('Usage: node tools/build-opening.mjs --check|--write')
  const file = join(directory, name)
  const expected = await computeOpening(directory)
  if (mode === '--check') {
    sameSnapshot(expected, JSON.parse(await readFile(file, 'utf8')))
  } else {
    const temp = `${file}.${randomUUID()}.tmp`
    try {
      await writeFile(temp, JSON.stringify(expected, null, 2) + '\n', { flag: 'wx' })
      await rename(temp, file)
    } finally { await unlink(temp).catch(e => { if (e.code !== 'ENOENT') throw e }) }
  }
  return expected
}

if (process.argv[1] && pathToFileURL(resolve(process.argv[1])).href === import.meta.url) {
  try {
    if (process.argv.length !== 3) throw new Error('Usage: node tools/build-opening.mjs --check|--write')
    const opening = await handleOpening(process.argv[2])
    console.log(`Command 30d ${process.argv[2]}: ${opening.result.context.currentStart} → ${opening.result.context.currentEnd}`)
  } catch (err) { console.error(err.message); process.exitCode = 1 }
}
