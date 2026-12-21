import { strict as assert } from 'node:assert'
import { test } from 'node:test'
import { cp, mkdtemp, readFile, rm, writeFile } from 'node:fs/promises'
import { tmpdir } from 'node:os'
import { join } from 'node:path'
import { dataDir, handleOpening, name, sameSnapshot } from '../tools/build-opening.mjs'

test('checks exact shape, ordering, values, integer counts and numeric types', () => {
  sameSnapshot({a: 2, b: 23.456789}, {b: 23.4567890000001, a: 2})
  for (const saved of [{a: 2.000000000001, b: 23.456789}, {a: 2, b: 23.46},
    {a: '2', b:23.456789}, {a:2}, {a:2, b:23.456789, extra:0}]) {
    assert.throws(() => sameSnapshot({a: 2, b: 23.456789}, saved))
  }
  assert.throws(() => sameSnapshot([true, null], [null, true]))
})

test('Command 30d is reproducible from both real marts; missing, stale or altered openings fail', async t => {
  // Touch only a scratch directory. The shared published JSON is deliberately not an input to regeneration.
  const dir = await mkdtemp(join(tmpdir(), 'aisle-opening-'))
  t.after(() => rm(dir, {recursive:true,force:true}))
  for (const f of ['mart_sales_daily.parquet','mart_inventory_risk.parquet']) {
    await cp(join(process.env.AISLEFLOW_TEST_MART_DIR || dataDir, f), join(dir,f))
  }
  await assert.rejects(handleOpening('--check', dir), /ENOENT/)
  const fresh = await handleOpening('--write',dir)
  assert.equal(fresh.schema,1)
  assert.equal(fresh.page,'command')
  assert.equal(fresh.period,'30')
  assert.match(fresh.source_sha256.sales,/^[a-f0-9]{64}$/)
  assert.match(fresh.source_sha256.risk,/^[a-f0-9]{64}$/)
  assert.ok(fresh.result.trend.length && fresh.result.current.rows > 0)
  const original = await readFile(join(dir,name),'utf8')
  await handleOpening('--check',dir)
  assert.equal(await readFile(join(dir,name),'utf8'),original)
  for (const [mutate, msg] of [
    [o=> {o.result.current.sales += 1}, /current.sales/],
    [o=> {o.source_sha256.risk = '0'.repeat(64)}, /source_sha256.risk/],
    [o=> {o.page = 'replenishment'}, /.page/],
  ]) {
    const copy = JSON.parse(original)
    mutate(copy)
    await writeFile(join(dir,name),JSON.stringify(copy))
    await assert.rejects(handleOpening('--check',dir),msg)
  }
})
