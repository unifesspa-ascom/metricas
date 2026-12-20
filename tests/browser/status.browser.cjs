'use strict';
// E6 — página Status das coletas, contador do menu e catálogo no navegador. Offline: Supabase interceptado.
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
const CATALOGO_REAL = JSON.parse(fs.readFileSync(path.join(ROOT, 'historico/data/catalogo.json'), 'utf8'));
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

// catalogo: undefined = o do repositório; null = 404; função = personaliza; string = corpo bruto
async function abrir(url, {width = 1366, catalogo, relogio} = {}) {
  const context = await browser.newContext({viewport: {width, height: 900}});
  const page = await context.newPage(), errors = [], pedidos = [], falhas = [], supa = [];
  page.on('pageerror', e => errors.push(e.message));
  page.on('request', r => pedidos.push(r.url()));
  page.on('response', r => { if (r.status() >= 400 && r.url().startsWith(base)) falhas.push(r.status() + ' ' + r.url().replace(base, '')); });
  await page.route(/supabase\.co/, r => { supa.push(r.request().url()); r.fulfill({status: 200, contentType: 'application/json', headers: {'access-control-allow-origin': '*'}, body: '[]'}); });
  await page.route(/fonts\.(googleapis|gstatic)\.com/, r => r.abort());
  if (relogio) await page.clock.install({time: new Date(relogio)});
  if (catalogo !== undefined) await page.route(/historico\/data\/catalogo\.json/, r => {
    if (catalogo === null) return r.fulfill({status: 404, body: ''});
    const corpo = typeof catalogo === 'string' ? catalogo : JSON.stringify(typeof catalogo === 'function' ? catalogo(JSON.parse(JSON.stringify(CATALOGO_REAL))) : catalogo);
    r.fulfill({status: 200, contentType: 'application/json', body: corpo});
  });
  await page.goto(base + url, {waitUntil: 'networkidle'});
  return {context, page, errors, pedidos, falhas, supa};
}
// O contador do menu só existe quando há alertas: a ausência do elemento equivale a zero (nunca esperar por ele).
const contador = async page => { const el = await page.$('.nav-badge'); return el ? await el.textContent() : ''; };
const alertasNo = async page => { const t = await contador(page); return t === '' ? 0 : Number(t); };
// Fixture determinística: catálogo real com TODAS as evidências recentes e íntegras, sem depender da quantidade de alertas reais.
const saudavel = c => {
  const agora = new Date(Date.parse(c.gerado_em) - 6e4).toISOString();
  for (const a of c.arquivos) { a.coletado_em = agora; a.precisao = 'hora'; a.json_valido = true; delete a.coleta; if (a.estrutura) a.estrutura.valida = true; }
  for (const w of Object.values(c.execucoes.workflows || {})) { const r = {conclusao: 'success', evento: 'schedule', iniciada_em: agora, concluida_em: agora}; Object.assign(w, {estado: 'active', ultima: r, ultima_conclusiva: r, ultimo_sucesso: r}); }
  for (const t of Object.values((c.supabase || {}).tabelas || {})) t.ultima_sincronizacao = agora;
  c.execucoes.disponivel = true; if (c.supabase) c.supabase.disponivel = true;
  return c;
};
const doDia = () => new Date(Date.parse(CATALOGO_REAL.gerado_em) + 36e5).toISOString();

test('status.html: cartões, resumo, seção histórica separada e nenhum pedido ao Supabase', {skip}, async () => {
  const {context, page, errors, falhas, supa} = await abrir('status.html', {relogio: doDia()});
  await page.waitForSelector('.status-card');
  assert.equal(await page.textContent('h2#page-title'), 'Status das coletas');
  const op = await page.$$eval('#st-operacionais ~ .status-lista .status-card', e => e.length);
  assert.equal(op, 15);
  assert.ok(await page.$$eval('#st-preservadas ~ .status-lista .status-card', e => e.length) >= 7);
  const resumo = await page.$$eval('.status-resumo-item', e => e.map(x => Number(x.querySelector('.status-resumo-n').textContent)));
  assert.equal(resumo.reduce((a, b) => a + b, 0), 15, 'os cartões de contagem somam só as fontes operacionais');
  assert.equal(await page.$$eval('.status-preservada .status-selo-neutro', e => e.length) >= 7, true);
  assert.deepEqual(errors, []); assert.deepEqual(falhas, []); assert.deepEqual(supa, [], 'a página de status lê só o catálogo');
  assert.match(await page.textContent('.status-intro'), /Catálogo gerado em/);
  assert.match(await page.textContent('#status-conteudo'), /não comprova o sucesso de cada execução/);
  await context.close();
});

test('contador do menu soma só alertas operacionais (amarelo + vermelho) e tem texto acessível', {skip}, async () => {
  const forcar = c => { c.execucoes.workflows['update-metrics.yml'].ultima_conclusiva = {conclusao: 'failure', evento: 'schedule', iniciada_em: c.gerado_em, concluida_em: c.gerado_em}; c.execucoes.workflows['facebook-six-diagnostic-pinned.yml'].ultima_conclusiva = {conclusao: 'failure', evento: 'workflow_dispatch', iniciada_em: c.gerado_em, concluida_em: c.gerado_em}; return c; };
  const {context, page} = await abrir('status.html', {catalogo: forcar, relogio: doDia()});
  await page.waitForSelector('.status-card');
  const falhas = await page.$$eval('.status-card[data-status=vermelho]', e => e.length);
  const alertas = await page.$$eval('.status-card[data-status=amarelo],.status-card[data-status=vermelho]', e => e.length);
  assert.equal(falhas, 1, 'só a rotina operacional falha; o diagnóstico antigo não conta');
  const rotulo = await page.getAttribute('.nav-badge', 'aria-label');
  assert.equal(rotulo, alertas + (alertas === 1 ? ' alerta de coleta' : ' alertas de coleta'));
  assert.equal(await page.textContent('.nav-badge'), String(alertas));
  assert.equal(await page.getAttribute('.nav-item[href="status.html"]', 'aria-current'), 'page');
  await context.close();
});

test('falha mantém os últimos dados válidos visíveis com data e ação recomendada', {skip}, async () => {
  const forcar = c => { c.execucoes.workflows['update-stories.yml'].ultima_conclusiva = {conclusao: 'failure', evento: 'schedule', iniciada_em: c.gerado_em, concluida_em: c.gerado_em}; return c; };
  const {context, page} = await abrir('status.html', {catalogo: forcar, relogio: doDia()});
  await page.waitForSelector('.status-card');
  const t = await page.textContent('[data-fonte=meta-stories]');
  assert.match(t, /Falha confirmada/); assert.match(t, /últimos dados válidos, de \d{2}\/\d{2}\/2026/); assert.match(t, /Verificar o workflow de coleta de stories/);
  await context.close();
});

test('painel: sem 404 esperados com catálogo; com catálogo ausente/inválido/velho o comportamento anterior continua', {skip}, async () => {
  // Os arquivos opcionais de demografia só são necessários ao expandir os detalhes da análise.
  async function detalhes(opcoes){
    const r=await abrir('analise.html?rede=instagram&ano=2026&tipo=trimestre&tri=4',opcoes);
    assert.ok(!r.pedidos.some(u=>u.includes('demographics-')));
    await r.page.click('.details > summary');
    await r.page.waitForSelector('.details .stat-card');
    return r;
  }
  const bom = await detalhes({relogio: doDia()});
  await bom.page.waitForSelector('.stat-card');
  assert.deepEqual(bom.falhas, [], 'nenhum 404 de arquivo opcional');
  assert.ok(!bom.pedidos.some(u => /demographics-2026-1[01]\.json/.test(u)), 'não pede demografia de out/nov');
  assert.deepEqual(bom.errors, []);
  assert.ok(bom.pedidos.some(u => /catalogo\.json/.test(u)));
  await bom.context.close();
  for (const [rotulo, catalogo] of [['404', null], ['inválido', '{nao json'], ['esquema desconhecido', {schema_version: 99}]]) {
    const r = await detalhes({catalogo, relogio: doDia()});
    await r.page.waitForSelector('.stat-card');
    assert.ok(r.pedidos.some(u => /demographics-2026-1[01]\.json/.test(u)), rotulo + ': volta a pedir como antes');
    assert.deepEqual(r.errors, [], rotulo);
    assert.ok(await r.page.$$eval('.stat-card', e => e.length) > 0, rotulo + ': painel funciona');
    await r.context.close();
  }
  const velho = await abrir('index.html', {catalogo: c => ({...c, gerado_em: '2026-11-01T00:00:00Z'}), relogio: doDia()});
  await velho.page.waitForSelector('.vg-card'); assert.deepEqual(velho.errors, []);   // página inicial = Visão geral (E3): catálogo velho = faixa em atenção (nunca "tudo atualizado"), sem erro
  assert.equal(await velho.page.getAttribute('.vg-status', 'data-estado'), 'atencao'); assert.match(await velho.page.textContent('.vg-status'), /requer atenção/); await velho.context.close();
});

test('status.html com catálogo indisponível: aviso claro, sem falha inventada, painel intacto', {skip}, async () => {
  const {context, page, errors} = await abrir('status.html', {catalogo: null, relogio: doDia()});
  await page.waitForSelector('.status-aviso');
  assert.match(await page.textContent('.status-aviso'), /Monitoramento indisponível/);
  assert.equal(await page.$$eval('.status-card[data-status=vermelho]', e => e.length), 0);
  assert.equal(await page.$$eval('.status-card[data-status=amarelo]', e => e.length), 0);
  assert.equal(await page.$$eval('.status-card[data-status=cinza]', e => e.length), 15);
  assert.equal(await page.getAttribute('.nav-badge', 'aria-label'), 'Monitoramento de coletas indisponível');
  assert.equal(await page.textContent('.nav-badge'), '!');
  assert.deepEqual(errors, []);
  await context.close();
});

test('rgi.html e index.html: menu mostra Status das coletas e navega até a página', {skip}, async () => {
  for (const u of ['index.html', 'rgi.html']) {
    const {context, page} = await abrir(u, {relogio: doDia()});
    const link = page.locator('.nav-item[href="status.html"]'); assert.equal(await link.count(), 1, u);
    await link.click(); await page.waitForSelector('.status-card');
    assert.match(page.url(), /status\.html$/); await context.close();
  }
});

test('status.html: sem rolagem horizontal em 8 larguras', {skip}, async () => {
  for (const w of WIDTHS) {
    const {context, page} = await abrir('status.html', {width: w, relogio: doDia()});
    await page.waitForSelector('.status-card');
    const o = await page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth);
    assert.ok(o <= 0, w + 'px: rolagem horizontal ' + o); await context.close();
  }
});

test('status.html: axe WCAG 2.2 AA sem violações (1366 e 390)', {skip: skip || (axeSource ? false : 'axe-core não instalado')}, async () => {
  for (const w of [1366, 390]) {
    const {context, page} = await abrir('status.html', {width: w, relogio: doDia()});
    await page.waitForSelector('.status-card'); await page.addScriptTag({content: axeSource});
    const r = await page.evaluate(() => axe.run(document, {runOnly: {type: 'tag', values: ['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa', 'wcag22aa']}}));
    assert.deepEqual(r.violations.map(v => v.id + ' ' + v.nodes.map(n => n.target.join(' ')).join(';')), [], w + 'px'); await context.close();
  }
});


// ---------- Ajustes da revisão do PR #41 ----------
const horas = h => new Date(Date.parse(CATALOGO_REAL.gerado_em) + h * 36e5).toISOString();

test('catálogo vencido (96 h): alerta geral único, nada de 15 alertas e contador do menu com "!"', {skip}, async () => {
  const {context, page, errors} = await abrir('status.html', {relogio: horas(96)});
  await page.waitForSelector('.status-card');
  assert.match(await page.textContent('.status-aviso'), /Monitoramento desatualizado/);
  assert.equal(await page.$$eval('.status-card[data-status=amarelo],.status-card[data-status=vermelho]', e => e.length), 0);
  assert.equal(await page.$$eval('.status-card[data-nivel="sem-informacao-atual"]', e => e.length), 15);
  assert.equal(await page.textContent('.nav-badge'), '!');
  assert.match(await page.getAttribute('.nav-badge', 'aria-label'), /desatualizado/);
  assert.match(await page.textContent('#status-conteudo'), /Última informação conhecida/);
  assert.deepEqual(errors, []); await context.close();
});

test('cartões de resumo filtram as fontes; filtros de rede, origem e situação; estado na URL', {skip}, async () => {
  const {context, page} = await abrir('status.html', {relogio: doDia()});
  await page.waitForSelector('.status-card');
  const visiveis = () => page.$$eval('#status-lista .status-card:not([hidden])', e => e.map(x => x.dataset.id || x.id));
  assert.equal((await visiveis()).length, 15);
  await page.selectOption('#flt-origem', 'Supabase');
  assert.equal((await visiveis()).length, 3);
  assert.match(page.url(), /origem=Supabase/);
  await page.selectOption('#flt-rede', 'facebook');
  assert.equal((await visiveis()).length, 2);   // stories do Facebook + RGI (Supabase)
  assert.match(await page.textContent('#status-contagem'), /2 de 15/);
  await page.click('#flt-limpar');
  assert.equal((await visiveis()).length, 15);
  const botao = page.locator('button[data-filtro-situacao]').first();
  await botao.click();
  assert.equal(await botao.getAttribute('aria-pressed'), 'true');
  const sit = await botao.getAttribute('data-filtro-situacao');
  assert.ok((await page.$$eval('#status-lista .status-card:not([hidden])', (e, s) => e.every(x => x.dataset.status === s), sit)));
  assert.match(page.url(), /situacao=/);
  await context.close();
  const dois = await abrir('status.html?origem=Metricool&rede=instagram', {relogio: doDia()});
  await dois.page.waitForSelector('.status-card', {state: 'attached'});
  assert.equal(await dois.page.inputValue('#flt-origem'), 'Metricool');
  assert.ok((await dois.page.$$eval('#status-lista .status-card:not([hidden])', e => e.length)) < 15);
  await dois.context.close();
});

test('matriz de cobertura histórica e ocorrências são exibidas com texto acessível e limitações', {skip}, async () => {
  const {context, page} = await abrir('status.html', {relogio: doDia()});
  const M = 'section[aria-labelledby=st-matriz]', O = 'section[aria-labelledby=st-ocorrencias]';
  await page.waitForSelector(M + ' table');
  assert.ok((await page.$$eval(M + ' tbody tr', e => e.length)) >= 10);
  assert.match(await page.textContent(M), /2025 T1/);
  assert.match(await page.textContent(O), /não fornecem registros de execução/);
  assert.equal(await page.getAttribute(M + ' .status-matriz-rolagem', 'role'), 'region');
  await context.close();
});

// O contador do menu só existe quando há alertas: a ausência do elemento equivale a zero (nunca esperar por ele).
const alertasNo = async page => { const el = await page.$('.nav-badge'); return el ? Number(await el.textContent()) : 0; };

test('catálogo corrompido ou com JSON inválido de fonte não quebra a página e vira falha apenas da fonte afetada', {skip}, async () => {
  const quebrar = c => { c.arquivos.find(a => a.caminho === 'dados/posts.json').json_valido = false; return c; };
  // Referência estável: mesmo catálogo e relógio, sem a corrupção. A quantidade de alertas reais varia com os dados
  // coletados; o teste exige apenas que a corrupção acrescente EXATAMENTE 1 falha (a da fonte afetada) ao contador.
  const base = await abrir('status.html', {relogio: doDia()});
  await base.page.waitForSelector('.status-card');
  const vermelhosBase = await base.page.$$eval('.status-card[data-status=vermelho]', e => e.length);
  const badgeBase = await alertasNo(base.page);   // 0 quando não há alertas (o elemento não existe)
  await base.context.close();
  const a = await abrir('status.html', {catalogo: quebrar, relogio: doDia()});
  await a.page.waitForSelector('.status-card');
  assert.equal(await a.page.$$eval('.status-card[data-status=vermelho]', e => e.length), vermelhosBase + 1);
  assert.equal(await alertasNo(a.page), badgeBase + 1);
  assert.deepEqual(a.errors, []); await a.context.close();
  const b = await abrir('status.html', {catalogo: '{corrompido', relogio: doDia()});
  await b.page.waitForSelector('.status-card');
  assert.match(await b.page.textContent('.status-aviso'), /Monitoramento indisponível/);
  assert.deepEqual(b.errors, []); await b.context.close();
});

// ---- Consumo observado da API (Graph): fixtures estáveis, independentes dos dados reais ----
const comUso = uso => c => { const a = c.arquivos.find(x => x.caminho === 'dados/stories.json'); if (a) a.uso_api = uso; return c; };
const USO = (app, bus) => ({janela_horas: 24, execucoes_janela: 8, execucoes_com_medicao: 6, ultima_medicao: '2026-12-19T13:30:00+00:00', categorias: {app, page: null, business_use_case: bus}});
const B = (c, cpu, t, r) => ({call_count_max: c, total_cputime_max: cpu, total_time_max: t, ...(r === undefined ? {} : {tempo_recuperacao_max_min: r})});

test('seção de consumo da API: normal, atenção, crítico e N/D, sem alterar o contador do menu', {skip}, async () => {
  const casos = [['normal', USO(B(10, 5, 3), {instagram: B(20, 8, 6, 0)})], ['atencao', USO(B(10, 5, 3), {instagram: B(65, 8, 6, 0)})],
    ['critico', USO(B(85, 5, 3), {instagram: B(20, 8, 6, 9), pages: B(1, 1, 1)})], ['nd', null]];
  let badge = null;
  for (const [nivel, uso] of casos) {
    const {context, page, errors} = await abrir('status.html', {catalogo: comUso(uso), relogio: doDia()});
    await page.waitForSelector('#st-api');
    assert.equal(await page.getAttribute('[data-uso-nivel]', 'data-uso-nivel'), nivel === 'nd' ? 'nd' : await page.getAttribute('p.status-uso-resumo .status-selo', 'data-uso-nivel'));
    assert.equal(await page.getAttribute('p.status-uso-resumo .status-selo', 'data-uso-nivel'), nivel);
    const txt = await page.textContent('section[aria-labelledby=st-api]');
    assert.match(txt, /não limites oficiais da Meta/);
    if (nivel === 'nd') assert.match(txt, /Sem informações de uso/); else assert.match(txt, /19\/12\/2026 às 10:30/);
    const b = await contador(page);
    if (badge === null) badge = b; else assert.equal(b, badge, 'o contador do menu não depende do consumo da API');
    assert.deepEqual(errors, []); await context.close();
  }
});

test('seção de consumo da API: axe 0 violações, sem rolagem horizontal da página e exemplo visual', {skip: skip || (axeSource ? false : 'axe-core não instalado')}, async () => {
  const uso = USO(B(34, 12, 9), {instagram: B(52, 20, 10, 0), pages: B(12, 3, 2)});
  for (const width of [1366, 390]) {
    const {context, page} = await abrir('status.html', {width, catalogo: comUso(uso), relogio: doDia()});
    await page.waitForSelector('section[aria-labelledby=st-api] table'); await page.addScriptTag({content: axeSource});
    const r = await page.evaluate(() => axe.run(document, {runOnly: {type: 'tag', values: ['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa', 'wcag22aa']}}));
    assert.deepEqual(r.violations.map(v => v.id + ': ' + v.nodes.map(n => n.target.join(' ')).join(' | ')), [], 'axe ' + width);
    assert.ok(await page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth) <= 1, 'sem rolagem horizontal ' + width);
    assert.equal(await page.getAttribute('section[aria-labelledby=st-api] .status-matriz-rolagem', 'role'), 'region');
    if (process.env.CAPTURA_USO_API) await page.locator('section[aria-labelledby=st-api]').screenshot({path: path.join(process.env.CAPTURA_USO_API, 'uso-api-' + width + '.png')});
    await context.close();
  }
});

test('consumo da API: medição desatualizada e cobertura parcial/ausente em desktop e celular (axe, sem rolagem)', {skip: skip || (axeSource ? false : 'axe-core não instalado')}, async () => {
  const base = USO(B(20, 5, 3), {instagram: B(30, 8, 6, 0)});
  const casos = {
    integral: {...base, respostas_total: 24, respostas_com_cabecalho: 24, cobertura: 'integral', execucoes_com_medicao: 8, ultima_medicao: new Date(Date.parse(CATALOGO_REAL.gerado_em) + 30 * 6e4).toISOString()},
    parcial: {...base, respostas_total: 24, respostas_com_cabecalho: 6, cobertura: 'parcial', ultima_medicao: new Date(Date.parse(CATALOGO_REAL.gerado_em) + 30 * 6e4).toISOString()},
    antiga: {...base, respostas_total: 24, respostas_com_cabecalho: 24, cobertura: 'integral', ultima_medicao: '2026-12-17T10:00:00+00:00'},
  };
  for (const width of [1366, 390]) for (const [nome, uso] of Object.entries(casos)) {
    const {context, page, errors} = await abrir('status.html', {width, catalogo: comUso(uso), relogio: doDia()});
    await page.waitForSelector('section[aria-labelledby=st-api] table');
    const sec = await page.textContent('section[aria-labelledby=st-api]');
    const selo = await page.locator('p.status-uso-resumo .status-selo');
    if (nome === 'antiga') {
      assert.equal(await selo.getAttribute('data-uso-atualidade'), 'desatualizada'); assert.match(sec, /Desatualizado/);
      assert.match(sec, /Medição desatualizada\. A última medição válida é de 17\/12\/2026 às 07:00/); assert.match(sec, /não representa o consumo atual/);
    } else assert.equal(await selo.getAttribute('data-uso-atualidade'), 'atual');
    if (nome === 'parcial') { assert.match(sec, /6 de 24 respostas da API trouxeram cabeçalhos de uso válidos \(25%\)/); assert.match(sec, /Consumo baixo com cobertura parcial não garante disponibilidade da API/); assert.match(sec, /Baixo, cobertura parcial/); }
    if (nome === 'integral') { assert.match(sec, /24 de 24 respostas/); assert.doesNotMatch(sec, /não garante disponibilidade/); }
    await page.addScriptTag({content: axeSource});
    const r = await page.evaluate(() => axe.run(document, {runOnly: {type: 'tag', values: ['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa', 'wcag22aa']}}));
    assert.deepEqual(r.violations.map(v => v.id + ': ' + v.nodes.map(n => n.target.join(' ')).join(' | ')), [], 'axe ' + width + ' ' + nome);
    assert.ok(await page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth) <= 1, 'sem rolagem horizontal ' + width + ' ' + nome);
    if (process.env.CAPTURA_USO_API) await page.locator('section[aria-labelledby=st-api]').screenshot({path: path.join(process.env.CAPTURA_USO_API, 'uso-api-' + nome + '-' + width + '.png')});
    assert.deepEqual(errors, []); await context.close();
  }
});

// ---- Zero alertas: o contador do menu não existe e isso é válido ----
test('catálogo saudável com zero alertas: sem contador, sem cartão em atenção e sem erros', {skip}, async () => {
  const {context, page, errors} = await abrir('status.html', {catalogo: saudavel, relogio: doDia()});
  await page.waitForSelector('.status-card');
  assert.equal(await page.$('.nav-badge'), null, 'sem alertas, o contador não é exibido');
  assert.equal(await alertasNo(page), 0);
  assert.equal(await page.$$eval('.status-card[data-status=amarelo],.status-card[data-status=vermelho]', e => e.length), 0);
  assert.equal(await page.$$eval('#st-operacionais ~ .status-lista .status-card[data-status=verde]', e => e.length), 15);
  assert.deepEqual(errors, []); await context.close();
});
test('sobre a fixture saudável: uma corrupção acrescenta exatamente 1 falha e o consumo da API não altera o contador', {skip}, async () => {
  const quebrar = c => { saudavel(c); c.arquivos.find(a => a.caminho === 'dados/posts.json').json_valido = false; return c; };
  const a = await abrir('status.html', {catalogo: quebrar, relogio: doDia()});
  await a.page.waitForSelector('.status-card');
  assert.equal(await a.page.$$eval('.status-card[data-status=vermelho]', e => e.length), 1);
  assert.equal(await alertasNo(a.page), 1);
  await a.context.close();
  for (const uso of [null, USO(B(85, 5, 3), {instagram: B(65, 8, 6, 9)})]) {
    const b = await abrir('status.html', {catalogo: c => comUso(uso)(saudavel(c)), relogio: doDia()});
    await b.page.waitForSelector('#st-api');
    assert.equal(await alertasNo(b.page), 0, 'o consumo da API não cria nem altera alertas');
    await b.context.close();
  }
});
test('sobre a fixture saudável: coleta de contas incompleta aparece como atenção e soma 1 ao contador', {skip}, async () => {
  const parcial = c => { saudavel(c); c.arquivos.find(a => a.caminho === 'dados/contas.json').coleta = {status: 'no_data_available', data: '2026-12-20', origem: 'registrada', redes: {facebook: {status: 'no_data_available', observados: 1, esperados: 7, problemas: {insufficient_permission: ['page_media_view']}}, instagram: {status: 'complete', observados: 6, esperados: 6, problemas: {}}}}; return c; };
  const {context, page} = await abrir('status.html', {catalogo: parcial, relogio: doDia()});
  await page.waitForSelector('.status-card');
  assert.equal(await page.getAttribute('[data-fonte="meta-contas"]', 'data-nivel'), 'parcial');
  assert.equal(await alertasNo(page), 1);
  assert.match(await page.textContent('[data-fonte="meta-contas"]'), /Problema: permissão insuficiente/);
  await context.close();
});
