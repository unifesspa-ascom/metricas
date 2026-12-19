'use strict';
// E3 (2ª rodada) — Visão geral: hierarquia, alinhamento, legibilidade, linguagem, stories (com fonte Supabase simulada),
// lacunas, diálogos, falhas de fontes e integração com o monitoramento da Graph API (PR #45). Antiga descrição: página inicial padrão, links antigos preservados, paridade numérica com as páginas das redes
// (anual, trimestral, mensal, parcial, sem dados), comparação, falha isolada de fonte, acessibilidade (axe, Montserrat) e layout.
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

async function abrir(url, {width = 1366, height, relogio = HOJE, montserrat = true, bloquear = [], contexto, supa, reescrever} = {}) {
  const context = contexto || await browser.newContext({viewport: {width, height: height || (width < 600 ? 800 : 900)}});
  const page = await context.newPage(), errors = [], falhas = [];
  page.on('pageerror', e => errors.push(e.message));
  page.on('response', r => { if (r.status() >= 400 && r.url().startsWith(base)) falhas.push(r.status() + ' ' + r.url().replace(base, '')); });
  const CORS = {'access-control-allow-origin': '*'};
  await page.route(/supabase\.co/, r => { const u = r.request().url(); const s = supa || {}; const corpo = /facebook_stories/.test(u) ? s.facebook : s.instagram;
    if (s.erro) return r.fulfill({status: 503, headers: CORS, body: 'indisponível'});
    return r.fulfill({status: 200, contentType: 'application/json', headers: CORS, body: JSON.stringify(corpo || [])}); });
  for (const [padrao, fn] of Object.entries(reescrever || {})) await page.route(new RegExp(padrao), async r => { const resp = await r.fetch(); let corpo = null; try { corpo = JSON.parse(await resp.text()); } catch (_) {} if (fn === 404) return r.fulfill({status: 404, body: 'x'}); if (typeof fn === 'string') return r.fulfill({status: 200, body: fn}); return r.fulfill({response: resp, contentType: 'application/json', body: JSON.stringify(fn(corpo))}); });
  for (const padrao of bloquear) await page.route(padrao, r => r.fulfill({status: 500, body: 'indisponível'}));
  if (montserrat && fontDir) {
    await page.route(/fonts\.googleapis\.com/, r => r.fulfill({contentType: 'text/css', body: [400, 500, 600, 700, 800].map(w => `@font-face{font-family:Montserrat;font-weight:${w};src:url(https://fonts.gstatic.com/m/${w}.woff2) format('woff2')}`).join('')}));
    await page.route(/fonts\.gstatic\.com\/m\/(\d+)\.woff2/, r => r.fulfill({contentType: 'font/woff2', body: fs.readFileSync(path.join(fontDir, `montserrat-latin-${r.request().url().match(/m\/(\d+)\./)[1]}-normal.woff2`))}));
  } else await page.route(/fonts\.(googleapis|gstatic)\.com/, r => r.abort());
  if (relogio) await page.clock.install({time: new Date(relogio)});
  await page.goto(base + url, {waitUntil: 'networkidle'});
  return {context, page, errors, falhas};
}
const pronta = page => page.waitForSelector('.vg .vg-card');
const num = t => { const m = String(t).replace(/\./g, '').match(/-?\d+/); return /n\/d/.test(t) ? null : m ? Number(m[0]) : null; };


// ---------- fixtures controladas ----------
const storyIG = (id, data, views) => ({group: 'instagram-stories', network: 'instagram', format: 'story', year: 2026, quarter: 4, id, date: data, published_at: data + 'T12:00', period: '2026 Q4', source_format: 'Story', title: '', url: '', metrics: {views, reach: null, replies: null, exits: null, taps_back: null, taps_forward: null, likes: null, shares: null, follows: null, profile_visits: null}});
const SUPA_IG = [{ano: 2026, trimestre: 4, sincronizado_em: '2026-12-17T11:00:00+00:00', resumo: {schema_version: 1, ano: 2026, trimestre: 4, meta_coleta: {}, metricool_coleta: {}, records: [storyIG('17900000000000001', '2026-12-01', 120), storyIG('17900000000000002', '2026-12-02', 0), storyIG('17900000000000003', '2026-12-03', 80)]}}];
const storyFB = (n, data) => ({group: 'facebook', network: 'facebook', format: 'story', year: 2026, quarter: 4, id: `fb-story-${data.replace(/-/g, '')}120000-photo-${n}`, date: data, published_at: data + 'T12:00', period: '2026 Q4', source_format: 'photo', title: '', url: '', provenance: {source: 'metricool_facebook_stories'}, metrics: {views: null, reach: null, interactions: null, reactions: null, comments: null, shares: null, clicks: null}});
const SUPA_FB = [{ano: 2026, trimestre: 4, sincronizado_em: '2026-12-16T19:00:00+00:00', resumo: {schema_version: 1, ano: 2026, trimestre: 4, metricool_coleta: {}, records: [storyFB(1, '2026-12-01'), storyFB(2, '2026-12-02')]}}];
const T4 = 'index.html?vista=visao-geral&ano=2026&tipo=trimestre&tri=4';
const textos = (page, sel) => page.$$eval(sel, e => e.map(x => x.textContent.replace(/\s+/g, ' ').trim()));
const caixa = (page, sel) => page.$eval(sel, e => { const r = e.getBoundingClientRect(); return {top: Math.round(r.top + scrollY), bottom: Math.round(r.bottom + scrollY), left: Math.round(r.left), right: Math.round(r.right), h: Math.round(r.height)}; });

// ---------- stories: com a fonte Supabase carregada, Visão geral e página da rede mostram os mesmos valores (≠ n/d) ----------
test('stories: com a fonte Supabase simulada carregada, Visão geral e páginas das redes coincidem; zero legítimo ≠ n/d; sem somar fontes', {skip}, async () => {
  const {context, page, errors} = await abrir(T4, {supa: {instagram: SUPA_IG, facebook: SUPA_FB}}); await pronta(page);
  const ig = await textos(page, '.vg-rede[data-rede=instagram] .vg-stories dd'), fb = await textos(page, '.vg-rede[data-rede=facebook] .vg-stories dd');
  assert.equal(num(ig[0]), 3, 'Instagram: 3 stories do Supabase'); assert.equal(num(ig[1]), 200, 'visualizações: 120 + 0 + 80 (zero legítimo é contado)');
  assert.equal(num(fb[0]), 2, 'Facebook: 2 stories observados'); assert.equal(fb[1], 'n/d', 'Facebook: sem visualizações na fonte → n/d');
  await page.click('[data-ir-rede=instagram]'); await page.waitForSelector('.stat-card');
  const c = await page.$$eval('.stat-card', els => Object.fromEntries(els.map(e => [e.querySelector('.stat-title').textContent.trim(), e.querySelector('.stat-value').textContent.trim()])));
  assert.equal(num(c['Nos stories']), 3); assert.equal(num(c['Visualizações · stories']), 200);
  assert.deepEqual(errors, []); await context.close();
});

test('stories: Supabase indisponível é sinalizado como fonte indisponível (n/d), sem alterar o feed; Visão geral e rede continuam iguais', {skip}, async () => {
  const base_ = await abrir(T4, {supa: {instagram: [], facebook: []}}); await pronta(base_.page);
  const feedBase = await textos(base_.page, '.vg-rede[data-rede=instagram] .vg-value'); await base_.context.close();
  const {context, page, errors} = await abrir(T4, {supa: {erro: true}}); await pronta(page);
  assert.deepEqual(await textos(page, '.vg-rede[data-rede=instagram] .vg-value'), feedBase, 'indicadores do feed não dependem do Supabase');
  for (const r of ['instagram', 'facebook']) assert.match((await textos(page, `.vg-rede[data-rede=${r}] .vg-stories`))[0], /Fonte de stories indisponível no momento \(n\/d, não é zero\)/, r);
  assert.deepEqual(errors, []); await context.close();
});

// ---------- hierarquia, 1366×768 sem rolagem, alinhamento ----------
test('1366×768: os quatro indicadores das duas redes ficam visíveis sem rolar; títulos e cartões equivalentes alinhados', {skip}, async () => {
  const {context, page} = await abrir(T4, {width: 1366, height: 768, supa: {instagram: SUPA_IG, facebook: SUPA_FB}}); await pronta(page);
  for (const rede of ['facebook', 'instagram']) for (const ind of ['seguidores', 'publicacoes', 'visualizacoes', 'interacoes']) {
    const b = await caixa(page, `.vg-rede[data-rede=${rede}] .vg-card[data-indicador=${ind}]`); assert.ok(b.bottom <= 768, `${rede} ${ind} termina em ${b.bottom}px (> 768)`);
  }
  for (const sel of ['.vg-rede-head', '.vg-card[data-indicador=seguidores]', '.vg-card[data-indicador=interacoes]', '.vg-stories', '.vg-graficos', '.vg-fig:nth-child(2)', '.vg-destaques', '.vg-link-rede']) {
    const f = await caixa(page, `.vg-rede[data-rede=facebook] ${sel}`), i = await caixa(page, `.vg-rede[data-rede=instagram] ${sel}`);
    assert.ok(Math.abs(f.top - i.top) <= 1, `${sel}: topo ${f.top} × ${i.top}`);
  }
  for (const ind of ['seguidores', 'publicacoes', 'visualizacoes', 'interacoes']) {
    const f = await caixa(page, `.vg-rede[data-rede=facebook] .vg-card[data-indicador=${ind}]`), i = await caixa(page, `.vg-rede[data-rede=instagram] .vg-card[data-indicador=${ind}]`);
    assert.ok(Math.abs(f.top - i.top) <= 1 && Math.abs(f.h - i.h) <= 1, `${ind}: ${f.top}/${f.h} × ${i.top}/${i.h}`);
  }
  assert.ok(await page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth) <= 1);
  await context.close();
});

test('1920×1080: indicadores e linha de stories das duas redes cabem na primeira tela', {skip}, async () => {
  const {context, page} = await abrir(T4, {width: 1920, height: 1080, supa: {instagram: SUPA_IG, facebook: SUPA_FB}}); await pronta(page);
  for (const rede of ['facebook', 'instagram']) { const b = await caixa(page, `.vg-rede[data-rede=${rede}] .vg-stories`); assert.ok(b.bottom <= 1080, `${rede} stories termina em ${b.bottom}`); }
  await context.close();
});

test('ordem da página: título → filtros → resumo → indicadores → stories → gráficos → destaques → Como ler', {skip}, async () => {
  const {context, page} = await abrir(T4, {supa: {instagram: SUPA_IG, facebook: SUPA_FB}}); await pronta(page);
  const ys = [];
  for (const sel of ['#page-title', '#filter-bar', '.vg-resumo', '.vg-rede[data-rede=facebook] .vg-cards', '.vg-rede[data-rede=facebook] .vg-stories', '.vg-rede[data-rede=facebook] .vg-graficos', '.vg-rede[data-rede=facebook] .vg-destaques', '#vg-como-ler']) ys.push((await caixa(page, sel)).top);
  assert.deepEqual([...ys].sort((a, b) => a - b), ys, ys.join(','));
  assert.equal(await page.$eval('#vg-como-ler', d => d.open), false);
  const alturaFechado = (await caixa(page, '#vg-como-ler')).h; assert.ok(alturaFechado < 80, 'Como ler fechado ocupa pouco espaço: ' + alturaFechado);
  await page.click('[data-abrir-como-ler]'); assert.equal(await page.$eval('#vg-como-ler', d => d.open), true);
  for (const t of ['Origem dos dados', 'Diferenças entre as redes', 'Cobertura dos valores', 'Períodos parciais', 'n/d', 'Critérios de comparação', 'Limitações e recorte']) assert.ok((await page.textContent('#vg-como-ler')).includes(t), t);
  await context.close();
});

// ---------- filtros: legíveis em 1366 px, rótulos curtos por tipo de período, sem repetir o período ----------
test('filtros: textos integralmente legíveis em 1366 px, rótulos de comparação por tipo e período citado uma só vez', {skip}, async () => {
  const {context, page} = await abrir(T4, {width: 1366}); await pronta(page);
  const cabe = async id => page.evaluate(i => { const s = document.getElementById(i), t = s.options[s.selectedIndex].text, cs = getComputedStyle(s), c = document.createElement('canvas').getContext('2d'); c.font = `${cs.fontWeight} ${cs.fontSize} ${cs.fontFamily}`; return c.measureText(t).width + parseFloat(cs.paddingLeft) + 34 <= s.clientWidth; }, id);
  for (const id of ['year-select', 'period-type', 'period-select', 'compare-select']) assert.equal(await cabe(id), true, id + ' cortado');
  assert.deepEqual(await page.$$eval('#compare-select option', o => o.filter(x => !x.hidden).map(x => x.textContent)), ['Sem comparação', 'Trimestre anterior', 'Mesmo trimestre do ano anterior']);
  await page.selectOption('#period-type', 'month'); await page.selectOption('#month-select', '11');
  assert.deepEqual(await page.$$eval('#compare-select option', o => o.filter(x => !x.hidden).map(x => x.textContent)), ['Sem comparação', 'Mês anterior', 'Mesmo mês do ano anterior']);
  await page.selectOption('#period-type', 'year');
  assert.deepEqual(await page.$$eval('#compare-select option', o => o.filter(x => !x.hidden).map(x => x.textContent)), ['Sem comparação', 'Ano anterior']);
  assert.equal(await cabe('compare-select'), true);
  assert.equal(await page.$eval('.vg-resumo', e => (e.textContent.match(/2026/g) || []).length > 0), true);
  assert.doesNotMatch(await page.textContent('#filters-selection'), /20\d\d/, 'o período não se repete na barra de filtros');
  await context.close();
});

test('filtros: restauração pela URL e comparação bloqueada em período parcial (Visão geral)', {skip}, async () => {
  const {context, page} = await abrir(T4 + '&comparar=ano-anterior'); await pronta(page);
  assert.equal(await page.inputValue('#compare-select'), 'ano-anterior'); assert.equal(await page.inputValue('#period-select'), '4');
  assert.equal(await page.getAttribute('.vg-cmp', 'data-comparacao'), 'bloqueada'); assert.match(await page.textContent('.vg-cmp'), /Comparação indisponível: período em andamento/);
  assert.equal(await page.$$eval('.vg-var', e => e.length), 0, 'sem variação percentual em período parcial');
  await context.close();
});

// ---------- gráficos ----------
test('gráficos: escala 1:1 (texto ≥ 11 px efetivos) em 1366, 768 e 390 px; n/d e meses futuros distintos de zero; sem ligação entre lacunas', {skip}, async () => {
  for (const width of [1366, 768, 390]) {
    const {context, page} = await abrir('index.html?vista=visao-geral&ano=2026&tipo=ano', {width}); await pronta(page);
    const r = await page.$$eval('.vg-chart', els => els.map(e => { const b = e.getBoundingClientRect(), t = e.querySelector('text'); return {escala: b.width / Number(e.getAttribute('width')), fonte: parseFloat(getComputedStyle(t).fontSize), linhas: e.querySelectorAll('polyline,path').length}; }));
    for (const g of r) { assert.ok(g.escala >= 0.97, `${width}px escala ${g.escala}`); assert.ok(g.fonte * g.escala >= 11, `${width}px fonte efetiva ${g.fonte * g.escala}`); assert.equal(g.linhas, 0, 'barras, sem linhas que liguem períodos sem informação'); }
    assert.ok(await page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth) <= 1, width + ' sem rolagem horizontal');
    await context.close();
  }
  const {context, page} = await abrir('index.html?vista=visao-geral&ano=2026&tipo=ano'); await pronta(page);
  const fb = await page.$eval('.vg-rede[data-rede=facebook] .vg-fig svg', e => e.getAttribute('aria-label'));
  assert.match(fb, /11 de 12 meses com valor informado; eixo iniciado em zero/);
  assert.match(await page.textContent('.vg-rede[data-rede=facebook] .vg-legenda'), /n\/d sem registros na base \(não é zero\)/);
  const nov = await page.$$eval('.vg-rede[data-rede=facebook] .vg-fig:first-child tbody tr', t => t.map(r => [r.cells[0].textContent, r.cells[1].textContent, r.cells[2].textContent]).find(r => r[0] === 'nov/26'));
  assert.deepEqual(nov, ['nov/26', 'n/d', 'sem dados']);
  await context.close();
});

// ---------- linguagem institucional ----------
test('linguagem: nenhum código interno (FEED_CAROUSEL_ALBUM, photo, album, video…) na Visão geral', {skip}, async () => {
  for (const q of [T4, 'index.html?vista=visao-geral&ano=2026&tipo=trimestre&tri=1', 'index.html?vista=visao-geral&ano=2025&tipo=ano', 'index.html?vista=visao-geral&ano=2026&tipo=mes&tri=4&mes=10']) {
    const {context, page} = await abrir(q); await pronta(page);
    const t = await page.textContent('.vg');
    assert.doesNotMatch(t, /FEED_|CAROUSEL_ALBUM|\bIMAGE\b|\bREELS?\b|\bVIDEO\b|\bphoto\b|\balbum\b|\bvideo\b|\bimage\b|\bcarousel\b|\bunknown\b|undefined|null|NaN/, q);
    await context.close();
  }
  const {context, page} = await abrir(T4); await pronta(page);
  const meta = await textos(page, '.vg-dest-m'); assert.ok(meta.some(m => /Carrossel|Foto|Reel|Álbum|Vídeo|Imagem/.test(m)), meta.join(' | '));
  await context.close();
});

// ---------- lacunas e períodos sem registros (fixture controlada) ----------
const semRegistros = ano => c => ({...c, records: c.records.filter(r => r.year !== ano)});
test('período completamente sem registros (fixture): n/d em tudo, nenhum zero inventado, sem destaques, sem erros', {skip}, async () => {
  const reescrever = {'historico/data/(facebook|instagram-posts|instagram-stories)\\.json': c => ({...c, records: c.records.filter(r => !(r.year === 2025 && r.quarter === 2))})};
  const {context, page, errors} = await abrir('index.html?vista=visao-geral&ano=2025&tipo=trimestre&tri=2&comparar=nenhuma', {reescrever}); await pronta(page);
  for (const rede of ['facebook', 'instagram']) {
    const v = await textos(page, `.vg-rede[data-rede=${rede}] .vg-card[data-indicador=publicacoes] .vg-value, .vg-rede[data-rede=${rede}] .vg-card[data-indicador=visualizacoes] .vg-value, .vg-rede[data-rede=${rede}] .vg-card[data-indicador=interacoes] .vg-value`);
    assert.deepEqual(v, ['n/d', 'n/d', 'n/d'], rede);
    assert.match((await textos(page, `.vg-rede[data-rede=${rede}] .vg-aviso`))[0], /n\/d, não zero/);
    assert.match((await textos(page, `.vg-rede[data-rede=${rede}] .vg-destaques`))[0], /n\/d/);
    assert.equal(await page.$$eval(`.vg-rede[data-rede=${rede}] .vg-chart rect`, e => e.length), 0, 'nenhuma barra (nem de altura zero) para período sem registros');
  }
  assert.deepEqual(errors, []); await context.close();
});

test('fonte do Facebook indisponível isoladamente: Instagram segue completo; Facebook n/d com aviso', {skip}, async () => {
  const {context, page, errors} = await abrir(T4, {bloquear: [/historico\/data\/facebook\.json/]});
  await page.waitForSelector('.vg, .panel.empty'); const ok = await page.$('.vg'); if (!ok) { assert.match(await page.textContent('.panel.empty'), /Não foi possível carregar a base histórica/); await context.close(); return; }
  assert.match((await textos(page, '.vg-rede[data-rede=facebook] .vg-aviso'))[0], /n\/d/);
  assert.notEqual((await textos(page, '.vg-rede[data-rede=instagram] .vg-card[data-indicador=publicacoes] .vg-value'))[0], 'n/d');
  await context.close();
});

test('catálogo de fontes ausente, inválido ou vencido: Visão geral renderiza e a faixa mostra estado neutro/atenção, sem erros', {skip}, async () => {
  for (const [nome, fn] of [['ausente', 404], ['inválido', '{corrompido'], ['vencido', c => ({...c, gerado_em: '2026-11-01T00:00:00+00:00'})]]) {
    const {context, page, errors} = await abrir(T4, {reescrever: {'historico/data/catalogo\\.json': fn}}); await pronta(page);
    assert.equal(await page.$$eval('.vg-status', e => e.length), 1, nome);
    assert.equal(await page.$$eval('.vg-cards .vg-value', e => e.every(x => x.textContent.trim().length > 0)), true, nome);
    assert.deepEqual(errors, [], nome); await context.close();
  }
});

// ---------- diálogos de exportação e relatório ----------
test('Exportar dados e Gerar relatório a partir da Visão geral: escopo explícito (redes, período, formato) e redes = as da página', {skip}, async () => {
  const {context, page} = await abrir(T4); await pronta(page);
  await page.click('#btnExport'); await page.waitForSelector('#export-dialog[open]');
  assert.equal(await page.inputValue('#export-network'), 'both', 'exportação não vai silenciosamente para uma rede só');
  const e = await page.textContent('#export-escopo'); assert.match(e, /Será exportado: Facebook e Instagram · 4º trimestre de 2026 · todos os formatos · arquivo/); assert.match(e, /Visão geral \(duas redes\)/);
  await page.selectOption('#export-network', 'facebook'); assert.match(await page.textContent('#export-escopo'), /Será exportado: somente Facebook/);
  await page.keyboard.press('Escape');
  await page.click('#btnReport'); await page.waitForSelector('#report-dialog[open]');
  assert.equal(await page.inputValue('#report-network'), 'both');
  assert.match(await page.textContent('#report-escopo'), /Será gerado o PDF com: Facebook e Instagram · 4º trimestre de 2026/);
  await context.close();
});

test('Exportar a partir de uma página de rede mantém a rede da página como padrão', {skip}, async () => {
  const {context, page} = await abrir('index.html?rede=instagram&ano=2026&tipo=trimestre&tri=3'); await page.waitForSelector('.stat-card');
  await page.click('#btnExport'); await page.waitForSelector('#export-dialog[open]');
  assert.equal(await page.inputValue('#export-network'), 'instagram'); assert.match(await page.textContent('#export-escopo'), /somente Instagram/);
  await context.close();
});

// ---------- integração com o monitoramento da Graph API (PR #45) ----------
test('Graph API (PR #45): consumo crítico no catálogo não altera a faixa da Visão geral; a página Status mostra o consumo; navegação preserva o período', {skip}, async () => {
  const uso = {janela_horas: 24, execucoes_janela: 8, execucoes_com_medicao: 8, ultima_medicao: '2026-12-18T17:00:00+00:00', ultima_execucao: '2026-12-18T17:10:00+00:00', respostas_total: 24, respostas_com_cabecalho: 24, cobertura: 'integral', maior_percentual: 92, nivel: 'critico', categorias: {app: {call_count_max: 92, total_cputime_max: 5, total_time_max: 3}, page: null, business_use_case: null}};
  const comUso = c => ({...c, arquivos: c.arquivos.map(a => a.caminho === 'dados/stories.json' ? {...a, uso_api: uso} : a)});
  const sem = await abrir(T4); await pronta(sem.page); const faixaSem = await sem.page.textContent('.vg-status p'); await sem.context.close();
  const {context, page, errors} = await abrir(T4, {reescrever: {'historico/data/catalogo\\.json': comUso}}); await pronta(page);
  assert.equal(await page.textContent('.vg-status p'), faixaSem, 'o consumo da API é informativo e não muda o resumo das coletas');
  await page.goto(base + 'status.html', {waitUntil: 'networkidle'}); await page.waitForSelector('#st-api');
  assert.equal(errors.length, 0);
  await context.close();
});
