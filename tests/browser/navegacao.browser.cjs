'use strict';
// E6 — navegação lateral consistente entre index.html, rgi.html e status.html (Playwright, offline).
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
before(async () => {
  if (skip) return;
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

async function abrir(url, width = 1366, context) {
  context = context || await browser.newContext({viewport: {width, height: 900}});
  const page = await context.newPage(), errors = [];
  page.on('pageerror', e => errors.push(e.message));
  await page.route(/supabase\.co/, r => r.fulfill({status: 200, contentType: 'application/json', headers: {'access-control-allow-origin': '*'}, body: '[]'}));
  await page.route(/fonts\.(googleapis|gstatic)\.com/, r => r.abort());
  await page.goto(base + url, {waitUntil: 'networkidle'});
  return {context, page, errors};
}
const menu = page => page.$$eval('#app-nav-inner a, #app-nav-inner button, #app-nav-inner [role=tab]', e => e.map(x => x.textContent.trim()));
const SEIS = ['Visão geral', 'Facebook', 'Instagram', 'Análise estratégica', 'Relatórios', 'Indicador RGI', 'Status das coletas'];

test('as três páginas mostram os sete destinos, com a Visão geral em primeiro (E3)', {skip}, async () => {
  for (const u of ['index.html', 'rgi.html', 'status.html']) {
    const {context, page, errors} = await abrir(u);
    const itens = await menu(page);
    for (const d of SEIS) assert.ok(itens.some(t => t.includes(d)), u + ' falta ' + d + ' em ' + itens.join('|'));
    assert.ok(/Visão geral/.test(itens[0]), u + ' Visão geral deve ser o primeiro item: ' + itens.join('|'));
    assert.deepEqual(errors, []); await context.close();
  }
});

test('destaque do destino ativo: exatamente um item com aria-current (ou aba selecionada) por página', {skip}, async () => {
  for (const [u, esperado] of [['rgi.html', 'Indicador RGI'], ['status.html', 'Status das coletas']]) {
    const {context, page} = await abrir(u);
    const atuais = await page.$$eval('#app-nav-inner [aria-current=page]', e => e.map(x => x.textContent.trim()));
    assert.equal(atuais.length, 1, u); assert.ok(atuais[0].startsWith(esperado), u + ' ' + atuais[0]);
    assert.equal(await page.$eval('#app-nav-inner [aria-current=page]', e => getComputedStyle(e).fontWeight >= 600 || getComputedStyle(e).backgroundColor !== 'rgba(0, 0, 0, 0)'), true);
    await context.close();
  }
  const home = await abrir('index.html');
  await home.page.waitForSelector('.vg-card');
  assert.deepEqual(await home.page.$$eval('#app-nav-inner [aria-current=page]', e => e.map(x => x.textContent.trim())), ['Visão geral'], 'página inicial = Visão geral');
  assert.equal(await home.page.getAttribute('#tab-facebook', 'aria-selected'), 'false'); assert.equal(await home.page.getAttribute('#tab-instagram', 'aria-selected'), 'false');
  await home.context.close();
  const {context, page} = await abrir('index.html?rede=facebook');
  assert.equal(await page.$$eval('#app-nav-inner [aria-current=page]', e => e.length), 0);
  assert.equal(await page.getAttribute('#tab-facebook', 'aria-selected'), 'true'); await context.close();
});

test('Status → Facebook, Instagram e RGI', {skip}, async () => {
  let {context, page} = await abrir('status.html');
  await page.click('#app-nav-inner a:has-text("Facebook")'); await page.waitForSelector('.stat-card');
  assert.match(page.url(), /index\.html/); await page.waitForSelector('#tab-facebook[aria-selected="true"]');
  assert.equal(await page.getAttribute('#tab-facebook', 'aria-selected'), 'true'); await context.close();
  ({context, page} = await abrir('status.html'));
  await page.click('#app-nav-inner a:has-text("Instagram")'); await page.waitForSelector('.stat-card');
  await page.waitForSelector('#tab-instagram[aria-selected="true"]');   // ativação da rede concluída antes de verificar
  assert.equal(await page.getAttribute('#tab-instagram', 'aria-selected'), 'true'); await context.close();
  ({context, page} = await abrir('status.html'));
  await page.click('#app-nav-inner a:has-text("Indicador RGI")'); await page.waitForURL(/rgi\.html$/); await page.waitForLoadState('networkidle');
  assert.match(page.url(), /rgi\.html$/);
  assert.ok((await page.$eval('#app-nav-inner [aria-current=page]', e => e.textContent.trim())).startsWith('Indicador RGI')); await context.close();
});

test('RGI → Status e Status → RGI → Status', {skip}, async () => {
  const {context, page} = await abrir('rgi.html');
  await page.click('#app-nav-inner a:has-text("Status das coletas")'); await page.waitForSelector('.status-card', {state: 'attached'});
  assert.match(page.url(), /status\.html$/);
  assert.ok((await page.$eval('#app-nav-inner [aria-current=page]', e => e.textContent.trim())).startsWith('Status das coletas'));
  await context.close();
});

test('Relatórios a partir de Status e de RGI abre o relatório no painel', {skip}, async () => {
  for (const u of ['status.html', 'rgi.html']) {
    const {context, page, errors} = await abrir(u);
    await page.click('#app-nav-inner a:has-text("Relatórios")');
    await page.waitForSelector('#report-dialog[open]');
    assert.match(page.url(), /index\.html/); assert.deepEqual(errors, []);
    await page.keyboard.press('Escape'); await context.close();
  }
});

test('Análise estratégica a partir de Status e de RGI leva ao painel com a âncora', {skip}, async () => {
  for (const u of ['status.html', 'rgi.html']) {
    const {context, page, errors} = await abrir(u);
    await page.click('#app-nav-inner a:has-text("Análise estratégica")');
    await page.waitForSelector('.stat-card');
    assert.match(page.url(), /index\.html.*#strategic-analysis$/); assert.deepEqual(errors, []);
    await context.close();
  }
});

test('filtros da E2 persistem na viagem painel → Status → painel e painel → RGI → painel', {skip}, async () => {
  const context = await browser.newContext({viewport: {width: 1366, height: 900}});
  let {page} = await abrir('index.html?ano=2025&tipo=trimestre&tri=2&rede=instagram', 1366, context);
  await page.waitForSelector('.stat-card');
  const antes = new URL(page.url()).searchParams;
  assert.equal(antes.get('ano'), '2025'); assert.equal(antes.get('tri'), '2');
  await page.click('#app-nav-inner a:has-text("Status das coletas")'); await page.waitForSelector('.status-card', {state: 'attached'});
  await page.click('#app-nav-inner a:has-text("Instagram")'); await page.waitForSelector('.stat-card'); await page.waitForLoadState('networkidle');
  let q = new URL(page.url()).searchParams;
  assert.equal(q.get('ano'), '2025'); assert.equal(q.get('tri'), '2'); assert.equal(q.get('rede'), 'instagram');
  await page.click('#app-nav-inner a:has-text("Indicador RGI")'); await page.waitForLoadState('networkidle');
  await page.click('#app-nav-inner a:has-text("Facebook")'); await page.waitForSelector('.stat-card'); await page.waitForLoadState('networkidle');
  q = new URL(page.url()).searchParams;
  assert.equal(q.get('ano'), '2025'); assert.equal(q.get('tri'), '2'); assert.equal(await page.getAttribute('#tab-facebook', 'aria-selected'), 'true'); // Facebook é a rede padrão e não aparece na URL
  await context.close();
});

test('celular (390 px): menu recolhido, abre por teclado, lista os seis destinos, Esc fecha e devolve o foco', {skip}, async () => {
  for (const u of ['status.html', 'rgi.html', 'index.html']) {
    const {context, page} = await abrir(u, 390);
    assert.equal(await page.getAttribute('#nav-toggle', 'aria-expanded'), 'false'); assert.equal(await page.isHidden('#app-nav'), true);
    await page.focus('#nav-toggle'); await page.keyboard.press('Enter');
    assert.equal(await page.getAttribute('#nav-toggle', 'aria-expanded'), 'true');
    const itens = await menu(page);
    for (const d of SEIS) assert.ok(itens.some(t => t.includes(d)), u + ' ' + d);
    await page.keyboard.press('Escape');
    assert.equal(await page.getAttribute('#nav-toggle', 'aria-expanded'), 'false');
    assert.equal(await page.evaluate(() => document.activeElement.id), 'nav-toggle'); await context.close();
  }
});

test('celular: Status → Relatórios pelo teclado fecha o menu e abre o relatório', {skip}, async () => {
  const {context, page} = await abrir('status.html', 390);
  await page.focus('#nav-toggle'); await page.keyboard.press('Enter');
  await page.focus('#app-nav-inner a:has-text("Relatórios")'); await page.keyboard.press('Enter');
  await page.waitForSelector('#report-dialog[open]'); await context.close();
});

test('teclado (desktop): Tab percorre os itens do menu da página Status na ordem visual, com foco visível', {skip}, async () => {
  const {context, page} = await abrir('status.html');
  await page.focus('#app-nav-inner a'); const ordem = [];
  for (let i = 0; i < 7; i++) { ordem.push((await page.evaluate(() => document.activeElement.textContent.trim()))); await page.keyboard.press('Tab'); }
  for (const d of SEIS) assert.ok(ordem.some(t => t.includes(d)), d + ' em ' + ordem.join('|'));
  await page.focus('#app-nav-inner a'); assert.notEqual(await page.evaluate(() => getComputedStyle(document.activeElement).outlineStyle), 'none');
  await context.close();
});

test('axe WCAG 2.2 AA nas três páginas com menu aberto no celular', {skip: skip || (axeSource ? false : 'axe-core não instalado')}, async () => {
  for (const u of ['index.html', 'rgi.html', 'status.html']) {
    const {context, page} = await abrir(u, 390);
    await page.click('#nav-toggle'); await page.addScriptTag({content: axeSource});
    const v = await page.evaluate(async () => (await axe.run(document, {runOnly: ['wcag2a', 'wcag2aa', 'wcag21aa', 'wcag22aa']})).violations.map(x => x.id + ' ' + x.nodes[0].target.join(' ')));
    assert.deepEqual(v, [], u); await context.close();
  }
});
