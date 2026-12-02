/**
 * P4 E2E smoke test — FX Intelligence Terminal.
 *
 * Drives the real backend (default http://127.0.0.1:8000, DATA_MODE=demo) and
 * walks all 9 SPA routes. For each route it records:
 *   - console errors / pageerrors
 *   - failed requests (4xx/5xx or network failure)
 *   - presence of a key piece of page text
 *   - a screenshot saved to docs/screenshots/<route>.png
 *
 * Usage:
 *   BASE_URL=http://127.0.0.1:8000 node tests/e2e/smoke.mjs
 *
 * Exit code: 0 if every route passes, 1 otherwise.
 */
import { createRequire } from 'node:module'
import { mkdirSync, writeFileSync } from 'node:fs'
import { dirname, join, resolve } from 'node:path'
import { fileURLToPath } from 'node:url'

const require = createRequire(import.meta.url)

let playwright
try {
  playwright = require('playwright')
} catch {
  const globalRoot = process.env.NODE_GLOBAL_ROOT || '/opt/vm/preinstall/npm-global/lib/node_modules'
  playwright = require(join(globalRoot, 'playwright'))
}

const { chromium } = playwright

const ROOT = resolve(dirname(fileURLToPath(import.meta.url)), '../..')
const BASE = process.env.BASE_URL || 'http://127.0.0.1:8000'
const SHOT_DIR = join(ROOT, 'docs', 'screenshots')
mkdirSync(SHOT_DIR, { recursive: true })

const ROUTES = [
  { path: '/', label: 'Dashboard', expect: '货币强弱榜' },
  { path: '/strength', label: 'Strength', expect: '货币强弱' },
  { path: '/charts', label: 'Charts', selector: 'select', canvas: true },
  { path: '/correlation', label: 'Correlation', expect: '相关性矩阵' },
  { path: '/volatility', label: 'Volatility', expect: '波动率排名' },
  { path: '/macro', label: 'Macro', expect: '宏观序列' },
  { path: '/watchlist', label: 'Watchlist', expect: '关注列表' },
  { path: '/workspace', label: 'Workspace', expect: '保存工作区' },
  { path: '/system', label: 'System', expect: 'Provider 状态' },
]

function safeName(route) {
  return route === '/' ? 'dashboard' : route.replace(/^\//, '').replace(/\//g, '-')
}

async function run() {
  // Prefer the Playwright-managed build; fall back to system Chromium when the
  // downloaded revision does not match the installed Playwright version.
  const executablePath = process.env.CHROMIUM_PATH || '/usr/local/bin/chromium'
  const browser = await chromium.launch({
    headless: true,
    executablePath,
    args: ['--no-sandbox', '--disable-dev-shm-usage', '--disable-gpu'],
  })
  const context = await browser.newContext({ viewport: { width: 1440, height: 900 } })

  const results = []
  let passCount = 0

  for (const route of ROUTES) {
    const page = await context.newPage()
    const consoleErrors = []
    const pageErrors = []
    const failedRequests = []

    page.on('console', (msg) => {
      if (msg.type() === 'error') consoleErrors.push(msg.text())
    })
    page.on('pageerror', (err) => pageErrors.push((err && err.stack) || String(err)))
    page.on('requestfailed', (req) => {
      failedRequests.push(`${req.method()} ${req.url()} :: ${req.failure()?.errorText || 'network failure'}`)
    })
    page.on('response', (res) => {
      if (res.status() >= 400) {
        failedRequests.push(`${res.status()} ${res.request().method()} ${res.url()}`)
      }
    })

    const entry = { route: route.path, label: route.label, pass: false, consoleErrors, pageErrors, failedRequests, note: '' }

    try {
      await page.goto(`${BASE}${route.path}`, { waitUntil: 'networkidle', timeout: 20_000 })
      await page.waitForTimeout(600)

      const bodyText = await page.locator('body').innerText()
      const hasExpect = route.selector
        ? (await page.locator(route.selector).count()) > 0
        : bodyText.includes(route.expect)
      const canvasCount = route.canvas ? await page.locator('canvas').count() : 0

      if (!hasExpect) entry.note = route.selector
        ? `missing expected selector: "${route.selector}"`
        : `missing expected text: "${route.expect}"`
      if (route.canvas && canvasCount === 0) entry.note += ' | no canvas rendered'

      entry.pass = hasExpect && (!route.canvas || canvasCount > 0)

      const shot = join(SHOT_DIR, `${safeName(route.path)}.png`)
      await page.screenshot({ path: shot, fullPage: false })
      entry.screenshot = shot
    } catch (err) {
      entry.note = `navigation failure: ${String(err).slice(0, 200)}`
    }

    if (entry.pass) passCount++
    results.push(entry)
    await page.close()
  }

  await browser.close()

  console.log('=== FX Terminal E2E smoke ===')
  console.log(`BASE: ${BASE}`)
  for (const r of results) {
    const status = r.pass ? 'PASS' : 'FAIL'
    console.log(
      `[${status}] ${r.label.padEnd(12)} ${r.route}  console=${r.consoleErrors.length} pageerror=${r.pageErrors.length} failedReq=${r.failedRequests.length}${r.note ? `  ${r.note}` : ''}`,
    )
    r.consoleErrors.slice(0, 3).forEach((e) => console.log(`         console: ${e}`))
    r.pageErrors.slice(0, 3).forEach((e) => console.log(`         pageerror: ${e}`))
    r.failedRequests.slice(0, 5).forEach((f) => console.log(`         req: ${f}`))
  }
  console.log(`\nSummary: ${passCount}/${results.length} routes passed`)

  writeFileSync(
    join(ROOT, 'tests', 'e2e', 'smoke-results.json'),
    JSON.stringify({ base: BASE, passCount, total: results.length, results }, null, 2),
  )

  process.exit(passCount === results.length ? 0 : 1)
}

run().catch((err) => {
  console.error('Smoke runner crashed:', err)
  process.exit(1)
})
