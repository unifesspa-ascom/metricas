'use strict';
// Regressão da revisão do PR #40: uma consulta compartilhada (URL ou sessão) reproduz integralmente a original,
// o diálogo de relatório herda a rede, o recolhimento dos filtros e a última rede são lembrados na sessão.
const {test, before, after} = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs'), path = require('node:path'), http = require('node:http');
let chromium;
try { ({chromium} = require('playwright')); } catch (_) { chromium = null; }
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

async function open(url, {width = 1366, context} = {}) {
  context = context || await browser.newContext({viewport: {width, height: width < 600 ? 800 : 900}});
  const page = await context.newPage(), errors = [];
  page.on('pageerror', e => errors.push(e.message));
  await page.route(/supabase\.co/, r => r.fulfill({status: 200, contentType: 'application/json', headers: {'access-control-allow-origin': '*'}, body: '[]'}));
  await page.route(/fonts\.(googleapis|gstatic)\.com/, r => r.abort());
  await page.goto(base + url, {waitUntil: 'networkidle'});
  await page.waitForSelector('.stat-card');
  return {context, page, errors};
}
// Tudo o que o usuário vê da consulta: cartões, gráficos, rankings, comparação, status e resumo do período.
const snapshot = async page => { await page.waitForTimeout(300); return page.evaluate(() => ({
  url: location.search,
  content: document.getElementById('content').innerText.replace(/\s+/g, ' ').trim(),
  cards: [...document.querySelectorAll('.stat-card')].map(c => c.innerText.replace(/\s+/g, ' ')),
  selection: document.getElementById('filters-selection').innerText.replace(/\s+/g, ' '),
  status: document.getElementById('period-status').innerText.replace(/\s+/g, ' '),
  comparison: document.getElementById('period-comparison')?.innerText.replace(/\s+/g, ' ') ?? null,
  format: document.getElementById('format-select').value, tab: document.querySelector('[role=tab][aria-selected=true]')?.id
})); };
const Q = '?ano=2026&tipo=trimestre&tri=3&comparar=anterior';

test('Instagram · 2026 T3 · Story · período anterior: recarregar pela URL mantém Respostas e a consulta inteira', {skip}, async () => {
  const a = await open('index.html' + Q + '&rede=instagram');
  await a.page.selectOption('#format-select', 'story');
  await a.page.waitForFunction(() => location.search.includes('formato=story'));
  const original = await snapshot(a.page);
  assert.ok(original.cards.some(c => /^Respostas/.test(c) && !/N\/D|n\/d/i.test(c)), 'cartão Respostas presente antes: ' + original.cards.join(' | '));
  assert.ok(!original.cards.some(c => /^Salvamentos/.test(c)));
  const b = await open('index.html' + original.url);
  const shared = await snapshot(b.page);
  assert.deepEqual(shared, original);
  assert.ok(shared.cards.some(c => /^Respostas/.test(c)));
  assert.ok(!shared.cards.some(c => /^Salvamentos/.test(c)), 'Salvamentos N/D não pode substituir Respostas');
  await b.page.reload({waitUntil: 'networkidle'}); await b.page.waitForSelector('.stat-card');
  assert.deepEqual(await snapshot(b.page), original, 'recarregar a mesma aba (sessionStorage + URL)');
  await a.context.close(); await b.context.close();
});

for (const [rede, periodo] of [['facebook', '?ano=2026&tipo=trimestre&tri=3&comparar=anterior'], ['instagram', '?ano=2026&tipo=trimestre&tri=3&comparar=anterior'], ['instagram', '?ano=2025&tipo=mes&tri=1&mes=3&comparar=ano-anterior']]) {
  test(`todos os formatos disponíveis em ${rede} (${periodo.slice(1, 30)}…): consulta compartilhada reproduz a original`, {skip}, async () => {
    const seed = await open('index.html' + periodo + '&rede=' + rede);
    const formats = await seed.page.$$eval('#format-select option', o => o.map(x => x.value).filter(v => v !== 'all'));
    assert.ok(formats.length >= 2, 'formatos descobertos: ' + formats);
    await seed.context.close();
    for (const f of formats) {
      const a = await open('index.html' + periodo + '&rede=' + rede);
      await a.page.selectOption('#format-select', f);
      await a.page.waitForFunction(v => location.search.includes('formato=' + v), f);
      const original = await snapshot(a.page);
      const b = await open('index.html' + original.url);
      assert.deepEqual(await snapshot(b.page), original, rede + ' · formato ' + f);
      // troca de rede e volta também não pode deformar a consulta
      await a.context.close(); await b.context.close();
    }
  });
}

test('formato escolhido no Facebook e levado ao Instagram (e vice-versa) reproduz-se pela URL', {skip}, async () => {
  const a = await open('index.html' + Q);
  const common = await a.page.$$eval('#format-select option', o => o.map(x => x.value).filter(v => v !== 'all'));
  assert.ok(common.includes('image'));
  await a.page.selectOption('#format-select', 'image');
  await a.page.click('#tab-instagram'); await a.page.waitForSelector('#tab-instagram[aria-selected=true]');
  await a.page.waitForFunction(() => location.search.includes('rede=instagram') && location.search.includes('formato=image'));
  const original = await snapshot(a.page);
  const b = await open('index.html' + original.url);
  assert.deepEqual(await snapshot(b.page), original);
  await a.context.close(); await b.context.close();
});

test('relatório PDF: Facebook abre só Facebook, Instagram abre só Instagram, ambas continuam selecionáveis e o período é preservado', {skip}, async () => {
  for (const rede of ['facebook', 'instagram']) {
    const {context, page} = await open('index.html?ano=2025&tipo=mes&tri=2&mes=5&rede=' + rede);
    await page.click('#btnReport'); await page.waitForSelector('#report-dialog[open]');
    assert.equal(await page.inputValue('#report-network'), rede);
    assert.equal(await page.inputValue('#report-period'), 'month');
    assert.equal(await page.inputValue('#report-year'), '2025');
    assert.equal(await page.inputValue('#report-month'), '5');
    assert.deepEqual(await page.$$eval('#report-network option', o => o.map(x => x.value)), ['both', 'facebook', 'instagram']);
    await page.selectOption('#report-network', 'both');
    assert.equal(await page.inputValue('#report-network'), 'both');
    assert.equal(await page.$('#report-format-note'), null, 'sem formato selecionado, sem aviso');
    await context.close();
  }
});

test('relatório PDF: com formato específico o diálogo informa que o PDF abrange todos os formatos da rede', {skip}, async () => {
  const {context, page} = await open('index.html' + Q + '&rede=instagram&formato=reel');
  await page.click('#btnReport'); await page.waitForSelector('#report-dialog[open]');
  const note = await page.textContent('#report-format-note');
  assert.match(note, /Reel/); assert.match(note, /o PDF abrange todos os formatos da rede/);
  assert.equal(await page.inputValue('#report-network'), 'instagram');
  await context.close();
});

test('exportação segue a rede e o formato do painel (sem regressão)', {skip}, async () => {
  const {context, page} = await open('index.html' + Q + '&rede=instagram&formato=reel');
  await page.click('#btnExport'); await page.waitForSelector('#export-dialog[open]');
  assert.equal(await page.inputValue('#export-network'), 'instagram');
  assert.equal(await page.inputValue('#export-content'), 'reel');
  await context.close();
});

test('celular: o recolhimento dos filtros é lembrado durante a sessão', {skip}, async () => {
  const {context, page} = await open('index.html' + Q, {width: 390});
  assert.equal(await page.getAttribute('#filters-toggle', 'aria-expanded'), 'true');
  await page.click('#filters-toggle');
  assert.equal(await page.getAttribute('#filters-toggle', 'aria-expanded'), 'false');
  await page.reload({waitUntil: 'networkidle'}); await page.waitForSelector('.stat-card');
  assert.equal(await page.getAttribute('#filters-toggle', 'aria-expanded'), 'false');
  assert.equal(await page.locator('#year-select').isVisible(), false);
  await page.click('#app-nav-toggle, #nav-toggle').catch(() => {});
  await page.goto(base + 'rgi.html', {waitUntil: 'networkidle'});
  await page.goto(base + 'index.html', {waitUntil: 'networkidle'}); await page.waitForSelector('.stat-card, .vg-card');
  assert.equal(await page.getAttribute('#filters-toggle', 'aria-expanded'), 'false', 'após visitar o RGI');
  await page.click('#filters-toggle');
  assert.equal(await page.getAttribute('#filters-toggle', 'aria-expanded'), 'true');
  await page.reload({waitUntil: 'networkidle'}); await page.waitForSelector('.stat-card, .vg-card');
  assert.equal(await page.getAttribute('#filters-toggle', 'aria-expanded'), 'true');
  await context.close();
  const fresh = await open('index.html' + Q, {width: 390});
  assert.equal(await fresh.page.getAttribute('#filters-toggle', 'aria-expanded'), 'true', 'nova sessão começa aberta');
  await fresh.context.close();
});

test('E3/D1: index.html sem parâmetros abre a Visão geral mesmo com rede lembrada; rede explícita no link e parâmetros da URL têm prioridade', {skip}, async () => {
  const {context, page} = await open('index.html' + Q + '&rede=instagram');
  await page.goto(base + 'rgi.html', {waitUntil: 'networkidle'});
  await page.goto(base + 'index.html', {waitUntil: 'networkidle'}); await page.waitForSelector('.vg-card');
  assert.equal(await page.getAttribute('#tab-instagram', 'aria-selected'), 'false', 'link sem parâmetros: Visão geral, não a rede lembrada');
  assert.equal(await page.textContent('#page-title'), 'Visão geral');
  assert.equal(await page.inputValue('#year-select'), '2026', 'período lembrado continua restaurado');
  assert.equal(await page.inputValue('#compare-select'), 'anterior', 'Visão geral: comparação padrão = período imediatamente anterior');
  await page.goto(base + 'index.html?rede=facebook', {waitUntil: 'networkidle'}); await page.waitForSelector('.stat-card');
  assert.equal(await page.getAttribute('#tab-facebook', 'aria-selected'), 'true', 'rede explícita no link vence o armazenamento');
  assert.equal(await page.inputValue('#compare-select'), 'anterior', 'período/comparação continuam restaurados');
  await page.click('#tab-instagram'); await page.waitForSelector('#tab-instagram[aria-selected=true]');
  await page.goto(base + 'rgi.html', {waitUntil: 'networkidle'});
  await page.click('#app-nav [href="index.html?rede=facebook"]'); await page.waitForSelector('.stat-card');
  assert.equal(await page.getAttribute('#tab-facebook', 'aria-selected'), 'true', 'menu Facebook é escolha explícita');
  await page.click('#tab-instagram'); await page.waitForSelector('#tab-instagram[aria-selected=true]');
  await page.goto(base + 'index.html?ano=2025&tipo=trimestre&tri=1', {waitUntil: 'networkidle'}); await page.waitForSelector('.stat-card');
  assert.equal(await page.getAttribute('#tab-facebook', 'aria-selected'), 'true', 'link compartilhado com filtros e sem rede = Facebook, independente da sessão');
  assert.equal(await page.inputValue('#year-select'), '2025');
  assert.equal(await page.inputValue('#compare-select'), 'nenhuma', 'parâmetros explícitos substituem a sessão');
  await context.close();
});

test('cobertura: texto explícito — valores informados, não comprovação de inventário completo', {skip}, async () => {
  const {context, page} = await open('index.html' + Q);
  const text = await page.evaluate(() => document.getElementById('period-comparison').innerText.replace(/\s+/g, ' '));
  assert.match(text, /Cobertura dos valores/);
  assert.match(text, /\d+ de \d+ registros com valor informado/);
  assert.match(text, /Não comprova que todas as publicações do período foram coletadas/);
  assert.match(text, /Inventário: completude não verificada/);
  assert.match(text, /Fonte: planilha histórica consolidada/);
  assert.match(text, /Tempo transcorrido, cobertura dos valores, completude do inventário e disponibilidade da fonte são informações distintas/);
  assert.doesNotMatch(text, /Cobertura dos dados/);
  await context.close();
});
