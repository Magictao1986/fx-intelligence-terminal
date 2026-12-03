import { expect, test } from '@playwright/test'

test('strength renders all currencies without the previous black screen', async ({ page }) => {
  const errors: string[] = []
  page.on('pageerror', (error) => errors.push(error.message))
  await page.goto('/strength')
  await expect(page.getByRole('heading', { name: '货币强弱' })).toBeVisible()
  await expect(page.locator('tbody tr')).toHaveCount(8)
  await expect(page.getByText('此页面渲染出错')).toHaveCount(0)
  expect(errors).toEqual([])
})

test('charts defaults to four independent panels', async ({ page }) => {
  const errors: string[] = []
  page.on('pageerror', (error) => errors.push(error.message))
  await page.goto('/charts')
  await expect(page.getByLabel('选择品种')).toHaveCount(4)
  await expect(page.getByRole('tab', { name: '2 × 2' })).toHaveAttribute('aria-selected', 'true')
  expect(errors).toEqual([])
})

test('workspace create, autosave and delete keep active state consistent', async ({ page }) => {
  await page.goto('/workspace')
  const selector = page.getByLabel('选择工作区')
  await expect(selector).not.toHaveValue('')
  await selector.selectOption('')
  await page.getByLabel('工作区名称').fill(`Audit ${Date.now()}`)
  await page.getByRole('button', { name: '保存工作区' }).click()
  await expect(page.getByRole('button', { name: '保存修改' })).toBeVisible()
  await expect(selector).not.toHaveValue('')
  const id = await selector.inputValue()
  await page.getByLabel('工作区名称').fill(`Audit saved ${Date.now()}`)
  await expect(page.getByText('已保存')).toBeVisible({ timeout: 10_000 })
  await expect(selector.locator(`option[value="${id}"]`)).toContainText('Audit saved')
  const deleted = page.waitForResponse((r) => r.url().includes(`/api/v1/workspaces/${id}`) && r.request().method() === 'DELETE')
  await page.getByRole('button', { name: '删除当前工作区' }).click()
  expect((await deleted).status()).toBe(200)
  await expect(page.getByRole('button', { name: '保存工作区' })).toBeVisible()
  await expect(selector).toHaveValue('')
})

test('volatility page loads only the active timeframe on first open', async ({ page }) => {
  const calls: string[] = []
  page.on('request', (request) => {
    if (request.url().includes('/api/v1/volatility')) calls.push(request.url())
  })
  await page.goto('/volatility')
  await expect(page.getByRole('heading', { name: '波动率排名' })).toBeVisible()
  await expect(page.getByText('HV 百分位（1 个周期）')).toBeVisible()
  await page.waitForTimeout(1500)
  // Six supported timeframes must not fan out into 6x28 upstream requests.
  expect(calls).toHaveLength(1)
})

test('strength labels the comparison block with the real period count', async ({ page }) => {
  await page.goto('/strength')
  await expect(page.getByText('跨周期对比（当前仅 1 个周期：1D）')).toBeVisible()
  await expect(page.getByText('强弱曲线（跨周期快照）')).toHaveCount(0)
})
