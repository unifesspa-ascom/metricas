'use strict';
// Testes de navegador do index.html REAL. Offline: o Supabase é interceptado (resposta vazia) e
// nenhuma API externa é chamada. Executar: node --test tests/browser/*.cjs  (requer playwright).
// Os valores esperados usam apenas trimestres consolidados (imutáveis, presos ao hash do manifesto).
const {test, before, after} = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs'), path = require('node:path'), http = require('node:http');

let chromium, axeSource = null;
try { ({chromium} = require('playwright')); } catch (_) { chromium = null; }
try { axeSource = fs.readFileSync(require.resolve('axe-core/axe.min.js'), 'utf8'); } catch (_) { axeSource = null; }
const skip = chromium ? false : 'playwright não instalado (npm i playwright)';

const ROOT = path.join(__dirname, '..', '..');
const TYPES = {'.html': 'text/html; charset=utf-8', '.js': 'text/javascript', '.css': 'text/css', '.json': 'application/json', '.png': 'image/png'};
let server, base, browser;
const VIEWPORTS = [[1920, 1080], [1366, 768], [768, 1024], [390, 844]];

before(async () => {
  if (skip) return;
  server = http.createServer((req, res) => {
    const file = path.normalize(path.join(ROOT, decodeURIComponent(req.url.split('?')[0]).replace(/\/$/, '/index.html')));
    if (!file.startsWith(ROOT) || !fs.existsSync(file) || fs.statSync(file).isDirectory()) { res.writeHead(404); return res.end(); }
    res.writeHead(200, {'content-type': TYPES[path.extname(file)] || 'application/octet-stream'});
    fs.createReadStream(file).pipe(res);
  });
  await new Promise(r => server.listen(0, '127.0.0.1', r));
  base = 'http://127.0.0.1:' + server.address().port + '/';
  browser = await chromium.launch();
});
after(async () => { if (browser) await browser.close(); if (server) server.close(); });

async function open(viewport, url = 'index.html') {
  const context = await browser.newContext({viewport: {width: viewport[0], height: viewport[1]}, acceptDownloads: true});
  const page = await context.newPage();
  const errors = [];
  page.on('pageerror', e => errors.push(e.message));
  // Nenhuma chamada real ao Supabase: resposta vazia, com CORS.
  await page.route(/supabase\.co/, route => route.fulfill({status: 200, contentType: 'application/json',
    headers: {'access-control-allow-origin': '*'}, body: '[]'}));
  await page.route(/fonts\.(googleapis|gstatic)\.com/, route => route.abort());
  await page.goto(base + url, {waitUntil: 'networkidle'});
  await page.waitForSelector('.stat-card');
  return {context, page, errors};
}
const cards = page => page.$$eval('.stat-card', els => Object.fromEntries(els.map(e => [e.querySelector('.stat-title').textContent.trim(), e.querySelector('.stat-value').textContent.trim()])));

for (const viewport of VIEWPORTS) {
  test(`carrega sem erros nem rolagem horizontal em ${viewport.join('x')}`, {skip}, async () => {
    const {context, page, errors} = await open(viewport);
    assert.deepEqual(errors, []);
    const m = await page.evaluate(() => ({sw: document.documentElement.scrollWidth, cw: document.documentElement.clientWidth,
      h1: document.querySelector('h1').textContent, nav: !!document.querySelector('[aria-label="Navegação do painel"]')}));
    assert.ok(m.sw <= m.cw, 'sem rolagem horizontal');
    assert.equal(m.h1, 'Métricas das redes sociais');
    assert.ok(m.nav);
    await context.close();
  });
}

test('acessibilidade: axe-core sem violações WCAG 2.2 AA no painel real', {skip: skip || (axeSource ? false : 'axe-core não instalado')}, async () => {
  for (const url of ['index.html', 'index.html?rede=instagram']) {
    const {context, page} = await open([1366, 768], url);
    await page.addScriptTag({content: axeSource});
    const violations = await page.evaluate(async () => (await axe.run(document, {runOnly: ['wcag2a', 'wcag2aa', 'wcag21aa', 'wcag22aa']}))
      .violations.map(v => v.id + ' ' + v.nodes.length));
    assert.deepEqual(violations, [], url);
    await context.close();
  }
});

test('abas: clique e teclado alternam Facebook e Instagram', {skip}, async () => {
  const {context, page} = await open([1366, 768]);
  assert.equal(await page.textContent('#page-title'), 'Facebook');
  await page.click('#tab-instagram');
  await page.waitForFunction(() => document.querySelector('#page-title').textContent === 'Instagram');
  assert.equal(await page.getAttribute('#tab-instagram', 'aria-selected'), 'true');
  await page.focus('#tab-instagram');
  await page.keyboard.press('Home');
  await page.waitForFunction(() => document.querySelector('#page-title').textContent === 'Facebook');
  await context.close();
});

test('?rede=instagram abre direto o Instagram', {skip}, async () => {
  const {context, page} = await open([1366, 768], 'index.html?rede=instagram');
  assert.equal(await page.textContent('#page-title'), 'Instagram');
  await context.close();
});

test('filtros: Facebook 2025 1º trimestre mostra 153 postagens (consolidado) e o mês filtra', {skip}, async () => {
  const {context, page} = await open([1366, 768]);
  await page.selectOption('#year-select', '2025');
  await page.selectOption('#period-select', '1');
  await page.waitForFunction(() => document.querySelector('.stat-value')?.textContent.trim() === '153');
  assert.equal((await cards(page)).Postagens, '153');
  await page.selectOption('#month-select', '2');
  await page.waitForFunction(() => document.querySelector('.stat-value')?.textContent.trim() !== '153');
  const month = Number((await cards(page)).Postagens.replace(/\D/g, ''));
  assert.ok(month > 0 && month < 153);
  await context.close();
});

test('D1: visualizações do Facebook de 2024 (zeros não coletados) aparecem como n/d, sem apagar postagens', {skip}, async () => {
  const {context, page} = await open([1366, 768]);
  await page.selectOption('#year-select', '2024');
  await page.selectOption('#period-select', '1');
  await page.waitForFunction(() => document.querySelector('.stat-value')?.textContent.trim() === '79');
  const c = await cards(page);
  assert.equal(c.Postagens, '79');
  assert.equal(c['Visualizações'], 'n/d');
  assert.match(await page.textContent('#period-status'), /sem coleta comprovada/);
  await context.close();
});

test('D2: a explicação da soma de alcances aparece na metodologia do Instagram', {skip}, async () => {
  const {context, page} = await open([1366, 768], 'index.html?rede=instagram');
  assert.match(await page.content(), /mesma pessoa pode ser contabilizada mais de uma vez/);
  await context.close();
});

test('exportação CSV do Facebook 2025 T1 corresponde ao painel (153 registros, IDs únicos)', {skip}, async () => {
  const {context, page} = await open([1366, 768]);
  await page.selectOption('#year-select', '2025');
  await page.selectOption('#period-select', '1');
  await page.waitForFunction(() => document.querySelector('.stat-value')?.textContent.trim() === '153');
  await page.click('#btnExport');
  await page.waitForSelector('#export-dialog[open]');
  await page.selectOption('#export-network', 'facebook');
  await page.selectOption('#export-year', '2025');
  await page.selectOption('#export-quarter', '1');
  await page.selectOption('#export-format', 'csv');
  const [download] = await Promise.all([page.waitForEvent('download'), page.click('#export-dialog button[type=submit]')]);
  const text = fs.readFileSync(await download.path(), 'utf8').replace(/^\ufeff/, '');
  const rows = [];
  let row = [], cell = '', quoted = false;
  for (let i = 0; i < text.length; i++) {
    const ch = text[i];
    if (quoted) { if (ch === '"' && text[i + 1] === '"') { cell += '"'; i++; } else if (ch === '"') quoted = false; else cell += ch; }
    else if (ch === '"') quoted = true;
    else if (ch === ';') { row.push(cell); cell = ''; }
    else if (ch === '\n') { row.push(cell.replace(/\r$/, '')); rows.push(row); row = []; cell = ''; }
    else cell += ch;
  }
  const header = rows[0], data = rows.slice(1).filter(r => r.length > 1);
  const id = header.indexOf('Identificador');
  assert.equal(data.length, 153);
  assert.equal(new Set(data.map(r => r[id])).size, 153);
  await context.close();
});

test('relatório PDF: o diálogo abre, é fechável e devolve o foco ao botão', {skip}, async () => {
  const {context, page} = await open([390, 844]);
  await page.click('#btnReport');
  await page.waitForSelector('#report-dialog[open]');
  await page.click('#report-dialog .dialog-close');
  await page.waitForFunction(() => !document.querySelector('#report-dialog').open);
  assert.equal(await page.evaluate(() => document.activeElement.id), 'btnReport');
  await context.close();
});
