// Run npm run build first. Uses the same Playwright/Chromium setup as test_ui.cjs.
import assert from 'node:assert/strict'
import { createRequire } from 'node:module'
import test from 'node:test'
import { preview } from 'vite'

const { chromium } = createRequire(import.meta.url)('playwright')

test('settings failure leaves other panels usable and retry restores the native registry', async (t) => {
  const server = await preview({ preview: { host: '127.0.0.1', port: 0 } })
  t.after(() => server.close())
  const browser = await chromium.launch({ executablePath: process.env.BMO_TEST_CHROMIUM })
  t.after(() => browser.close())
  const page = await browser.newPage()
  page.setDefaultTimeout(5000)
  await page.addInitScript(() => {
    window.bmoDesktop = { getBmoToken: async () => 'ui-test-placeholder' }
  })

  const providers = { ollama: { local: true }, openai_codex: { oauth: true }, openai: {} }
  const logLine = 'Independent startup route loaded'
  let settingsRequests = 0
  await page.route('http://127.0.0.1:8787/api/**', async (route) => {
    const path = new URL(route.request().url()).pathname
    if (path === '/api/settings') {
      settingsRequests++
      if (settingsRequests === 1) {
        return route.fulfill({ status: 503, json: { error: 'settings unavailable' } })
      }
      return route.fulfill({ json: {
        providers, nanobot: { provider: 'ollama' }, app: { onboardingComplete: true },
      } })
    }
    await route.fulfill({ json: path === '/api/logs' ? { lines: [logLine] } : {} })
  })

  await page.goto(server.resolvedUrls.local[0])
  await page.getByRole('button', { name: 'Sistema', exact: true }).click()
  await page.getByText(logLine, { exact: true }).waitFor()
  await page.getByRole('button', { name: 'Provedores', exact: true }).click()
  const warning = page.getByRole('alert').filter({ hasText: 'Não foi possível carregar os provedores do Nanobot' })
  await warning.waitFor()
  const select = page.getByLabel('Provedor ativo')
  assert.equal(await select.isDisabled(), true)
  assert.equal(await select.locator('option').count(), 0)
  assert.equal(settingsRequests, 1)

  await warning.getByRole('button', { name: 'Tentar novamente' }).click()
  await warning.waitFor({ state: 'hidden' })
  assert.equal(settingsRequests, 2)
  assert.equal(await select.isEnabled(), true)
  assert.deepEqual(await select.locator('option').evaluateAll(options => options.map(o => o.value)), Object.keys(providers))
  assert.equal(await select.inputValue(), 'ollama')
})
