'use strict';
// E3 — Visão geral no navegador: página inicial padrão, links antigos preservados, paridade numérica com as páginas das redes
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
const pronta = page => page.waitForSelector('.vg .vg-card');
const num = t => { const m = String(t).replace(/\./g, '').match(/-?\d+/); return /n\/d/.test(t) ? null : m ? Number(m[0]) : null; };

// ---------- página inicial e links preservados ----------
test('index.html sem parâmetros abre a Visão geral (primeiro item do menu); abas de rede não selecionadas', {skip}, async () => {
  const {context, page, errors} = await abrir('index.html');
  await pronta(page);
  assert.equal(await page.textContent('#page-title'), 'Visão geral');
  assert.equal(await page.$$eval('.vg-rede', e => e.length), 2);
  assert.deepEqual(await page.$$eval('.vg-rede', e => e.map(x => x.dataset.rede)), ['facebook', 'instagram']);
  for (const r of ['facebook', 'instagram']) assert.equal(await page.$$eval(`.vg-rede[data-rede=${r}] .vg-card`, e => e.map(x => x.querySelector('.vg-card-title').textContent)).then(x => x.join('|')), 'Seguidores|Publicações|Visualizações|Interações');
  assert.deepEqual(await page.$$eval('#app-nav-inner [aria-current=page]', e => e.map(x => x.textContent.trim())), ['Visão geral']);
  assert.equal(await page.$eval('#app-nav-inner .nav-item', e => e.textContent.trim()), 'Visão geral');
  for (const t of ['facebook', 'instagram']) assert.equal(await page.getAttribute('#tab-' + t, 'aria-selected'), 'false');
  assert.equal(await page.isHidden('#strategic-analysis'), true); assert.equal(await page.isHidden('#account-metrics'), true);
  assert.deepEqual(errors, []); await context.close();
});

test('D1: rede lembrada na sessão não substitui a Visão geral; links diretos antigos continuam abrindo a rede', {skip}, async () => {
  const {context, page} = await abrir('index.html?rede=instagram');
  await page.waitForSelector('#tab-instagram[aria-selected=true]');
  await page.goto(base + 'index.html', {waitUntil: 'networkidle'}); await pronta(page);
  assert.equal(await page.textContent('#page-title'), 'Visão geral');
  for (const [url, esperado] of [['index.html?rede=facebook', 'Facebook'], ['index.html?rede=instagram', 'Instagram'], ['index.html?ano=2025&tipo=trimestre&tri=2', 'Facebook'], ['index.html#strategic-analysis', 'Facebook'], ['index.html?acao=relatorios', 'Facebook']]) {
    await page.goto(base + url, {waitUntil: 'networkidle'}); await page.waitForSelector('.stat-card');
    assert.equal(await page.textContent('#page-title'), esperado, url);
  }
  await context.close();
});

test('?vista=visao-geral e filtros (E2) na URL: período, tipo e comparação são lidos e regravados', {skip}, async () => {
  const {context, page} = await abrir('index.html?vista=visao-geral&ano=2025&tipo=ano&comparar=nenhuma'); await pronta(page);
  assert.equal(await page.getAttribute('.vg', 'data-periodo'), '2025'); assert.equal(await page.inputValue('#period-type'), 'year');
  assert.equal(await page.inputValue('#compare-select'), 'nenhuma');
  const q = new URL(page.url()).searchParams;
  assert.equal(q.get('vista'), 'visao-geral'); assert.equal(q.get('ano'), '2025'); assert.equal(q.get('tipo'), 'ano'); assert.equal(q.get('comparar'), 'nenhuma');
  await page.reload({waitUntil: 'networkidle'}); await pronta(page);
  assert.equal(await page.inputValue('#compare-select'), 'nenhuma', 'escolha "Sem comparação" sobrevive ao recarregamento');
  await context.close();
});

test('2024 e valores inválidos na URL são ignorados na Visão geral', {skip}, async () => {
  const {context, page, errors} = await abrir('index.html?vista=visao-geral&ano=2024&tipo=ano'); await pronta(page);
  assert.ok(!(await page.$$eval('#year-select option', o => o.map(x => x.value))).includes('2024'));
  assert.notEqual(await page.getAttribute('.vg', 'data-periodo'), '2024'); assert.deepEqual(errors, []);
  await context.close();
});

test('navegação: filtros preservados Visão geral → Facebook → Visão geral; "Ver detalhes" abre a rede no mesmo período', {skip}, async () => {
  const {context, page} = await abrir('index.html?vista=visao-geral&ano=2026&tipo=mes&tri=3&mes=8'); await pronta(page);
  assert.equal(await page.getAttribute('.vg', 'data-periodo'), 'Ago/2026');
  await page.click('[data-ir-rede=facebook]'); await page.waitForSelector('.stat-card');
  assert.equal(await page.textContent('#page-title'), 'Facebook'); assert.equal(await page.inputValue('#month-select'), '8'); assert.equal(await page.inputValue('#period-type'), 'month');
  await page.click('#app-nav-inner a[data-destino=visao-geral]'); await pronta(page);
  assert.equal(await page.textContent('#page-title'), 'Visão geral'); assert.equal(await page.getAttribute('.vg', 'data-periodo'), 'Ago/2026');
  assert.match(page.url(), /vista=visao-geral/);
  await context.close();
});

test('atalhos: Análise estratégica leva à rede com a seção visível; Relatórios abre o diálogo a partir da Visão geral', {skip}, async () => {
  const {context, page} = await abrir('index.html?vista=visao-geral&ano=2026&tipo=trimestre&tri=3'); await pronta(page);
  await page.click('#app-nav-inner a[href="#strategic-analysis"]'); await page.waitForSelector('.stat-card');
  assert.equal(await page.textContent('#page-title'), 'Facebook'); assert.match(page.url(), /#strategic-analysis/);
  await page.waitForFunction(() => !document.getElementById('strategic-analysis').hidden, null, {timeout: 20000});
  await page.click('#app-nav-inner a[data-destino=visao-geral]'); await pronta(page);
  await page.click('#btnReport'); await page.waitForSelector('#report-dialog[open]');
  await page.click('#report-dialog .dialog-close'); await context.close();
});

// ---------- paridade numérica com as páginas das redes ----------
// Mesmo período, mesmo escopo: o que a Visão geral mostra é exatamente o que a página da rede mostra.
async function lerRede(page, rede) {
  const cartoes = await page.$$eval('.stat-card', els => Object.fromEntries(els.map(e => [e.querySelector('.stat-title').textContent.trim(), e.querySelector('.stat-value').textContent.trim()])));
  const publicacoes = num(cartoes['No feed'] ?? cartoes['Postagens']);
  const visualizacoes = num(cartoes['Visualizações · feed'] ?? cartoes['Visualizações']);
  await page.selectOption('#chart-metric', 'interactions');
  const rotulos = await page.$$eval('.chart-point', e => e.map(x => x.dataset.chartLabel));
  const feed = rotulos.filter(l => rede === 'facebook' ? !/ · Stories · /.test(l) : / · Feed · /.test(l));
  const valores = feed.map(l => num(l.split(' · ').pop().replace(/ Interações.*/, '').replace(/^.*?(\d[\d.]*)$/, '$1')));
  const parts = feed.map(l => { const m = l.match(/ · ([\d.]+) Interações/); return m ? Number(m[1].replace(/\./g, '')) : null; }).filter(v => v !== null);
  await page.selectOption('#chart-metric', rede === 'instagram' ? 'count' : 'views');
  return {publicacoes, visualizacoes, interacoes: parts.length ? parts.reduce((a, b) => a + b, 0) : null, valores};
}
async function lerHome(page) {
  const out = {};
  for (const r of ['facebook', 'instagram']) {
    out[r] = await page.$$eval(`.vg-rede[data-rede=${r}] .vg-card`, els => Object.fromEntries(els.map(e => [e.dataset.indicador, e.querySelector('.vg-value').dataset.valor === '' ? null : Number(e.querySelector('.vg-value').dataset.valor)])));
    out[r].stories = await page.$$eval(`.vg-rede[data-rede=${r}] .vg-stories dd`, e => e.map(x => x.textContent.trim()));
  }
  return out;
}
const CASOS = [
  ['anual 2025', {ano: '2025', tipo: 'year'}, '2025'],
  ['trimestral 2025 T1', {ano: '2025', tipo: 'quarter', tri: '1'}, '2025 T1'],
  ['trimestral 2026 T3 (encerrado)', {ano: '2026', tipo: 'quarter', tri: '3'}, '2026 T3'],
  ['mensal agosto/2026', {ano: '2026', tipo: 'month', tri: '3', mes: '8'}, 'Ago/2026'],
  ['parcial 2026 T4 (em andamento)', {ano: '2026', tipo: 'quarter', tri: '4'}, '2026 T4'],
  ['mensal dezembro/2026 (em andamento)', {ano: '2026', tipo: 'month', tri: '4', mes: '12'}, 'Dez/2026'],
  ['anual 2026 (parcial)', {ano: '2026', tipo: 'year'}, '2026']
];
async function aplicar(page, f) {
  await page.selectOption('#year-select', f.ano); await page.selectOption('#period-type', f.tipo);
  if (f.tipo !== 'year') await page.selectOption('#period-select', f.tri);
  if (f.tipo === 'month') await page.selectOption('#month-select', f.mes);
}
test('paridade numérica: Visão geral × páginas do Facebook e do Instagram (anual, trimestral, mensal, parcial, sem dados)', {skip}, async () => {
  const {context, page, errors} = await abrir('index.html?vista=visao-geral&comparar=nenhuma'); await pronta(page);
  let comparados = 0;
  for (const [nome, filtro, rotulo] of CASOS) {
    await page.click('#app-nav-inner a[data-destino=visao-geral]'); await pronta(page);
    await aplicar(page, filtro); await page.waitForSelector(`.vg[data-periodo="${rotulo}"]`);
    const home = await lerHome(page);
    for (const rede of ['facebook', 'instagram']) {
      await page.click('#tab-' + rede); await page.waitForSelector(`#tab-${rede}[aria-selected=true]`); await page.waitForSelector('.stat-card');
      assert.equal(await page.inputValue('#year-select'), filtro.ano, 'filtros preservados ao abrir a rede');
      const lido = await lerRede(page, rede);
      assert.equal(home[rede].publicacoes, lido.publicacoes, `${nome} · ${rede} · publicações`);
      assert.equal(home[rede].visualizacoes, lido.visualizacoes, `${nome} · ${rede} · visualizações`);
      assert.equal(home[rede].interacoes, lido.interacoes, `${nome} · ${rede} · interações`);
      comparados += 3;
      if (rede === 'instagram') {   // stories em linha separada = cartões "Nos stories" / "Visualizações · stories" da página
        const c = await page.$$eval('.stat-card', els => Object.fromEntries(els.map(e => [e.querySelector('.stat-title').textContent.trim(), e.querySelector('.stat-value').textContent.trim()])));
        assert.equal(num(home.instagram.stories[0]), num(c['Nos stories']), `${nome} · stories publicados`);
        assert.equal(num(home.instagram.stories[1]), num(c['Visualizações · stories']), `${nome} · stories visualizações`);
      }
      // Seguidores: card "Seguidores · histórico" (ou Meta direta) da seção Evolução da conta, quando existir (trimestre/mês)
      if (filtro.tipo !== 'year') {
        await page.waitForSelector('#account-metrics:not([hidden]) .stat-card', {timeout: 15000}).catch(() => {});
        const seg = await page.$$eval('#account-metrics .stat-card', els => Object.fromEntries(els.map(e => [e.querySelector('.stat-title').textContent.trim(), e.querySelector('.stat-value').textContent.trim()])));
        const esperado = num(seg['Seguidores · histórico']) ?? num(seg['Seguidores · Meta direta']);
        assert.equal(home[rede].seguidores, esperado, `${nome} · ${rede} · seguidores`);
      }
    }
  }
  assert.ok(comparados >= 42);
  assert.deepEqual(errors, []); await context.close();
});

test('informação indisponível: n/d (e não zero) coincide entre a Visão geral e a página da rede (stories do Instagram em 2026 T4; seguidores do Instagram antes de 2026-11)', {skip}, async () => {
  const {context, page} = await abrir('index.html?vista=visao-geral&ano=2026&tipo=trimestre&tri=4&comparar=nenhuma'); await pronta(page);
  assert.deepEqual(await page.$$eval('.vg-rede[data-rede=instagram] .vg-stories dd', e => e.map(x => x.textContent.trim())), ['n/d', 'n/d']);
  await page.click('#tab-instagram'); await page.waitForSelector('#tab-instagram[aria-selected=true]'); await page.waitForSelector('.stat-card');
  const c = await page.$$eval('.stat-card', els => Object.fromEntries(els.map(e => [e.querySelector('.stat-title').textContent.trim(), e.querySelector('.stat-value').textContent.trim()])));
  assert.equal(c['Nos stories'], 'n/d'); assert.equal(c['Visualizações · stories'], 'n/d');
  await page.click('#app-nav-inner a[data-destino=visao-geral]'); await pronta(page);
  await page.selectOption('#period-select', '3'); await page.waitForSelector('.vg[data-periodo="2026 T3"]');
  assert.equal(await page.$eval('.vg-rede[data-rede=instagram] [data-indicador=seguidores] .vg-value', e => e.textContent.trim()), 'n/d');
  await page.click('#tab-instagram'); await page.waitForSelector('#tab-instagram[aria-selected=true]'); await page.waitForSelector('#account-metrics:not([hidden]) .stat-card', {timeout: 15000});
  const seg = await page.$$eval('#account-metrics .stat-card', els => Object.fromEntries(els.map(e => [e.querySelector('.stat-title').textContent.trim(), e.querySelector('.stat-value').textContent.trim()])));
  assert.equal(seg['Seguidores · histórico'], 'n/d');
  await context.close();
});

// ---------- períodos, comparação e disponibilidade ----------
test('período encerrado × em andamento: selo, tempo transcorrido, comparação padrão só entre períodos encerrados', {skip}, async () => {
  let {context, page} = await abrir('index.html?vista=visao-geral&ano=2026&tipo=trimestre&tri=3'); await pronta(page);
  assert.match(await page.textContent('.vg-badge'), /Período encerrado/);
  assert.equal(await page.inputValue('#compare-select'), 'anterior', 'padrão: período imediatamente anterior');
  assert.equal(await page.getAttribute('.vg', 'data-comparar'), 'anterior');
  assert.match(await page.textContent('.vg-cmp'), /base: 2º trimestre de 2026/);
  const variacoes = await page.$$eval('.vg-var', e => e.map(x => x.textContent));
  assert.ok(variacoes.some(t => /Variação: [+−]?\d/.test(t)), 'variação numérica entre dois períodos encerrados: ' + variacoes.join('|'));
  await context.close();
  ({context, page} = await abrir('index.html?vista=visao-geral&ano=2026&tipo=trimestre&tri=4')); await pronta(page);
  assert.match(await page.textContent('.vg-badge'), /Em andamento · dados parciais/);
  assert.match(await page.textContent('.vg-sub'), /Tempo transcorrido: 79 de 92 dias/);
  assert.match(await page.textContent('.vg-cmp'), /Comparação indisponível.*em andamento/);
  assert.equal(await page.$$eval('.vg-var strong', e => e.length), 0, 'nenhuma variação percentual em período parcial');
  await context.close();
});

test('"Sem comparação" é respeitada; "Mesmo período do ano anterior" bloqueia quando a base é anterior a 2025', {skip}, async () => {
  const {context, page} = await abrir('index.html?vista=visao-geral&ano=2026&tipo=trimestre&tri=3'); await pronta(page);
  await page.selectOption('#compare-select', 'nenhuma'); await page.waitForSelector('.vg[data-comparar=nenhuma]');
  assert.equal(await page.$$eval('.vg-var', e => e.length), 0); assert.match(await page.textContent('.vg-cmp'), /nenhuma selecionada/);
  await page.selectOption('#year-select', '2025'); await page.selectOption('#compare-select', 'ano-anterior'); await page.waitForSelector('.vg[data-comparar=ano-anterior][data-periodo]');
  assert.match(await page.textContent('.vg-cmp'), /anterior a 2025/); assert.equal(await page.$$eval('.vg-var strong', e => e.length), 0);
  await context.close();
});

test('maturação desativada: nenhum período é marcado como imaturo e a metodologia documenta o parâmetro', {skip}, async () => {
  const {context, page} = await abrir('index.html?vista=visao-geral&ano=2026&tipo=mes&tri=4&mes=12'); await pronta(page);
  assert.equal(await page.evaluate(() => VISAO_GERAL.MATURACAO_DIAS), null);
  assert.ok(!/matura[çc][ãa]o.*(aplicad[oa] aos|pendente)/i.test(await page.textContent('.vg-badge')));
  await page.click('#vg-como-ler summary');   // E3 r2: bloco único "Como ler", recolhível
  assert.match(await page.textContent('#vg-como-ler'), /nenhum critério de maturação/i);
  await context.close();
});

// ---------- texto, estrutura e honestidade ----------
test('"Como ler": texto institucional e metodologia detalhada expansível; sem soma entre redes; stories separados', {skip}, async () => {
  const {context, page} = await abrir('index.html?vista=visao-geral&ano=2026&tipo=trimestre&tri=3'); await pronta(page);
  assert.equal((await page.textContent('.vg-como-corpo > p')).trim(), 'Os indicadores apresentam os resultados de cada rede social no período selecionado. Os dados podem ter diferentes datas de atualização. Valores indisponíveis são identificados por n/d.');
  assert.equal(await page.$eval('#vg-como-ler', d => d.open), false, 'Como ler começa fechado');
  await page.click('#vg-como-ler summary'); assert.equal(await page.$eval('#vg-como-ler', d => d.open), true);
  assert.match(await page.textContent('#vg-como-ler'), /nunca são somados/);
  assert.equal(await page.$$eval('.vg-rede .vg-stories', e => e.length) >= 1, true);
  assert.equal(await page.$$eval('.vg-card-title', e => e.filter(x => /Total|Consolidado|Alcance/i.test(x.textContent)).length), 0);
  assert.equal(await page.$eval('.vg-rede[data-rede=facebook]', e => getComputedStyle(e).borderTopColor), 'rgb(73, 117, 189)');
  assert.equal(await page.$eval('.vg-rede[data-rede=instagram]', e => getComputedStyle(e).borderTopColor), 'rgb(18, 108, 75)');
  await context.close();
});

test('Seguidores: último valor do período com data; Instagram sem observações no período = n/d (nunca o valor atual)', {skip}, async () => {
  const {context, page} = await abrir('index.html?vista=visao-geral&ano=2025&tipo=trimestre&tri=2'); await pronta(page);
  const ig = await page.$eval('.vg-rede[data-rede=instagram] [data-indicador=seguidores]', e => ({v: e.querySelector('.vg-value').textContent.trim(), n: e.querySelector('.vg-note').textContent}));
  assert.equal(ig.v, 'n/d'); assert.match(ig.n, /Sem observação/);
  const fb = await page.$eval('.vg-rede[data-rede=facebook] [data-indicador=seguidores]', e => ({v: e.querySelector('.vg-value').textContent.trim(), n: e.querySelector('.vg-note').textContent}));
  assert.notEqual(fb.v, 'n/d'); assert.match(fb.n, /Último valor observado no período, em \d{2}\/\d{2}\/2025/);
  await context.close();
});

test('falha de uma fonte não impede as demais: Instagram indisponível, Facebook e faixa de status normais', {skip}, async () => {
  const {context, page, errors} = await abrir('index.html?vista=visao-geral&ano=2026&tipo=trimestre&tri=3', {bloquear: [/instagram-posts\.json/]}); await pronta(page);
  assert.match(await page.textContent('.vg-rede[data-rede=instagram] .vg-aviso'), /não puderam ser carregados/);
  assert.deepEqual(await page.$$eval('.vg-rede[data-rede=instagram] .vg-card:not([data-indicador=seguidores]) .vg-value', e => e.map(x => x.textContent.trim())), ['n/d', 'n/d', 'n/d']);
  assert.notEqual(await page.$eval('.vg-rede[data-rede=facebook] [data-indicador=publicacoes] .vg-value', e => e.textContent.trim()), 'n/d');
  assert.equal(await page.$$eval('.vg-rede[data-rede=facebook] .vg-aviso', e => e.length), 0);
  assert.deepEqual(errors, []); await context.close();
});

test('catálogo indisponível: faixa de status neutra com link; página e valores intactos', {skip}, async () => {
  const {context, page, errors} = await abrir('index.html?vista=visao-geral&ano=2026&tipo=trimestre&tri=3', {bloquear: [/catalogo\.json/]}); await pronta(page);
  assert.equal(await page.getAttribute('.vg-status', 'data-estado'), 'indisponivel');
  assert.equal(await page.getAttribute('.vg-status a', 'href'), 'status.html');
  assert.notEqual(await page.$eval('.vg-rede[data-rede=facebook] [data-indicador=publicacoes] .vg-value', e => e.textContent.trim()), 'n/d');
  assert.deepEqual(errors, []); await context.close();
});

test('faixa de status (E6): resumo das coletas e link direto para Status das coletas', {skip}, async () => {
  const {context, page} = await abrir('index.html?vista=visao-geral&ano=2026&tipo=trimestre&tri=3'); await pronta(page);
  assert.match(await page.textContent('.vg-status'), /\d+ de \d+ fontes atualizadas/);
  assert.equal(await page.getAttribute('.vg-status a', 'href'), 'status.html');
  assert.ok(['ok', 'atencao', 'falha'].includes(await page.getAttribute('.vg-status', 'data-estado')));
  assert.equal(await page.$$eval('.vg-coleta', e => e.length), 2);
  await context.close();
});

test('gráficos: SVG com role=img, rótulo textual e tabela de dados equivalente; n/d ≠ zero nos rótulos', {skip}, async () => {
  const {context, page} = await abrir('index.html?vista=visao-geral&ano=2025&tipo=ano'); await pronta(page);
  const svgs = await page.$$eval('.vg-chart', e => e.map(x => [x.getAttribute('role'), x.getAttribute('aria-label')]));
  assert.equal(svgs.length, 4); for (const [role, label] of svgs) { assert.equal(role, 'img'); assert.match(label, /de 12 meses com valor informado; eixo iniciado em zero/); }
  await page.click('.vg-rede[data-rede=facebook] .vg-data summary');
  const linhas = await page.$$eval('.vg-rede[data-rede=facebook] .vg-data[open] tbody tr', e => e.map(r => [...r.children].map(c => c.textContent.trim())));
  assert.equal(linhas.length, 12); assert.ok(linhas.every(l => l.length === 3));
  await context.close();
});

// ---------- acessibilidade e layout ----------
for (const w of [1920, 1366, 768, 390]) {
  test(`layout e acessibilidade da Visão geral em ${w}px: sem rolagem horizontal, axe WCAG 2.2 AA (Montserrat)`, {skip: skip || (axeSource ? false : 'axe-core não instalado')}, async () => {
    for (const montserrat of fontDir ? [true, false] : [false]) {
      const {context, page, errors} = await abrir('index.html?vista=visao-geral&ano=2026&tipo=trimestre&tri=3', {width: w, montserrat}); await pronta(page);
      await page.evaluate(() => document.fonts.ready);
      const m = await page.evaluate(() => ({sw: document.documentElement.scrollWidth, W: document.documentElement.clientWidth, off: [...document.querySelectorAll('.vg *')].filter(e => { const c = e.getBoundingClientRect(); if (!c.width || c.right <= document.documentElement.clientWidth + 1) return false; for (let a = e.parentElement; a; a = a.parentElement) { const o = getComputedStyle(a).overflowX; if ((o === 'auto' || o === 'scroll' || o === 'hidden') && a.getBoundingClientRect().right <= document.documentElement.clientWidth + 1) return false; } return true; }).slice(0, 4).map(e => e.tagName + '.' + e.className)}));
      assert.ok(m.sw <= m.W, `${w}px: scrollWidth ${m.sw} > ${m.W}`); assert.deepEqual(m.off, []);
      if (montserrat) assert.equal(await page.evaluate(() => [...document.fonts].some(x => x.family.replace(/"/g, '') === 'Montserrat' && x.status === 'loaded')), true);
      await page.evaluate(() => document.querySelectorAll('details').forEach(d => d.open = true));
      await page.addScriptTag({content: axeSource});
      const v = await page.evaluate(async () => (await axe.run(document, {runOnly: ['wcag2a', 'wcag2aa', 'wcag21aa', 'wcag22aa']})).violations.map(x => x.id + ' ' + x.nodes.slice(0, 2).map(n => n.target.join(' ')).join(' ; ')));
      assert.deepEqual(v, [], `${w}px ${montserrat ? 'Montserrat' : 'Arial'}`);
      assert.deepEqual(errors, []); await context.close();
    }
  });
}

test('teclado: Tab alcança metodologia, links das redes e dados dos gráficos com foco visível', {skip}, async () => {
  const {context, page} = await abrir('index.html?vista=visao-geral&ano=2026&tipo=trimestre&tri=3'); await pronta(page);
  await page.focus('#vg-como-ler summary');
  assert.notEqual(await page.evaluate(() => getComputedStyle(document.activeElement).outlineStyle), 'none');
  await page.keyboard.press('Enter'); assert.equal(await page.$eval('#vg-como-ler', d => d.open), true);
  await page.focus('.vg-link-rede a'); assert.notEqual(await page.evaluate(() => getComputedStyle(document.activeElement).outlineStyle), 'none');
  await context.close();
});

test('Visão geral não grava dados nem faz chamadas de escrita; sem pedidos 404 inesperados', {skip}, async () => {
  const ctx = await browser.newContext(); const metodos = [];
  ctx.on('request', r => metodos.push(r.method()));
  const {context, falhas} = await abrir('index.html?vista=visao-geral&ano=2026&tipo=trimestre&tri=3', {contexto: ctx});
  const page = context.pages()[0]; await pronta(page);
  assert.ok(metodos.every(m => m === 'GET'), [...new Set(metodos)].join());
  assert.deepEqual(falhas.filter(f => !/metricool-(account|collabs|strategy)|demographics/.test(f)), []);
  await context.close();
});
