import assert from 'node:assert/strict'
import { mkdtempSync, mkdirSync, readdirSync, rmSync, writeFileSync } from 'node:fs'
import { tmpdir } from 'node:os'
import { join } from 'node:path'
import test from 'node:test'
import { DATA_FILES, extensionBytes, stageData } from '../scripts/site-assets.mjs'

function fixture(t) {
  const root = mkdtempSync(join(tmpdir(), 'aisleflow-assets-test-'))
  t.after(() => rmSync(root, { recursive: true, force: true }))
  const input = join(root, 'public', 'data')
  mkdirSync(input, { recursive: true })
  for (const name of DATA_FILES) writeFileSync(join(input, name), 'sample')
  return { root, input, output: join(root, 'candidate') }
}

test('stages the seven reviewed products only, not neighboring source files', t => {
  const { root, input, output } = fixture(t)
  writeFileSync(join(input, 'internal-notes.csv'), 'do not release')
  writeFileSync(join(root, 'public', 'outside.txt'), 'do not release')
  stageData(root, output)
  assert.equal(DATA_FILES.length, 7)
  assert.deepEqual(readdirSync(output).sort(), [...DATA_FILES].sort())
})
test('refuses a missing required product', t => {
  const { root, input, output } = fixture(t)
  rmSync(join(input, 'planning-opening.json'))
  assert.throws(() => stageData(root, output), /ENOENT/)
})
test('an incorrect offline extension fails before consulting upstream or caching', async t => {
  const { root } = fixture(t)
  const file = join(root, 'fixture.wasm')
  writeFileSync(file, Buffer.alloc(2_867_304, 0))
  await assert.rejects(extensionBytes(join(root, 'cache'), file), /does not match/)
  assert.ok(!readdirSync(root).includes('cache'))
})
