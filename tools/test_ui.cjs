/* Requires Playwright and Chromium. BMO_TEST_CHROMIUM may select a local binary. */
const { chromium } = require('playwright');
const { spawn } = require('node:child_process');
const fs = require('node:fs');
const path = require('node:path');
const http = require('node:http');
const assert = require('node:assert/strict');
const root = path.resolve(__dirname, '..');
const results = [];

(async () => {
  let browser;
  let token = '';
  const backend = spawn(process.env.BMO_TEST_PYTHON || 'python3', ['-u', path.join(__dirname, 'recovery_ui_fixture.py')], { cwd: root, stdio: ['ignore', 'pipe', 'pipe'] });
  let output = '';
  let backendErrors = '';
  backend.stdout.on('data', value => { output += value.toString(); token = output.match(/BMO_TOKEN=([a-f0-9]{64})/)?.[1] || ''; output = output.slice(-4096); });
  // Keep private startup output out of the user-facing report.
  backend.stderr.on('data', value => { backendErrors = (backendErrors + value.toString()).slice(-4000); });
  const server = http.createServer((req, res) => {
    const name = decodeURIComponent(new URL(req.url, 'http://localhost').pathname);
    const file = path.resolve(root, 'dist', name === '/' ? 'index.html' : '.' + name);
    if (!file.startsWith(path.join(root, 'dist') + path.sep)) { res.writeHead(403).end(); return; }
    const types = { '.js': 'application/javascript', '.css': 'text/css', '.html': 'text/html', '.png': 'image/png', '.jpg': 'image/jpeg' };
    fs.readFile(file, (error, data) => {
      if (error) res.writeHead(404).end();
      else { res.setHeader('Content-Type', types[path.extname(file)] || 'application/octet-stream'); res.end(data); }
    });
  });
  try {
    await new Promise(resolve => server.listen(0, '127.0.0.1', resolve));
    const api = async payload => {
      const response = await fetch('http://127.0.0.1:8787/api/features', { method: 'POST', headers: { 'Content-Type': 'application/json', 'X-BMO-Token': token }, body: JSON.stringify(payload) });
      assert.equal(response.status, 200);
      return response.json();
    };
    let ready = false;
    for (let i = 0; i < 150; i++) {
      if (backend.exitCode !== null) throw new Error('UI test backend exited before readiness');
      if (token) {
        try { if ((await api({ action: 'status' })).ok) { ready = true; break; } } catch {}
      }
      await new Promise(resolve => setTimeout(resolve, 100));
    }
    assert(ready, 'UI test backend did not become ready');
    browser = await chromium.launch({ headless: true, executablePath: process.env.BMO_TEST_CHROMIUM || undefined,
      args: ['--no-sandbox', '--disable-dev-shm-usage', '--disable-gpu'] });
    const page = await browser.newPage({ viewport: { width: 1360, height: 1000 } });
    page.setDefaultTimeout(12000);
    const errors = [];
    page.on('pageerror', error => errors.push(error.message));
    await page.addInitScript(value => { window.bmoDesktop = { getBmoToken: async () => value }; }, token);
    await page.goto(`http://127.0.0.1:${server.address().port}/`);
    await page.getByRole('button', { name: 'Ferramentas', exact: true }).click();
    const meta = page.locator('section').filter({ has: page.getByRole('heading', { name: 'Metas da conversa', exact: true }) });
    await meta.getByLabel('Objetivo').fill('Concluir a verificacao de interface.');
    await meta.getByRole('button', { name: 'Registrar meta', exact: true }).click();
    await page.getByText(/Goal recorded/).waitFor();
    const session = await page.evaluate(() => localStorage.getItem('bmo-active-session-id'));
    assert.equal((await api({ action: 'goal.status', sessionId: session })).goal.status, 'active');
    console.log('Goal UI verified');
    results.push('UI registra meta na mesma sessao da conversa');
    await meta.getByRole('button', { name: 'Cancelar meta', exact: true }).click();
    await page.waitForFunction(() => !Array.from(document.querySelectorAll('button')).some(b => b.textContent === 'Cancelar meta' && b.disabled));
    assert.equal((await api({ action: 'goal.status', sessionId: session })).goal.status, 'cancelled');
    const memory = page.locator('section').filter({ has: page.getByRole('heading', { name: 'Memoria automatica e tarefas periodicas', exact: true }) });
    await memory.getByLabel(/Consolidar memoria automaticamente/).check();
    await memory.getByRole('button', { name: 'Salvar configuracoes', exact: true }).click();
    await page.waitForFunction(() => !Array.from(document.querySelectorAll('button')).some(b => b.textContent === 'Salvar configuracoes' && b.disabled));
    assert.equal((await api({ action: 'status' })).settings.dreamEnabled, true);
    results.push('UI salva configuracao real do Dream');
    await page.getByRole('button', { name: 'Skills', exact: true }).click();
    await page.getByLabel('Nome da skill', { exact: true }).fill('ui-regression');
    await page.getByLabel('Descricao', { exact: true }).fill('Skill isolada para verificar a interface.');
    await page.getByRole('button', { name: 'Adicionar skill', exact: true }).click();
    await page.getByText('Skill criada e desativada. Revise e ative em Ferramentas.').waitFor();
    assert.equal((await api({ action: 'skills.list' })).skills.find(s => s.name === 'ui-regression').enabled, false);
    results.push('UI cria skill verdadeira e desativada');
    await page.getByRole('button', { name: 'Chat', exact: true }).click();
    const packets = [];
    let complete;
    const completed = new Promise(resolve => { complete = resolve; });
    page.on('websocket', socket => socket.on('framereceived', event => {
      try { const packet = JSON.parse(String(event.payload)); packets.push(packet); if (packet.type === 'done') complete(); } catch {}
    }));
    await page.getByPlaceholder('Digite sua mensagem para o BMO...').fill('Uma pergunta neutra de astronomia.');
    await page.getByRole('button', { name: 'Enviar mensagem', exact: true }).click();
    await page.getByText('Resposta real do fluxo de teste.', { exact: true }).waitFor();
    await Promise.race([completed, new Promise((_, reject) => setTimeout(() => reject(new Error('WebSocket did not complete; packets=' + packets.map(p => p.type).join(',') + '\n' + backendErrors)), 5000))]);
    assert(packets.filter(packet => packet.type === 'delta').length >= 2, 'Expected native provider deltas, not simulated typing');
    assert.equal(packets.filter(packet => packet.type === 'done').length, 1);
    results.push('UI recebe streaming real com varios trechos pelo WebSocket');
    await page.getByPlaceholder('Digite sua mensagem para o BMO...').fill('UI_HOLD');
    await page.getByRole('button', { name: 'Enviar mensagem', exact: true }).click();
    await page.getByRole('button', { name: 'Interromper conversa', exact: true }).click();
    await page.getByText(/Conversa interrompida|Interrupcao solicitada/).first().waitFor();
    results.push('UI permite interromper a conversa em andamento');
    assert.deepEqual(errors, []);
    const report = { passed: true, provider: 'deterministic fixture', checks: results, pageErrors: errors };
    fs.mkdirSync(path.join(root, 'test-results/recovery'), { recursive: true });
    fs.writeFileSync(path.join(root, 'test-results/recovery/ui.json'), JSON.stringify(report, null, 2));
    console.log(JSON.stringify(report));
  } finally {
    if (browser) await browser.close();
    server.close();
    backend.kill();
  }
})().catch(error => { console.error(error.message); process.exitCode = 1; });
