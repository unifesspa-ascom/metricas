'use strict';
// Contraste dos cabeçalhos do RGI (sem navegador): cor institucional #586a5e sobre #f2f4f3 ≥ 4,5:1; só a cor do cabeçalho muda.
const test = require('node:test'), assert = require('node:assert/strict'), fs = require('node:fs'), path = require('node:path');
const ROOT = path.join(__dirname, '..');
const lum = h => { const c = [1, 3, 5].map(i => parseInt(h.slice(i, i + 2), 16) / 255).map(x => x <= .03928 ? x / 12.92 : ((x + .055) / 1.055) ** 2.4); return .2126 * c[0] + .7152 * c[1] + .0722 * c[2]; };
const razao = (a, b) => (Math.max(lum(a), lum(b)) + .05) / (Math.min(lum(a), lum(b)) + .05);
test('#586a5e sobre #f2f4f3 tem contraste de ~5,23:1; a cor anterior #5f7768 não bastava (4,39:1)', () => {
  assert.ok(razao('#586a5e', '#f2f4f3') >= 4.5); assert.ok(Math.abs(razao('#586a5e', '#f2f4f3') - 5.23) < 0.05);
  assert.ok(razao('#5f7768', '#f2f4f3') < 4.5);
});
test('rgi.css define a cor do cabeçalho e preserva as demais regras da tabela', () => {
  const css = fs.readFileSync(path.join(ROOT, 'historico/interface/rgi.css'), 'utf8');
  assert.match(css, /\.rgi-table thead th\{background:#f2f4f3;color:#586a5e;font-weight:700;white-space:nowrap\}/);
  assert.match(css, /\.rgi-table \.number\{text-align:right;/); assert.match(css, /\.rgi-table tbody th\{font-weight:650\}/);
});
test('o token de cache do CSS do RGI mudou para o navegador buscar a correção', () => {
  assert.match(fs.readFileSync(path.join(ROOT, 'rgi.html'), 'utf8'), /interface\/rgi\.css\?v=rgi-contraste/);
});
test('rgi.js (tabelas rolaveis focaveis) tambem usa o novo token de cache', () => {
  assert.match(fs.readFileSync(path.join(ROOT, 'rgi.html'), 'utf8'), /interface\/rgi\.js\?v=rgi-contraste/);
});
