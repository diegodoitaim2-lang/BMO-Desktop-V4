const { test } = require('node:test');
const assert = require('node:assert/strict');
const { applyLoginSettings } = require('./login-settings.cjs');

test('Windows startup follows the saved preference and avoids repeated writes', () => {
  let enabled = false;
  const writes = [];
  const app = { getLoginItemSettings: () => ({ openAtLogin: enabled }),
    setLoginItemSettings: value => { writes.push(value); enabled = value.openAtLogin; } };
  const options = { platform: 'win32', packaged: true, executable: 'C:\\BMO\\BMO.exe', enabled: true };
  assert.equal(applyLoginSettings(app, options), true);
  applyLoginSettings(app, options);
  assert.equal(writes.length, 1);
  applyLoginSettings(app, { ...options, enabled: false });
  assert.equal(writes.length, 2);
  assert.equal(enabled, false);
  assert.equal(applyLoginSettings(app, { ...options, packaged: false }), false);
  assert.equal(applyLoginSettings(app, { ...options, platform: 'linux' }), false);
  assert.equal(writes.length, 2);
});
