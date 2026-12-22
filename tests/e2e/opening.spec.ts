import { expect, test } from '@playwright/test'

test('prepared 30-day Command needs no engine, equals the live scope after filtering, and never contacts a CDN', async ({page, context}) => {
  test.setTimeout(120_000)
  const external: string[] = [], runtime: string[] = []
  await context.route(/^https?:/, route => {
    const url = new URL(route.request().url())
    if (url.origin !== 'http://127.0.0.1:4174') {
      external.push(url.origin)
      return route.abort()
    }
    if (/\/runtime\/|duckdb-browser|\.parquet$|\.wasm(?:\.gz)?$|\.duckdb_extension/i.test(url.pathname)) runtime.push(url.pathname)
    return route.continue()
  })
  await page.goto('/')
  await expect(page.locator('[data-result-source="prepared"]')).toBeVisible()
  const metrics = page.locator('.metric-card strong')
  const values = await metrics.allTextContents()
  expect(values.length).toBeGreaterThan(2)
  const detail = await page.locator('section.detail tbody tr').allTextContents()
  expect(detail.length).toBeGreaterThan(0)
  expect(runtime).toEqual([])
  await page.getByRole('button',{name:'7 days',exact:true}).click()
  await expect(page.locator('[data-result-source="live"]')).toBeVisible({timeout:90_000})
  expect(await metrics.first().textContent()).not.toEqual(values[0])
  await page.getByRole('button',{name:'30 days',exact:true}).click()
  await expect(metrics.first()).toHaveText(values[0])
  expect(await metrics.allTextContents()).toEqual(values)
  expect(await page.locator('section.detail tbody tr').allTextContents()).toEqual(detail)
  expect(runtime.some(path=>path.endsWith('.parquet'))).toBeTruthy()
  expect(external).toEqual([])
})

test('rejects an opening tied to stale data; failed live recomputation is not evidence', async ({page}) => {
  test.setTimeout(120_000)
  await page.route('**/data/planning-opening.json', async route => {
    const original = await route.fetch(), stale = await original.json()
    stale.source_sha256.sales = '0'.repeat(64)
    stale.result.current.sales = 999999999
    await route.fulfill({json: stale})
  })
  await page.route('**/data/mart_sales_daily.parquet',route=>route.abort())
  await page.goto('/')
  await expect(page.getByRole('alert')).toContainText('could not be recalculated',{timeout:90_000})
  await expect(page.locator('.metric-card')).toHaveCount(0)
  await expect(page.locator('[data-result-source="prepared"]')).toHaveCount(0)
})
