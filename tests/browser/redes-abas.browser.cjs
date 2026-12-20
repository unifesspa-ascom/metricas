'use strict';
// E4 — páginas do Facebook e do Instagram em abas: estrutura, teclado, filtros da E2 preservados, seções de conta/audiência por aba,
// links diretos, acessibilidade (axe) e ausência de erros/pedidos inesperados.
// Offline: Supabase interceptado; relógio fixo (2026-12-18) para períodos encerrados × em andamento.
const {test, before, after} = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs'), path = require('node:path'), http = require('node:http');
let chromium, axeSource = null, fontDir = null;
try { ({chromium} = require('playwright')); } catch (_) { chromium = null; }
try { axeSource = fs.readFileSync(require.resolve('axe-core/axe.min.js'), 'utf8'); } catch (_) { axeSource = null; }
try { fontDir = path.join(path.dirname(require.resolve('@fontsource/montserrat/package.json')), 'files'); } catch (_) { fontDir = null; }
const skip = chromium ? false : 'playwright não instalado (npm i playwright)';
const ROOT = path.join(__dirname, '..', '..');
const TYPES = {'.html': 'text/html; charset=utf-8', '.js': 'text/javascript', '.css': 'text/css', '.json': 'application/json', '.png': 'image/png'};
const HOJE = '2026-12-18T15:00:00-03:00';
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

async function abrir(url, {width = 1366, relogio = HOJE, montserrat = false, bloquear = [], contexto} = {}) {
  const context = contexto || await browser.newContext({viewport: {width, height: width < 600 ? 800 : 900}});
  const page = await context.newPage(), errors = [], falhas = [];
  page.on('pageerror', e => errors.push(e.message));
  page.on('response', r => { if (r.status() >= 400 && r.url().startsWith(base)) falhas.push(r.status() + ' ' + r.url().replace(base, '')); });
  await page.route(/supabase\.co/, r => r.fulfill({status: 200, contentType: 'application/json', headers: {'access-control-allow-origin': '*'}, body: '[]'}));
  for (const padrao of bloquear) await page.route(padrao, r => r.fulfill({status: 500, body: 'indisponível'}));
  if (montserrat && fontDir) {
    await page.route(/fonts\.googleapis\.com/, r => r.fulfill({contentType: 'text/css', body: [400, 500, 600, 700, 800].map(w => `@font-face{font-family:Montserrat;font-weight:${w};src:url(https://fonts.gstatic.com/m/${w}.woff2) format('woff2')}`).join('')}));
    await page.route(/fonts\.gstatic\.com\/m\/(\d+)\.woff2/, r => r.fulfill({contentType: 'font/woff2', body: fs.readFileSync(path.join(fontDir, `montserrat-latin-${r.request().url().match(/m\/(\d+)\./)[1]}-normal.woff2`))}));
  } else await page.route(/fonts\.(googleapis|gstatic)\.com/, r => r.abort());
  if (relogio) await page.clock.install({time: new Date(relogio)});
  await page.goto(base + url, {waitUntil: 'networkidle'});
  return {context, page, errors, falhas};
}

const NOMES = ['Resumo', 'Formatos', 'Publicações em destaque', 'Stories', 'Audiência'];
const IDS = ['resumo', 'formatos', 'destaques', 'stories', 'audiencia'];
const URL3 = (rede, extra = '') => `index.html?rede=${rede}&ano=2026&tipo=trimestre&tri=3${extra}`;
const pronta = page => page.waitForSelector('.rede-abas');

test('Facebook: cinco abas na ordem pedida, Resumo ativo e painel de Panorama', {skip}, async () => {
  const {context, page, errors, falhas} = await abrir(URL3('facebook')); await pronta(page);
  assert.deepEqual(await page.$$eval('.rede-aba', e => e.map(x => x.textContent.trim())), NOMES);
  assert.deepEqual(await page.$$eval('.rede-aba', e => e.map(x => x.getAttribute('aria-selected'))), ['true', 'false', 'false', 'false', 'false']);
  assert.equal(await page.getAttribute('.rede-abas', 'role'), 'tablist');
  assert.equal(await page.getAttribute('#rede-painel', 'aria-labelledby'), 'aba-resumo');
  assert.match(await page.textContent('#rede-painel'), /Panorama do período/);
  assert.equal(await page.$$eval('#rede-painel .ranking-panel', e => e.length), 0);       // ranking só na aba própria
  assert.equal(await page.textContent('#page-title'), 'Facebook');
  assert.deepEqual(errors, []); assert.deepEqual(falhas.filter(f => !/^404 .*(account|metricool|facebook-views|catalogo)/.test(f)), []); await context.close();
});

test('cada aba mostra só o seu conteúdo e mantém a metodologia', {skip}, async () => {
  const {context, page, errors} = await abrir(URL3('instagram')); await pronta(page);
  const marcas = {resumo: '.stat-card', formatos: '[aria-label="Desempenho por formato"]', destaques: '.ranking-panel', stories: 'section.panel', audiencia: null};
  for (const [i, id] of IDS.entries()) {
    await page.click('#aba-' + id);
    assert.equal(await page.getAttribute('#aba-' + id, 'aria-selected'), 'true');
    assert.equal(await page.getAttribute('#rede-painel', 'aria-labelledby'), 'aba-' + id);
    assert.equal(await page.$$eval('.rede-aba[aria-selected=true]', e => e.length), 1);
    if (marcas[id]) assert.ok(await page.$(`#rede-painel ${marcas[id].split(',')[0].trim()}`) || await page.$(`#rede-painel ${marcas[id].split(',').pop().trim()}`), id);
    if (id !== 'audiencia') assert.match(await page.textContent('#rede-painel'), /Alcance, visualizações e impressões são métricas distintas/);   // a Audiência é um retrato do público: a nota de métricas de publicações não se aplica
    assert.doesNotMatch(await page.textContent('#rede-painel'), /NaN|undefined|\[object/);
    assert.equal(await page.evaluate(() => document.body.dataset.aba), id);
  }
  assert.equal(await page.$$eval('#rede-painel .ranking-panel', e => e.length), 0);       // na Audiência não há ranking
  assert.deepEqual(errors, []); await context.close();
});

test('seções de conta e público aparecem só nas abas certas', {skip}, async () => {
  const {context, page} = await abrir(URL3('instagram')); await pronta(page);
  await page.waitForTimeout(400);
  const vis = sel => page.evaluate(s => { const e = document.querySelector(s); return !!e && !e.hidden && getComputedStyle(e).display !== 'none'; }, sel);
  assert.equal(await vis('#audience'), false);
  await page.click('#aba-audiencia'); await page.waitForTimeout(300);
  assert.equal(await vis('#account-metrics'), false);
  assert.equal(await vis('#audience'), true);
  await page.click('#aba-formatos');
  assert.equal(await vis('#audience'), false); assert.equal(await vis('#account-metrics'), false);
  await page.click('#aba-resumo'); await page.waitForTimeout(300);
  assert.equal(await vis('#audience'), false);
  await context.close();
});

test('teclado: setas, Home e End movem a aba ativa (roving tabindex)', {skip}, async () => {
  const {context, page} = await abrir(URL3('facebook')); await pronta(page);
  await page.focus('#aba-resumo');
  await page.keyboard.press('ArrowRight'); assert.equal(await page.evaluate(() => document.activeElement.id), 'aba-formatos');
  await page.keyboard.press('End'); assert.equal(await page.evaluate(() => document.activeElement.id), 'aba-audiencia');
  await page.keyboard.press('ArrowRight'); assert.equal(await page.evaluate(() => document.activeElement.id), 'aba-resumo');
  await page.keyboard.press('ArrowLeft'); assert.equal(await page.evaluate(() => document.activeElement.id), 'aba-audiencia');
  await page.keyboard.press('Home'); assert.equal(await page.evaluate(() => document.activeElement.id), 'aba-resumo');
  assert.deepEqual(await page.$$eval('.rede-aba', e => e.map(x => x.tabIndex)), [0, -1, -1, -1, -1]);
  await context.close();
});

test('filtros da E2 preservados: período, formato e comparação sobrevivem à troca de aba e de rede', {skip}, async () => {
  const {context, page} = await abrir(URL3('instagram', '&comparar=trimestre-anterior')); await pronta(page);
  const filtros = () => page.evaluate(() => ({a: document.getElementById('year-select').value, q: document.getElementById('period-select').value, c: document.getElementById('compare-select').value, f: document.getElementById('format-select').value}));
  const antes = await filtros();
  for (const id of ['formatos', 'destaques', 'stories', 'audiencia', 'resumo']) { await page.click('#aba-' + id); assert.deepEqual(await filtros(), antes, id); }
  await page.click('#aba-destaques');
  await page.click('#tab-facebook');
  assert.equal(await page.getAttribute('#aba-destaques', 'aria-selected'), 'true');         // a aba é preservada ao trocar de rede
  assert.equal(await page.evaluate(() => document.getElementById('year-select').value), antes.a);
  assert.equal(await page.evaluate(() => document.getElementById('period-select').value), antes.q);
  await context.close();
});

test('links diretos: ?aba= e #audience; URL acompanha a aba e Resumo não polui a URL', {skip}, async () => {
  let r = await abrir(URL3('instagram', '&aba=stories')); await pronta(r.page);
  assert.equal(await r.page.getAttribute('#aba-stories', 'aria-selected'), 'true');
  assert.match(r.page.url(), /aba=stories/); assert.match(r.page.url(), /rede=instagram/);
  await r.page.click('#aba-resumo'); assert.doesNotMatch(r.page.url(), /aba=/); await r.context.close();
  r = await abrir(URL3('facebook', '&aba=inexistente')); await pronta(r.page);
  assert.equal(await r.page.getAttribute('#aba-resumo', 'aria-selected'), 'true'); await r.context.close();
  r = await abrir(URL3('instagram') + '#audience'); await pronta(r.page);
  assert.equal(await r.page.getAttribute('#aba-audiencia', 'aria-selected'), 'true'); await r.context.close();
});

test('Visão geral e relatório não ganham abas de rede', {skip}, async () => {
  const {context, page} = await abrir('index.html?vista=visao-geral&ano=2026&tipo=trimestre&tri=3'); await page.waitForSelector('.vg .vg-card');
  assert.equal(await page.$$eval('.rede-abas', e => e.length), 0);
  await context.close();
});

test('Formatos: formatos não são somados entre si e n/d não vira zero', {skip}, async () => {
  const {context, page} = await abrir(URL3('instagram', '&aba=formatos')); await pronta(page);
  const linhas = await page.$$eval('[aria-label="Desempenho por formato"] tbody tr', r => r.map(x => [...x.cells].map(c => c.textContent.trim())));
  assert.ok(linhas.length > 0);
  assert.equal(linhas.some(l => /^total$/i.test(l[0])), false);
  for (const l of linhas) { assert.ok(/^\d/.test(l[1]), l[0]); for (const c of l.slice(2)) assert.ok(/^(\d|n\/d)/.test(c), c); }
  await context.close();
});


// ---------- regressões apontadas na revisão do Codex ----------
const sel = (page, id) => page.evaluate(i => document.getElementById(i).value, id);
const abaAtiva = page => page.$eval('.rede-aba[aria-selected=true]', e => e.dataset.aba);

test('#audience abre a Audiência, some da URL e não persiste ao voltar para Resumo e recarregar', {skip}, async () => {
  const {context, page} = await abrir(URL3('instagram') + '#audience'); await pronta(page);
  assert.equal(await abaAtiva(page), 'audiencia');
  assert.doesNotMatch(page.url(), /#audience/); assert.match(page.url(), /aba=audiencia/);
  await page.click('#aba-resumo');
  assert.doesNotMatch(page.url(), /#audience|aba=/);
  await page.reload({waitUntil: 'networkidle'}); await pronta(page);
  assert.equal(await abaAtiva(page), 'resumo');
  assert.equal(await page.getAttribute('#tab-instagram', 'aria-selected'), 'true');
  await context.close();
});

test('index.html#audience sem parâmetros abre a Audiência (não a Visão geral) e preserva a rede lembrada na sessão', {skip}, async () => {
  let r = await abrir('index.html#audience'); await pronta(r.page);
  assert.equal(await abaAtiva(r.page), 'audiencia'); assert.equal(await r.page.getAttribute('#tab-facebook', 'aria-selected'), 'true');
  assert.notEqual(await r.page.textContent('#page-title'), 'Visão geral'); await r.context.close();
  r = await abrir(URL3('instagram')); await pronta(r.page);                                   // lembra Instagram na sessão
  await r.page.goto(base + 'index.html#audience', {waitUntil: 'networkidle'}); await pronta(r.page);
  assert.equal(await abaAtiva(r.page), 'audiencia'); assert.equal(await r.page.getAttribute('#tab-instagram', 'aria-selected'), 'true');
  await r.context.close();
});

const PERIODOS_TESTE = [['2025', '2'], ['2026', '3'], ['2026', '4']];
for (const rede of ['instagram', 'facebook']) for (const [ano, tri] of PERIODOS_TESTE) {
  test(`Stories com filtros incompatíveis (${rede} ${ano} T${tri}): suspende, avisa e restaura em cada formato`, {skip}, async () => {
    const {context, page, errors} = await abrir(`index.html?rede=${rede}&ano=${ano}&tipo=trimestre&tri=${tri}`); await pronta(page);
    const linhas = () => page.$$eval('#rede-painel table tbody tr', e => e.length);
    await page.click('#aba-stories');
    const referencia = await linhas();                                                       // sem filtro algum
    await page.click('#aba-resumo');
    const formatos = await page.$$eval('#format-select option', o => o.map(x => x.value).filter(v => v !== 'all'));
    for (const f of formatos) {
      await page.selectOption('#format-select', f); await page.click('#aba-stories');
      const txt = await page.textContent('#rede-painel');
      if (f === 'story') assert.doesNotMatch(txt, /Filtro suspenso/, `${rede} ${f}`);
      else { assert.match(txt, /Filtro suspenso nesta aba/, `${rede} ${f}: sem aviso`); assert.equal(await sel(page, 'format-select'), 'all', `${rede} ${f}: filtro não suspenso`); }
      assert.equal(await linhas(), referencia, `${rede} ${f}: Stories deveria mostrar os mesmos ${referencia} registros do recorte sem filtro`);
      assert.equal(/Sem stories registrados/.test(txt), referencia === 0, `${rede} ${f}: aviso de ausência incoerente`);
      await page.click('#aba-resumo'); assert.equal(await sel(page, 'format-select'), f, `${rede} ${f}: filtro não restaurado`);
      await page.click('#aba-formatos'); assert.equal(await sel(page, 'format-select'), f);
      await page.click('#aba-resumo');
    }
    assert.deepEqual(errors, []); await context.close();
  });
}

test('Instagram 2025 T2, Reel → Stories: exibe os 752 registros com aviso; Resumo restaura Reel', {skip}, async () => {
  const {context, page} = await abrir('index.html?rede=instagram&ano=2025&tipo=trimestre&tri=2&formato=reel'); await pronta(page);
  assert.equal(await sel(page, 'format-select'), 'reel');
  await page.click('#aba-stories');
  assert.match(await page.textContent('#rede-painel'), /752 registros/);
  assert.match(await page.textContent('#rede-painel'), /Filtro suspenso nesta aba:.*Reel/);
  assert.equal(await sel(page, 'format-select'), 'all');
  assert.match(page.url(), /formato=reel/);                                                    // a URL guarda a escolha do usuário
  await page.click('#aba-resumo'); assert.equal(await sel(page, 'format-select'), 'reel');
  assert.doesNotMatch(await page.textContent('#rede-painel'), /Filtro suspenso/);
  await context.close();
});

test('recarregar na aba Stories com Reel mantém a escolha e suspende de novo', {skip}, async () => {
  const {context, page} = await abrir('index.html?rede=instagram&ano=2025&tipo=trimestre&tri=2&formato=reel&aba=stories'); await pronta(page);
  assert.match(await page.textContent('#rede-painel'), /752 registros/);
  await page.click('#aba-formatos'); assert.equal(await sel(page, 'format-select'), 'reel');
  await context.close();
});

test('comportamento inverso: formato Story em Destaques é suspenso e restaurado; escolha nova do usuário prevalece', {skip}, async () => {
  const {context, page} = await abrir('index.html?rede=instagram&ano=2025&tipo=trimestre&tri=2&formato=story'); await pronta(page);
  assert.equal(await sel(page, 'format-select'), 'story');
  await page.click('#aba-destaques');
  assert.match(await page.textContent('#rede-painel'), /Filtro suspenso nesta aba:.*Story/);
  assert.match(await page.textContent('#rede-painel'), /Ranking de postagens/);
  assert.equal(await sel(page, 'format-select'), 'all');
  await page.click('#aba-resumo'); assert.equal(await sel(page, 'format-select'), 'story');
  await page.click('#aba-destaques');
  const outro = await page.$$eval('#format-select option', o => o.map(x => x.value).find(v => v !== 'all' && v !== 'story'));
  await page.selectOption('#format-select', outro);                                           // o usuário escolhe outro formato dentro da aba
  await page.click('#aba-resumo'); assert.equal(await sel(page, 'format-select'), outro);     // a escolha dele vale; o Story antigo não volta
  await context.close();
});

test('trocar de rede estando em Stories restaura o formato antes da decisão de mantê-lo', {skip}, async () => {
  const {context, page} = await abrir('index.html?rede=instagram&ano=2026&tipo=trimestre&tri=3&formato=reel&aba=stories'); await pronta(page);
  assert.equal(await sel(page, 'format-select'), 'all');
  await page.click('#tab-facebook'); await pronta(page);
  assert.equal(await abaAtiva(page), 'stories');
  const fb = await page.$$eval('#format-select option', o => o.map(x => x.value));
  assert.equal(await sel(page, 'format-select'), 'all');
  await page.click('#aba-resumo');
  assert.equal(await sel(page, 'format-select'), fb.includes('reel') ? 'reel' : 'all');   // Reel volta se existir no Facebook; senão, é desmarcado com a nota existente
  await context.close();
});

for (const w of [1366, 390]) {
  test(`abas em ${w}px: sem rolagem horizontal da página, alvos ≥ 40 px e axe WCAG 2.2 AA em todas as abas`, {skip: skip || (axeSource ? false : 'axe-core não instalado')}, async () => {
    const {context, page, errors} = await abrir(URL3('instagram'), {width: w}); await pronta(page);
    for (const id of IDS) {
      await page.click('#aba-' + id); await page.waitForTimeout(250);
      const m = await page.evaluate(() => ({sw: document.documentElement.scrollWidth, W: document.documentElement.clientWidth, h: Math.min(...[...document.querySelectorAll('.rede-aba')].map(b => b.getBoundingClientRect().height))}));
      assert.ok(m.sw <= m.W, `${id} ${w}px: scrollWidth ${m.sw} > ${m.W}`); assert.ok(m.h >= 40, `altura ${m.h}`);
      await page.evaluate(() => document.querySelectorAll('details').forEach(d => d.open = true));
      await page.addScriptTag({content: axeSource});
      const v = await page.evaluate(async () => (await axe.run(document, {runOnly: ['wcag2a', 'wcag2aa', 'wcag21aa', 'wcag22aa']})).violations.map(x => x.id + ' ' + x.nodes.slice(0, 2).map(n => n.target.join(' ')).join(' ; ')));
      assert.deepEqual(v, [], `${id} ${w}px`);
    }
    assert.deepEqual(errors, []); await context.close();
  });
}
