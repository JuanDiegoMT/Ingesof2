const { test } = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const source = fs.readFileSync(require('node:path').join(__dirname, '../js/config.js'), 'utf8');
function config(hostname, override) {
  const ctx = {location: {hostname}, AGRO_BACKEND_URL: override};
  vm.runInNewContext(source, ctx);
  return ctx.AgroConfig.BACKEND_URL;
}
test('PC uses localhost API', () => assert.equal(config('127.0.0.1'), 'http://127.0.0.1:8001'));
test('mobile LAN uses frontend host', () => assert.equal(config('10.203.141.55'), 'http://10.203.141.55:8001'));
test('explicit backend override remains supported', () => assert.equal(config('example.test','https://api.example.test'), 'https://api.example.test'));
