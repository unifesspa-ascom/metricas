'use strict';
// Acessibilidade do Indicador RGI com tabelas PREENCHIDAS por dados representativos (o snapshot real do repositório),
// para que tabelas vazias não escondam problemas de contraste. Offline: Supabase interceptado.
const {test, before, after} = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs'), path = require('node:path'), http = require('node:http');
const {execFileSync} = require('node:child_process');
let chromium, axeSource = null;
try { ({chromium} = require('playwright')); } catch (_) { chromium = null; }
try { axeSource = fs.readFileSync(require.resolve('axe-core/axe.min.js'), 'utf8'); } catch (_) { axeSource = null; }
const skip = chromium ? false : 'playwright não instalado (npm i playwright)';
const ROOT = path.join(__dirname, '..', '..');
const TYPES = {'.html': 'text/html; charset=utf-8', '.js': 'text/javascript', '.css': 'text/css', '.json': 'application/json', '.png': 'image/png'};
let server, base, browser, linhas = [];
before(async () => {
  if (skip) return;
  const snapshot = JSON.parse(execFileSync('python3', ['scripts/rgi_snapshot.py'], {cwd: ROOT, encoding: 'utf8'}));
  linhas = snapshot.filter(r => r.ano >= 2025).map(r => ({ano: r.ano, sincronizado_em: '2026-12-17T11:46:00Z', resumo: r}));
  server = http.createServer((req, res) => {
    const f = path.normalize(path.join(ROOT, decodeURIComponent(req.url.split('?')[0]).replace(/\/$/, '/index.html')));
    if (!f.startsWith(ROOT) || !fs.existsSync(f) || fs.statSync(f).isDirectory()) { res.writeHead(404); return res.end(); }
    res.writeHead(200, {'content-type': TYPES[path.extname(f)] || 'application/octet-stream'}); fs.createReadStream(f).pipe(res);
  });
  await new Promise(r => server.listen(0, '127.0.0.1', r));
  base = 'http://127.0.0.1:' + server.address().port + '/';
  browser = await chromium.launch();
});
after(async () => { if (browser) await browser.close(); if (server) server.close(); });

async function abrir(width, ano) {
  const context = await browser.newContext({viewport: {width, height: 900}});
  const page = await context.newPage();
  await page.route(/supabase\.co/, r => r.fulfill({status: 200, contentType: 'application/json', headers: {'access-control-allow-origin': '*'}, body: JSON.stringify(linhas)}));
  await page.route(/fonts\.(googleapis|gstatic)\.com/, r => r.abort());
  await page.goto(base + 'rgi.html', {waitUntil: 'networkidle'});
  await page.waitForFunction(() => !document.querySelector('#rgi-year').disabled);
  if (ano) { await page.selectOption('#rgi-year', String(ano)); await page.waitForSelector('.rgi-table tbody tr'); }
  return {context, page};
}

test('os dados representativos realmente preenchem as tabelas do RGI (a verificação não é vazia)', {skip}, async () => {
  assert.ok(linhas.length >= 1);
  const {context, page} = await abrir(1366);
  const tabelas = await page.$$eval('.rgi-table', t => t.map(x => ({cab: x.querySelectorAll('thead th').length, linhas: x.querySelectorAll('tbody tr').length})));
  assert.ok(tabelas.length >= 3, 'esperadas 3 tabelas, vieram ' + tabelas.length);
  for (const t of tabelas) { assert.ok(t.cab >= 2); assert.ok(t.linhas >= 1); }
  assert.ok(tabelas.reduce((a, t) => a + t.cab, 0) >= 14, 'os 14+ cabeçalhos do relatório de contraste precisam estar presentes');
  await context.close();
});

test('axe WCAG 2.2 AA no RGI com tabelas preenchidas, em todos os exercícios e em 1366/390 px', {skip: skip || (axeSource ? false : 'axe-core não instalado')}, async () => {
  for (const w of [1366, 390]) for (const l of linhas) {
    const {context, page} = await abrir(w, l.ano);
    await page.addScriptTag({content: axeSource});
    const v = await page.evaluate(async () => (await axe.run(document, {runOnly: ['wcag2a', 'wcag2aa', 'wcag21aa', 'wcag22aa']})).violations.map(x => x.id + ': ' + x.nodes.map(n => n.target.join(' ')).slice(0, 3).join(' | ')));
    assert.deepEqual(v, [], `${l.ano} @${w}`);
    await context.close();
  }
});

test('cabeçalhos das tabelas do RGI usam a cor institucional #586a5e com contraste mínimo de 4,5:1 e sem mudar o fundo', {skip}, async () => {
  const {context, page} = await abrir(1366);
  const r = await page.$$eval('.rgi-table thead th', ths => ths.map(t => { const s = getComputedStyle(t); return [s.color, s.backgroundColor]; }));
  assert.ok(r.length >= 14);
  for (const [cor, fundo] of r) { assert.equal(cor, 'rgb(88, 106, 94)'); assert.equal(fundo, 'rgb(242, 244, 243)'); }
  await context.close();
});
