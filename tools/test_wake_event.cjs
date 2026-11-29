// Run npm run build first. Uses the Playwright setup from test_ui.cjs.
const { test } = require('node:test')
const assert = require('node:assert/strict')
const { chromium } = require('playwright')

test('periodic wake events start voice chat only while enabled', async t => {
  const { preview } = await import('vite')
  const server = await preview({ preview: { host: '127.0.0.1', port: 0 } })
  t.after(() => server.close())
  const browser = await chromium.launch({ executablePath: process.env.BMO_TEST_CHROMIUM })
  t.after(() => browser.close())
  const page = await browser.newPage()
  await page.addInitScript(() => { window.bmoDesktop = { getBmoToken: async () => 'fixture' } })
  let wakeword = { enabled: true, eventId: 0 }
  let starts = 0
  await page.route('**/api/**', route => {
    const path = new URL(route.request().url()).pathname
    let json = {}
    if (path === '/api/settings') json = { app: { onboardingComplete: true } }
    if (path === '/api/system') json = { wakeword }
    if (path === '/api/logs') json = { lines: [] }
    if (path === '/api/voice-chat') {
      starts++
      json = { ok: false, error: 'Fim da captura simulada' }
    }
    return route.fulfill({ json })
  })
  await page.goto(server.resolvedUrls.local[0])
  await page.getByRole('button', { name: 'Iniciar conversa contínua' }).waitFor()
  async function poll() {
    await page.waitForResponse(r => new URL(r.url()).pathname === '/api/system')
  }
  await poll()
  assert.equal(starts, 0)
  wakeword = { enabled: false, eventId: 1 }
  await poll()
  wakeword = { enabled: true, eventId: 1 }
  await poll()
  assert.equal(starts, 0)
  wakeword = { enabled: true, eventId: 2 }
  await poll()
  await page.getByText('Fim da captura simulada', { exact: true }).first().waitFor({ timeout: 2000 })
  assert.equal(starts, 1)
  await poll()
  assert.equal(starts, 1)
})
