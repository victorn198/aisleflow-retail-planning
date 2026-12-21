import { expect, test } from '@playwright/test'

test('renders, recalculates period, switches language, and fits mobile', async ({ page }) => {
  test.setTimeout(120000)
  await page.setViewportSize({width:390,height:844})
  await page.goto('/')
  await expect(page.locator('.brand')).toContainText('AisleFlow')
  await page.locator('.decision-strip:not(.is-loading)').waitFor({timeout:90000})
  const before=await page.locator('.metric-card strong').first().innerText()
  await page.locator('.period-options').getByRole('button', { name: '7 days' }).click()
  await page.locator('.decision-strip:not(.is-loading)').waitFor({timeout:90000})
  await expect.poll(()=>page.locator('.metric-card strong').first().innerText()).not.toBe(before)
  await page.getByRole('button',{name:'PT'}).click()
  await expect(page.getByText('Escopo de planejamento')).toBeVisible()
  expect(await page.evaluate(()=>document.documentElement.scrollWidth<=window.innerWidth)).toBe(true)
})

test('shows full history and snapshot metrics honestly',async({page})=>{
  test.setTimeout(120000);await page.goto('/');await page.locator('.decision-strip:not(.is-loading)').waitFor({timeout:90000});await page.locator('.period-options').getByRole('button',{name:'History'}).click();await page.locator('.decision-strip:not(.is-loading)').waitFor({timeout:90000});await expect(page.locator('.metric-card .delta.neutral').first()).toContainText('no prior window');await expect(page.locator('.metric-card').last()).toContainText('current snapshot')
})

test('operations lab exposes five distinct inventory lenses',async({page})=>{
  test.setTimeout(120000);await page.goto('/');await expect(page.getByText('What needs an owner today')).toBeVisible({timeout:90000});await page.getByRole('tab',{name:'Coverage'}).click();await expect(page.getByText('Does current stock cover target?')).toBeVisible();await page.getByRole('tab',{name:'Drivers'}).click();await expect(page.getByText('Which divisions moved sales?')).toBeVisible();await page.getByRole('tab',{name:'Variability'}).click();await expect(page.getByText('Stable or irregular sales?')).toBeVisible();await page.getByRole('tab',{name:'Scenario'}).click();await expect(page.getByText(/12-day store\/SKU sensitivity.*positions eligible.*Not a purchase order/i)).toBeVisible()
})

test('every secondary page exposes five page-specific and distinct lenses',async({page})=>{
  test.setTimeout(180000);await page.setViewportSize({width:390,height:844});await page.goto('/');await page.locator('.decision-strip:not(.is-loading)').waitFor({timeout:90000});const pages=page.locator('header nav button');for(let i=1;i<await pages.count();i+=1){await pages.nth(i).click();await page.locator('.decision-strip:not(.is-loading)').waitFor({timeout:90000});await expect(page.locator('.query-error')).toHaveCount(0);const lab=page.locator('.ops-lab'),tabs=lab.getByRole('tab');await expect(tabs).toHaveCount(5);const states=new Set<string>();for(let j=0;j<5;j+=1){await tabs.nth(j).click();states.add(await lab.locator('.ops-lab-body').innerText())}expect(states.size).toBe(5);expect(await page.evaluate(()=>document.documentElement.scrollWidth<=window.innerWidth)).toBe(true)}
})

test('does not present static KPIs when the sales mart cannot load',async({page})=>{
  test.setTimeout(120000)
  await page.route('**/data/mart_sales_daily.parquet',route=>route.abort())
  await page.goto('/')
  await page.locator('[data-result-source="prepared"]').waitFor()
  await page.getByRole('button',{name:'7 days',exact:true}).click()
  await expect(page.locator('.query-error')).toBeVisible({timeout:90000})
  await expect(page.locator('.metric-card')).toHaveCount(0)
  await expect(page.locator('.ops-lab')).toHaveCount(0)
})
test('returns to the top when changing dashboard pages',async({page})=>{
  await page.goto('/')
  await page.locator('.decision-strip:not(.is-loading)').waitFor({timeout:90000})
  await page.evaluate(()=>window.scrollTo(0,document.body.scrollHeight))
  expect(await page.evaluate(()=>window.scrollY)).toBeGreaterThan(0)
  await page.getByRole('button',{name:'Demand Forecast'}).click()
  await expect.poll(()=>page.evaluate(()=>window.scrollY)).toBe(0)
})
