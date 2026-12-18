'use strict';
// E2 — filtros unificados e comparações no navegador: persistência, URL compartilhável, troca de rede,
// regras de bloqueio, paridade sem comparação, 8 larguras, teclado e axe. Offline (Supabase interceptado).
// Os valores esperados usam apenas trimestres consolidados (imutáveis). Executar: node --test tests/browser/*.cjs
const {test, before, after} = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs'), path = require('node:path'), http = require('node:http');
let chromium, axeSource = null;
try { ({chromium} = require('playwright')); } catch (_) { chromium = null; }
try { axeSource = fs.readFileSync(require.resolve('axe-core/axe.min.js'), 'utf8'); } catch (_) { axeSource = null; }
const skip = chromium ? false : 'playwright não instalado (npm i playwright)';
const ROOT = path.join(__dirname, '..', '..');
const TYPES = {'.html': 'text/html; charset=utf-8', '.js': 'text/javascript', '.css': 'text/css', '.json': 'application/json', '.png': 'image/png'};
const WIDTHS = [320, 375, 390, 412, 768, 1024, 1366, 1920];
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

async function open(width, url = 'index.html?rede=facebook', {today, context: reuse} = {}) {
  const context = reuse || await browser.newContext({viewport: {width, height: width < 600 ? 800 : 900}});
  if (today) await context.clock.setFixedTime(new Date(today + 'T12:00:00-03:00'));
  const page = await context.newPage(), errors = [];
  page.on('pageerror', e => errors.push(e.message));
  await page.route(/supabase\.co/, r => r.fulfill({status: 200, contentType: 'application/json', headers: {'access-control-allow-origin': '*'}, body: '[]'}));
  await page.route(/fonts\.(googleapis|gstatic)\.com/, r => r.abort());
  await page.goto(base + url, {waitUntil: 'networkidle'});
  await page.waitForSelector('.stat-card');
  return {context, page, errors};
}
const cards = page => page.$$eval('.stat-card', els => Object.fromEntries(els.map(e => [e.querySelector('.stat-title').textContent.trim(), e.querySelector('.stat-value').textContent.trim()])));
const query = page => page.evaluate(() => location.search);
const panel = page => page.evaluate(() => document.getElementById('period-comparison')?.innerText.replace(/\s+/g, ' ') ?? null);
const visible = (page, id) => page.evaluate(i => { const e = document.getElementById(i); return !!e && !e.closest('[hidden]') && getComputedStyle(e.closest('label') || e).display !== 'none'; }, id);
const Q3 = '?ano=2026&tipo=trimestre&tri=3';
const rowOf = (text, name) => { const m = text.match(new RegExp(name + ' ([\\d.]+) ([\\d.]+) ([−+][\\d.]+) ([−+][\\d,]+%)')); return m && m.slice(1); };

test('barra de filtros: controles pertinentes ao tipo de período', {skip}, async () => {
  const {context, page} = await open(1366, 'index.html' + Q3);
  assert.deepEqual(await Promise.all(['year-select', 'period-type', 'period-select', 'month-select', 'compare-select'].map(i => visible(page, i))), [true, true, true, false, true]);
  await page.selectOption('#period-type', 'month');
  await page.waitForFunction(() => document.getElementById('month-select').options.length === 3);
  assert.equal(await visible(page, 'month-select'), true);
  assert.deepEqual(await page.$$eval('#month-select option', o => o.map(x => x.value)), ['7', '8', '9']);
  await page.selectOption('#period-type', 'year');
  await page.waitForFunction(() => document.getElementById('period-select').closest('label').hidden);
  assert.equal(await visible(page, 'period-select'), false);
  assert.equal(await visible(page, 'month-select'), false);
  assert.match(await page.textContent('#filters-selection'), /Período selecionado: 2026 \(01\/01\/2026 a 31\/12\/2026\)/);
  assert.equal(await page.$eval('#year-select', e => [...e.options].some(o => Number(o.value) < 2025)), false);
  await context.close();
});

test('URL compartilhável: filtros refletidos na URL e restaurados em outra sessão', {skip}, async () => {
  const {context, page} = await open(1366, 'index.html' + Q3);
  await page.selectOption('#compare-select', 'anterior');
  await page.selectOption('#period-type', 'month');
  await page.selectOption('#month-select', '8');
  await page.waitForFunction(() => location.search.includes('mes=8'));
  const url = await query(page);
  assert.equal(url, '?ano=2026&tipo=mes&tri=3&mes=8&comparar=anterior');
  const text = await page.textContent('#filters-selection');
  const other = await open(1366, 'index.html' + url);
  assert.equal(await other.page.inputValue('#period-type'), 'month');
  assert.equal(await other.page.inputValue('#month-select'), '8');
  assert.equal(await other.page.inputValue('#compare-select'), 'anterior');
  assert.equal(await other.page.textContent('#filters-selection'), text);
  assert.equal(await query(other.page), url);
  await other.context.close(); await context.close();
});

test('URL antiga ?rede=instagram segue válida e valores inválidos/2024 são ignorados', {skip}, async () => {
  let {context, page} = await open(1366, 'index.html?rede=instagram');
  assert.equal(await page.getAttribute('#tab-instagram', 'aria-selected'), 'true');
  await page.waitForFunction(() => location.search.includes('rede=instagram'));
  await context.close();
  for (const [q, comparar] of [['?ano=2024&tipo=trimestre&tri=1&comparar=anterior', 'anterior'], ['?ano=2026&tipo=semana&tri=9&comparar=2024&formato=xyz', 'nenhuma'], ['?year=2024&quarter=1&periodo=2024Q1', 'nenhuma']]) {
    ({context, page} = await open(1366, 'index.html' + q));
    assert.notEqual(await page.inputValue('#year-select'), '2024', q);
    assert.equal(await page.inputValue('#compare-select'), comparar, q);
    assert.doesNotMatch(await page.evaluate(() => document.querySelector('.filter-bar').innerText + document.getElementById('period-status').innerText), /2024/, q);
    assert.equal(await page.evaluate(() => /2024/.test(location.search)), false, q);
    await context.close();
  }
});

test('troca Facebook↔Instagram preserva ano, período, tipo, comparação e formato quando compatíveis', {skip}, async () => {
  const {context, page} = await open(1366, 'index.html?ano=2026&tipo=mes&tri=1&mes=3&comparar=ano-anterior&formato=image');
  assert.equal(await page.inputValue('#format-select'), 'image');
  await page.click('#tab-instagram'); await page.waitForSelector('#tab-instagram[aria-selected=true]');
  await page.waitForFunction(() => location.search.includes('rede=instagram'));
  assert.equal(await page.inputValue('#year-select'), '2026');
  assert.equal(await page.inputValue('#period-type'), 'month');
  assert.equal(await page.inputValue('#month-select'), '3');
  assert.equal(await page.inputValue('#compare-select'), 'ano-anterior');
  assert.equal(await page.inputValue('#format-select'), 'image');
  assert.match(await panel(page), /Março de 2026/);
  assert.match(await panel(page), /Mar\/2025/);
  await page.click('#tab-facebook'); await page.waitForSelector('#tab-facebook[aria-selected=true]');
  await page.waitForFunction(() => !location.search.includes('rede='));
  assert.equal(await page.inputValue('#month-select'), '3');
  assert.equal(await page.inputValue('#compare-select'), 'ano-anterior');
  await context.close();
});

test('formato indisponível na outra rede é desmarcado com aviso (sem selecionar algo incompatível)', {skip}, async () => {
  const {context, page} = await open(1366, 'index.html' + Q3 + '&rede=instagram');
  const options = await page.$$eval('#format-select option', o => o.map(x => x.value));
  assert.ok(options.includes('reel') && options[0] === 'all');
  await page.selectOption('#format-select', 'carousel');
  await page.waitForFunction(() => location.search.includes('formato=carousel'));
  await page.click('#tab-facebook'); await page.waitForSelector('#tab-facebook[aria-selected=true]');
  const fb = await page.$$eval('#format-select option', o => o.map(x => x.value));
  if (fb.includes('carousel')) assert.equal(await page.inputValue('#format-select'), 'carousel');
  else { assert.equal(await page.inputValue('#format-select'), 'all'); assert.match(await page.textContent('#filters-selection'), /filtro de formato foi desmarcado/); }
  await context.close();
});

test('seleção volta após visitar outra página (RGI) e retornar pelo menu', {skip}, async () => {
  const {context, page} = await open(1366, 'index.html?ano=2025&tipo=trimestre&tri=2&comparar=anterior');
  await page.click('#app-nav [href="rgi.html"]'); await page.waitForURL(/rgi\.html/);
  await page.click('#app-nav [href="index.html?rede=facebook"]'); await page.waitForSelector('.stat-card');
  assert.equal(await page.inputValue('#year-select'), '2025');
  assert.equal(await page.inputValue('#period-select'), '2');
  assert.equal(await page.inputValue('#compare-select'), 'anterior');
  assert.equal(await query(page), '?ano=2025&tipo=trimestre&tri=2&comparar=anterior');
  await context.close();
});

test('limpar filtros restaura período atual, tipo trimestral, sem formato e sem comparação', {skip}, async () => {
  const {context, page} = await open(1366, 'index.html?ano=2025&tipo=mes&tri=1&mes=2&comparar=anterior');
  await page.click('#filters-reset');
  await page.waitForFunction(() => document.getElementById('compare-select').value === 'nenhuma');
  assert.equal(await page.inputValue('#period-type'), 'quarter');
  assert.equal(await page.inputValue('#format-select'), 'all');
  assert.equal(await panel(page), null);
  const today = await page.evaluate(() => new Date().getFullYear());
  assert.equal(await page.inputValue('#year-select'), String(today));
  await context.close();
});

test('sem comparação: nenhum painel novo é criado e o painel histórico original permanece', {skip}, async () => {
  const {context, page} = await open(1366, 'index.html' + Q3);
  assert.equal(await panel(page), null);
  assert.equal(await page.$('.historical-comparison') !== null, true);
  await context.close();
});

test('comparações com dados reais: T3 vs T2, T3 vs T3/2025, ambos períodos identificados e consistentes com os cartões', {skip}, async () => {
  let {context, page} = await open(1366, 'index.html' + Q3 + '&comparar=anterior');
  let text = await panel(page);
  assert.match(text, /2026 T3 selecionado/); assert.match(text, /2026 T2 comparação/);
  assert.match(text, /01\/07\/2026 a 30\/09\/2026/); assert.match(text, /01\/04\/2026 a 30\/06\/2026/);
  assert.deepEqual(rowOf(text, 'Postagens'), ['45', '84', '−39', '−46,4%']);
  assert.deepEqual(rowOf(text, 'Visualizações'), ['24.253', '70.892', '−46.639', '−65,8%']);
  const c = await cards(page);
  assert.equal(c.Postagens, '45'); assert.equal(c['Visualizações'], '24.253'); // paridade com os cartões
  await page.selectOption('#compare-select', 'ano-anterior');
  await page.waitForFunction(() => /2025 T3 comparação/.test((document.getElementById('period-comparison')?.innerText || '').replace(/\s+/g, ' ')));
  text = await panel(page);
  assert.deepEqual(rowOf(text, 'Postagens'), ['45', '113', '−68', '−60,2%']);
  assert.match(text, /01\/07\/2025 a 30\/09\/2025/);
  await context.close();
});

test('mês: março/2026 vs fevereiro/2026 e vs março/2025 (meses de tamanhos diferentes)', {skip}, async () => {
  const {context, page} = await open(1366, 'index.html?ano=2026&tipo=mes&tri=1&mes=3&comparar=anterior');
  let text = await panel(page);
  assert.match(text, /Fevereiro de 2026 Calendário: 01\/02\/2026 a 28\/02\/2026 \(28 dias\)/);
  assert.match(text, /Março de 2026 Calendário: 01\/03\/2026 a 31\/03\/2026 \(31 dias\)/);
  await page.selectOption('#compare-select', 'ano-anterior');
  await page.waitForFunction(() => /Mar\/2025 comparação/.test((document.getElementById('period-comparison')?.innerText || '').replace(/\s+/g, ' ')));
  assert.match(await panel(page), /Março de 2025 Calendário: 01\/03\/2025 a 31\/03\/2025/);
  await context.close();
});

test('2024 jamais é base: 2025 (trimestre, mês e ano) tem comparação bloqueada com o motivo', {skip}, async () => {
  for (const q of ['?ano=2025&tipo=trimestre&tri=1&comparar=ano-anterior', '?ano=2025&tipo=trimestre&tri=1&comparar=anterior', '?ano=2025&tipo=mes&tri=1&mes=1&comparar=anterior', '?ano=2025&tipo=ano&comparar=ano-anterior']) {
    const {context, page} = await open(1366, 'index.html' + q);
    const text = await panel(page);
    assert.match(text, /Comparação indisponível/, q);
    assert.match(text, /anterior a 2025, fora do recorte institucional|ainda está em andamento/, q);
    assert.doesNotMatch(text, /2024/, q);
    assert.equal((await page.$$eval('#period-comparison thead th', e => e.map(x => x.innerText))).some(x => /Variação/.test(x)), false, q);
    await context.close();
  }
});

test('período em andamento: comparação bloqueada, datas observadas, dias decorridos e cobertura separados', {skip}, async () => {
  const {context, page} = await open(1366, 'index.html?ano=2026&tipo=trimestre&tri=4&comparar=anterior', {today: '2026-12-18'});
  const text = await panel(page);
  assert.match(text, /Comparação indisponível/);
  assert.match(text, /ainda está em andamento/);
  assert.match(text, /Tempo transcorrido: 79 de 92 dias \(calendário; não é cobertura de dados\)/);
  assert.match(text, /Observado: 01\/10\/2026 a \d\d\/12\/2026/);
  assert.match(text, /\d+ de \d+ registros com valor informado/); // cobertura dos valores, distinta do tempo transcorrido
  assert.match(text, /Inventário: completude não verificada/);
  assert.match(text, /metodologia ainda não aprovada/);
  assert.doesNotMatch(text, /Variação %\b.*[−+]\d/);
  assert.match(await page.textContent('#filters-selection'), /Tempo transcorrido: 79 de 92 dias/);
  await context.close();
});

test('anos futuros e virada de ano: 2026 completo × 2025 passa a ser comparável em 2027; 2027 aparece sem dados', {skip}, async () => {
  const {context, page} = await open(1366, 'index.html?ano=2026&tipo=ano&comparar=ano-anterior', {today: '2027-02-10'});
  const years = await page.$$eval('#year-select option', o => o.map(x => x.value));
  assert.ok(years.includes('2027') && years.includes('2026') && years.includes('2025') && !years.includes('2024'));
  const text = await panel(page);
  assert.match(text, /2025 comparação/); assert.match(text, /2026 selecionado/);
  assert.match(text, /PERÍODO DE COMPARAÇÃO 2025 Calendário: 01\/01\/2025 a 31\/12\/2025 \(365 dias\)/);
  assert.match(text, /Variação %/);
  await page.selectOption('#year-select', '2027');
  await page.waitForFunction(() => document.getElementById('year-select').value === '2027');
  assert.equal(await query(page).then(q => q.includes('ano=2027')), true);
  await context.close();
});

test('ano bissexto: fevereiro de 2028 tem 29 dias e 2028 tem 366 (via módulo no navegador)', {skip}, async () => {
  const {context, page} = await open(1366);
  const r = await page.evaluate(() => [PERIODOS.totalDias(PERIODOS.criar('mes', 2028, 2)), PERIODOS.totalDias(PERIODOS.criar('ano', 2028)), PERIODOS.totalDias(PERIODOS.criar('mes', 2026, 2))]);
  assert.deepEqual(r, [29, 366, 28]);
  await context.close();
});

test('exportação e relatório herdam os filtros selecionados', {skip}, async () => {
  const {context, page} = await open(1366, 'index.html?ano=2026&tipo=mes&tri=1&mes=3&rede=instagram&formato=reel');
  await page.click('#btnExport'); await page.waitForSelector('#export-dialog[open]');
  assert.equal(await page.inputValue('#export-period'), 'month');
  assert.equal(await page.inputValue('#export-year'), '2026');
  assert.equal(await page.inputValue('#export-month'), '3');
  assert.equal(await page.inputValue('#export-network'), 'instagram');
  assert.equal(await page.inputValue('#export-content'), 'reel');
  const status = await page.textContent('#export-status');
  const n = Number(status.match(/^([\d.]+) postagens/)[1].replace(/\./g, ''));
  assert.ok(n > 0);
  const filtered = Number((await cards(page))['Postagens'].replace(/\D/g, ''));
  assert.equal(n, filtered, 'a exportação tem o mesmo número de registros dos cartões com o mesmo filtro');
  await page.selectOption('#export-content', 'all');
  await page.waitForFunction(old => document.getElementById('export-status').textContent !== old, status);
  await page.keyboard.press('Escape');
  await page.click('#btnReport'); await page.waitForSelector('#report-dialog[open]');
  assert.equal(await page.inputValue('#report-period'), 'month');
  assert.equal(await page.inputValue('#report-month'), '3');
  await context.close();
});

test('exportação anual respeita o tipo de período anual selecionado', {skip}, async () => {
  const {context, page} = await open(1366, 'index.html?ano=2025&tipo=ano');
  await page.click('#btnExport'); await page.waitForSelector('#export-dialog[open]');
  assert.equal(await page.inputValue('#export-period'), 'year');
  assert.match(await page.textContent('#export-status'), /527 postagens/);
  const [download] = await Promise.all([page.waitForEvent('download'), page.click('#export-submit')]);
  assert.match(download.suggestedFilename(), /^unifesspa-both-2025-anual\.xlsx$|^unifesspa-.*-2025-anual\.xlsx$/);
  await context.close();
});

test('tipo anual: gráfico mensal com 12 meses e seções por trimestre ocultas com aviso de escopo', {skip}, async () => {
  const {context, page} = await open(1366, 'index.html?ano=2025&tipo=ano');
  assert.equal(await page.$$eval('.monthly-bars .chart-point, .monthly-bars text', e => e.length) > 0, true);
  assert.equal(await page.$eval('#strategic-analysis', e => e.hidden), true);
  assert.equal(await page.$('.historical-comparison'), null);
  assert.equal((await cards(page)).Postagens, '527');
  await context.close();
});

for (const w of WIDTHS) test(`sem rolagem horizontal com filtros e comparação em ${w}px`, {skip}, async () => {
  const {context, page, errors} = await open(w, 'index.html' + Q3 + '&comparar=ano-anterior&rede=instagram');
  assert.deepEqual(errors, []);
  const m = await page.evaluate(() => ({sw: document.documentElement.scrollWidth, cw: document.documentElement.clientWidth}));
  assert.ok(m.sw <= m.cw, `scrollWidth ${m.sw} > ${m.cw}`);
  const bar = await page.$eval('#filter-bar', e => { const r = e.getBoundingClientRect(); return [r.left, r.right, innerWidth]; });
  assert.ok(bar[0] >= 0 && bar[1] <= bar[2] + 1, 'barra de filtros dentro da janela');
  await context.close();
});

test('celular: filtros recolhíveis por botão com aria-expanded e teclado', {skip}, async () => {
  const {context, page} = await open(390, 'index.html' + Q3);
  const toggle = page.locator('#filters-toggle');
  assert.equal(await toggle.isVisible(), true);
  assert.equal(await toggle.getAttribute('aria-expanded'), 'true');
  await toggle.focus(); await page.keyboard.press('Enter');
  assert.equal(await toggle.getAttribute('aria-expanded'), 'false');
  assert.equal(await page.locator('#year-select').isVisible(), false);
  assert.equal(await page.locator('#filters-selection').isVisible(), true, 'resumo do período continua visível recolhido');
  await page.keyboard.press('Space');
  assert.equal(await toggle.getAttribute('aria-expanded'), 'true');
  assert.equal(await page.locator('#year-select').isVisible(), true);
  await context.close();
  const wide = await open(1366, 'index.html' + Q3);
  assert.equal(await wide.page.locator('#filters-toggle').isVisible(), false);
  assert.equal(await wide.page.locator('#year-select').isVisible(), true);
  await wide.context.close();
});

test('teclado: Tab percorre os filtros em ordem e alterar o tipo mantém o foco no controle', {skip}, async () => {
  const {context, page} = await open(1366, 'index.html' + Q3);
  await page.focus('#year-select');
  const order = [];
  for (let i = 0; i < 5; i++) { await page.keyboard.press('Tab'); order.push(await page.evaluate(() => document.activeElement.id)); }
  assert.deepEqual(order, ['period-type', 'period-select', 'format-select', 'compare-select', 'filters-reset']);
  await page.focus('#period-type');
  await page.keyboard.press('ArrowDown'); // Trimestral → Mensal
  await page.waitForFunction(() => document.getElementById('period-type').value === 'month');
  assert.equal(await page.evaluate(() => document.activeElement.id), 'period-type');
  await context.close();
});

for (const w of [1366, 390]) test(`acessibilidade: axe WCAG 2.2 AA com filtros e comparação em ${w}px`, {skip: skip || (axeSource ? false : 'axe-core não instalado')}, async () => {
  for (const q of [Q3 + '&comparar=anterior', '?ano=2026&tipo=trimestre&tri=4&comparar=anterior', '?ano=2025&tipo=ano&comparar=ano-anterior&rede=instagram']) {
    const {context, page} = await open(w, 'index.html' + q);
    await page.evaluate(axeSource);
    const out = await page.evaluate(() => axe.run(document, {runOnly: {type: 'tag', values: ['wcag2a', 'wcag2aa', 'wcag21aa', 'wcag22aa']}}));
    assert.deepEqual(out.violations.map(v => v.id + ' ' + v.nodes.map(n => n.target.join(' ')).join('|')), [], q);
    await context.close();
  }
});
