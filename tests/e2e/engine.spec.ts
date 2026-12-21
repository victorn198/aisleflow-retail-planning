import { expect, test } from '@playwright/test'

test('Data Trust reads the real mart with all off-origin HTTP blocked', async ({ page, context, baseURL }) => {
  test.setTimeout(120_000)
  const origin = new URL(baseURL!).origin
  const offOrigin: string[] = []
  const requests: string[] = []
  await context.route(/^https?:/, route => {
    const url = new URL(route.request().url())
    if (url.origin !== origin) {
      offOrigin.push(url.origin)
      return route.abort()
    }
    requests.push(url.pathname)
    return route.continue()
  })
  await page.goto('/')
  await page.getByRole('button', { name: 'Data Trust', exact: true }).click()
  await page.getByRole('button', { name: 'Verify mart with DuckDB-WASM' }).click({ timeout: 60_000 })
  await expect(page.locator('.mart-verify.ready')).toContainText(/50[.,]447 rows verified in-browser/)
  expect(requests.some(path => path.endsWith('parquet.duckdb_extension.wasm'))).toBe(true)
  expect(requests.some(path => path.endsWith('mart_inventory_risk.parquet'))).toBe(true)
  expect(offOrigin).toEqual([])
})

test('a transient engine outage can be retried in the same open page', async ({ page, context }) => {
  test.setTimeout(120_000)
  await context.route('**/engine.bin', route => route.fulfill({ status: 503, body: 'temporarily unavailable' }))
  await page.goto('/')
  await page.getByRole('button', { name: 'Data Trust', exact: true }).click()
  await expect(page.locator('.query-error')).toBeVisible()
  await context.unroute('**/engine.bin')
  await page.locator('.query-error').getByRole('button', { name: /retry|try again/i }).click()
  await expect(page.locator('.metric-card').first()).toBeVisible({ timeout: 60_000 })
  await expect(page.locator('.query-error')).toHaveCount(0)
})
