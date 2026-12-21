'use strict';
// E4 — ajustes pós-revisão: Limpar filtros descarta filtro suspenso; exportação a partir de Stories (escopo explícito, Story por padrão,
// registros exibidos = exportados em CSV e XLSX); fontes independentes (audiência lenta/indisponível não bloqueia nada);
// links legados com filtros sem URLSearchParams.size; Análise e Relatórios independentes e impressão só por ação explícita.
const {test, before, after} = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs'), path = require('node:path'), http = require('node:http'), zlib = require('node:zlib');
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

async function abrir(url, {width = 1366, montserrat = false, rotas = []} = {}) {
  const context = await browser.newContext({viewport: {width, height: width < 600 ? 800 : 900}, acceptDownloads: true});
  const page = await context.newPage(), errors = [];
  page.on('pageerror', e => errors.push(e.message));
  await page.route(/supabase\.co/, r => r.fulfill({status: 200, contentType: 'application/json', headers: {'access-control-allow-origin': '*'}, body: '[]'}));
  for (const [padrao, tratador] of rotas) await page.route(padrao, tratador);
  if (montserrat && fontDir) {
    await page.route(/fonts\.googleapis\.com/, r => r.fulfill({contentType: 'text/css', body: [400, 500, 600, 700, 800].map(w => `@font-face{font-family:Montserrat;font-weight:${w};src:url(https://fonts.gstatic.com/m/${w}.woff2)}`).join('')}));
    await page.route(/fonts\.gstatic\.com\/m\/(\d+)\.woff2/, r => r.fulfill({contentType: 'font/woff2', body: fs.readFileSync(path.join(fontDir, `montserrat-latin-${r.request().url().match(/m\/(\d+)\./)[1]}-normal.woff2`))}));
  } else await page.route(/fonts\.(googleapis|gstatic)\.com/, r => r.abort());
  await page.clock.install({time: new Date(HOJE)});
  await page.goto(base + url, {waitUntil: rotas.length ? 'load' : 'networkidle'});
  return {context, page, errors};
}
const pronta = page => page.waitForSelector('.rede-abas');
const sel = (page, id) => page.evaluate(i => document.getElementById(i).value, id);
const abaAtiva = page => page.$eval('.rede-aba[aria-selected=true]', e => e.dataset.aba);
const limpar = page => page.evaluate(() => document.getElementById('filters-reset').click());
const IG25 = 'index.html?rede=instagram&ano=2025&tipo=trimestre&tri=2';

// ---------- 1. Limpar filtros ----------
test('Instagram T2/2025 → Reel → Stories → Limpar filtros → Resumo: Reel não reaparece, nem após recarregar', {skip}, async () => {
  const {context, page, errors} = await abrir(IG25); await pronta(page);
  await page.selectOption('#format-select', 'reel'); await page.click('#aba-stories');
  assert.match(await page.textContent('#rede-painel'), /Filtro suspenso nesta aba/);
  await limpar(page);
  assert.doesNotMatch(await page.textContent('#rede-painel'), /Filtro suspenso/);
  await page.click('#aba-resumo');
  assert.equal(await sel(page, 'format-select'), 'all'); assert.doesNotMatch(page.url(), /formato=reel/);
  await page.reload({waitUntil: 'networkidle'}); await pronta(page);
  assert.equal(await sel(page, 'format-select'), 'all');
  await page.click('#aba-stories'); assert.doesNotMatch(await page.textContent('#rede-painel'), /Filtro suspenso/);
  assert.deepEqual(errors, []); await context.close();
});
test('Limpar filtros dentro da aba Stories e recarregar na própria aba: sem filtro suspenso nem Reel', {skip}, async () => {
  const {context, page} = await abrir(IG25 + '&formato=reel&aba=stories'); await pronta(page);
  assert.match(await page.textContent('#rede-painel'), /Filtro suspenso/);
  await limpar(page); await page.reload({waitUntil: 'networkidle'}); await pronta(page);
  assert.equal(await abaAtiva(page), 'stories'); assert.doesNotMatch(await page.textContent('#rede-painel'), /Filtro suspenso/);
  await page.click('#aba-resumo'); assert.equal(await sel(page, 'format-select'), 'all');
  await context.close();
});
test('comportamento inverso: Story → Destaques → Limpar filtros → Resumo não traz o Story de volta', {skip}, async () => {
  const {context, page} = await abrir(IG25 + '&formato=story'); await pronta(page);
  await page.click('#aba-destaques'); assert.match(await page.textContent('#rede-painel'), /Filtro suspenso nesta aba:.*Story/);
  await limpar(page); await page.click('#aba-resumo');
  assert.equal(await sel(page, 'format-select'), 'all'); assert.doesNotMatch(page.url(), /formato=story/);
  await page.reload({waitUntil: 'networkidle'}); await pronta(page); assert.equal(await sel(page, 'format-select'), 'all');
  await context.close();
});

// ---------- 2. Exportação a partir de Stories ----------
function csvRegistros(texto) {                                  // CSV com ';' e aspas; campos podem ter quebra de linha
  const rows = []; let cur = [], f = '', q = false; const s = texto.replace(/^\ufeff/, '');
  for (let i = 0; i < s.length; i++) {
    const c = s[i];
    if (q) { if (c === '"' && s[i + 1] === '"') { f += '"'; i++; } else if (c === '"') q = false; else f += c; }
    else if (c === '"') q = true; else if (c === ';') { cur.push(f); f = ''; } else if (c === '\n') { cur.push(f); rows.push(cur); cur = []; f = ''; } else if (c !== '\r') f += c;
  }
  if (f || cur.length) { cur.push(f); rows.push(cur); }
  const [cab, ...dados] = rows; return {cab, dados};
}
function zipEntradas(buf) {
  const out = {}; let e = buf.length - 22; while (buf.readUInt32LE(e) !== 0x06054b50) e--;
  const n = buf.readUInt16LE(e + 10); let p = buf.readUInt32LE(e + 16);
  for (let i = 0; i < n; i++) {
    const metodo = buf.readUInt16LE(p + 10), csz = buf.readUInt32LE(p + 20), nl = buf.readUInt16LE(p + 28), xl = buf.readUInt16LE(p + 30), cl = buf.readUInt16LE(p + 32), off = buf.readUInt32LE(p + 42);
    const nome = buf.toString('utf8', p + 46, p + 46 + nl), lh = off + 30 + buf.readUInt16LE(off + 26) + buf.readUInt16LE(off + 28);
    const corpo = buf.subarray(lh, lh + csz); out[nome] = metodo === 8 ? zlib.inflateRawSync(corpo) : corpo; p += 46 + nl + xl + cl;
  }
  return out;
}
function xlsxPlanilhas(buf) {                                   // {nome-da-aba: [[células…]…]}
  const ent = zipEntradas(buf), txt = n => ent[n]?.toString('utf8') ?? '';
  const compartilhadas = [...txt('xl/sharedStrings.xml').matchAll(/<si>([\s\S]*?)<\/si>/g)].map(m => [...m[1].matchAll(/<t[^>]*>([\s\S]*?)<\/t>/g)].map(x => x[1]).join(''));
  const dec = s => s.replace(/&lt;/g, '<').replace(/&gt;/g, '>').replace(/&quot;/g, '"').replace(/&apos;/g, "'").replace(/&amp;/g, '&');
  const nomes = [...txt('xl/workbook.xml').matchAll(/<sheet [^>]*name="([^"]+)"/g)].map(m => dec(m[1])), out = {};
  nomes.forEach((nome, i) => {
    out[nome] = [...txt(`xl/worksheets/sheet${i + 1}.xml`).matchAll(/<row[^>]*>([\s\S]*?)<\/row>/g)].map(r => [...r[1].matchAll(/<c ([^>]*?)(?:\/>|>([\s\S]*?)<\/c>)/g)].map(c => {
      const attrs = c[1], inner = c[2] || '', v = inner.match(/<v>([\s\S]*?)<\/v>/), t = inner.match(/<is>[\s\S]*?<t[^>]*>([\s\S]*?)<\/t>/);
      if (/t="s"/.test(attrs) && v) return compartilhadas[+v[1]]; if (t) return dec(t[1]); return v ? dec(v[1]) : '';
    }));
  });
  return out;
}
const num = s => { const d = String(s ?? '').replace(/[^\d]/g, ''); return /n\/d|^$/.test(String(s ?? '').trim()) || !d ? null : Number(d); };
const dataISO = s => /^\d{2}\/\d{2}\/\d{4}$/.test(s) ? s.split('/').reverse().join('-') : String(s).slice(0, 10);
const chaveReg = (d, v, a, r) => [dataISO(d), num(v), num(a), num(r)].join('|');
async function tabelaStories(page) {
  return (await page.$$eval('#rede-painel table tbody tr', rs => rs.map(r => [...r.cells].map(c => c.textContent.trim())))).map(c => chaveReg(c[0], c[1], c[2], c[3]));
}
async function exportar(page, tipoArquivo, conteudo) {
  await page.click('#btnExport'); await page.waitForSelector('#export-dialog[open]');
  if (conteudo) await page.selectOption('#export-content', conteudo);
  await page.selectOption('#export-format', tipoArquivo);
  const [d] = await Promise.all([page.waitForEvent('download'), page.click('#export-submit')]);
  return {nome: d.suggestedFilename(), buf: fs.readFileSync(await d.path())};
}

test('exportar pela aba Stories: Story vem selecionado, escopo explícito e outros formatos podem ser escolhidos', {skip}, async () => {
  const {context, page} = await abrir(IG25 + '&formato=reel&aba=stories'); await pronta(page);
  await page.click('#btnExport'); await page.waitForSelector('#export-dialog[open]');
  assert.equal(await sel(page, 'export-content'), 'story');
  assert.match(await page.textContent('#export-stories-note'), /aba Stories.*Story.*já vem selecionado/);
  const esc = await page.textContent('#export-escopo');
  assert.match(esc, /Será exportado: somente Instagram · 2º trimestre de 2025 · Story · arquivo XLSX/);
  assert.match(await page.textContent('#export-status'), /752 postagens selecionadas/);
  await page.selectOption('#export-content', 'reel');                                        // o usuário pode trocar
  assert.match(await page.textContent('#export-escopo'), /Reel/); assert.doesNotMatch(await page.textContent('#export-status'), /^752 /);
  await page.selectOption('#export-content', 'all'); assert.match(await page.textContent('#export-escopo'), /todos os formatos/);
  await page.keyboard.press('Escape');
  // fora da aba Stories o padrão continua sendo o filtro do painel
  await page.click('#aba-resumo'); await page.click('#btnExport'); await page.waitForSelector('#export-dialog[open]');
  assert.equal(await sel(page, 'export-content'), 'reel'); assert.equal(await page.$('#export-stories-note'), null);
  await context.close();
});

for (const [rede, ano, tri] of [['instagram', '2025', '2'], ['instagram', '2026', '3'], ['facebook', '2026', '4']]) {
  test(`registros exibidos = exportados na aba Stories (${rede} ${ano} T${tri}) em CSV e XLSX`, {skip}, async () => {
    const {context, page} = await abrir(`index.html?rede=${rede}&ano=${ano}&tipo=trimestre&tri=${tri}&formato=reel&aba=stories`); await pronta(page);
    if (!(await page.$$('#rede-painel table tbody tr')).length) { assert.match(await page.textContent('#rede-painel'), /n\/d|sem |nenhum|não há|indispon/i); await context.close(); return; }   // sem Stories no recorte: nada a exportar
    const exibidos = rede === 'instagram' ? await tabelaStories(page) : (await page.$$eval('#rede-painel table tbody tr', rs => rs.map(r => r.cells[0].textContent.trim())));
    const csv = csvRegistros((await exportar(page, 'csv')).buf.toString('utf8'));
    const xl = xlsxPlanilhas((await exportar(page, 'xlsx')).buf);
    if (!exibidos.length) { assert.equal(await page.$eval('#export-submit', b => b.disabled), true); await context.close(); return; }
    assert.equal(csv.dados.length, exibidos.length, 'CSV');
    const abaStories = Object.entries(xl).find(([nome, linhas]) => /stor/i.test(nome) && linhas.length > 1) || Object.entries(xl).find(([, l]) => l.length - 1 === exibidos.length);
    assert.ok(abaStories, 'XLSX sem planilha de Stories: ' + Object.keys(xl).join(', '));
    assert.equal(abaStories[1].length - 1, exibidos.length, 'XLSX');
    if (rede === 'instagram') {
      const ci = n => csv.cab.findIndex(h => h.startsWith(n));
      const doCsv = csv.dados.map(l => chaveReg(l[ci('Data de publicação')], l[ci('Visualizações')], l[ci('Alcance')], l[ci('Respostas')])).sort();
      assert.deepEqual(doCsv, [...exibidos].sort(), 'conteúdo do CSV difere da tabela');
      const cab = abaStories[1][0], xi = n => cab.findIndex(h => String(h).startsWith(n));
      const doXlsx = abaStories[1].slice(1).map(l => chaveReg(l[xi('Data de publicação')], l[xi('Visualizações')], l[xi('Alcance')], l[xi('Respostas')])).sort();
      assert.deepEqual(doXlsx, [...exibidos].sort(), 'conteúdo do XLSX difere da tabela');
    } else {
      assert.deepEqual(csv.dados.map(l => dataISO(l[csv.cab.findIndex(h => h.startsWith('Data de publicação'))])).sort(), exibidos.map(dataISO).sort());
    }
    await context.close();
  });
}

// ---------- 3. Independência das fontes ----------
const lenta = r => new Promise(() => {});                        // nunca responde
const indisponivel = r => r.fulfill({status: 500, body: 'indisponível'});
for (const [nome, tratador] of [['lenta (sem resposta)', lenta], ['indisponível (500)', indisponivel]]) {
  test(`audiência ${nome}: Análise estratégica e Relatórios carregam normalmente`, {skip}, async () => {
    for (const pagina of ['analise.html', 'relatorios.html']) {
      const {context, page, errors} = await abrir(pagina + '?ano=2026&tipo=trimestre&tri=3', {rotas: [[/metricool-audience\.json/, tratador]]}).catch(e => { throw e; });
      await page.waitForSelector('#area h1, #area h2, #area .analysis-tabs, #area .bar', {timeout: 15000});
      assert.ok((await page.textContent('#area')).length > 200, pagina + ' vazia');
      assert.doesNotMatch(await page.textContent('#area'), /Não foi possível carregar o painel/);
      if (pagina === 'analise.html') {
        const abas = page.locator('.analysis-tabs button'); assert.ok(await abas.count() >= 5);
        await abas.nth(4).click();                                                                // Audiência
        assert.match(await page.textContent('#area'), /Carregando audiência|Audiência indisponível/);
        await abas.nth(1).click(); assert.ok((await page.textContent('#area')).length > 200);       // as outras abas continuam
        assert.doesNotMatch(await page.textContent('#area'), /Principais cidades do público · .*0%/);
      }
      assert.deepEqual(errors, []); await context.close();
    }
  });
  test(`audiência ${nome}: painel das redes mantém as demais abas e informa a indisponibilidade sem zeros`, {skip}, async () => {
    const {context, page, errors} = await abrir('index.html?rede=instagram&ano=2026&tipo=trimestre&tri=3', {rotas: [[/metricool-audience\.json/, tratador]]}); await pronta(page);
    assert.match(await page.textContent('#rede-painel'), /Panorama do período/);
    for (const id of ['formatos', 'destaques', 'stories']) { await page.click('#aba-' + id); assert.ok((await page.textContent('#rede-painel')).length > 150, id); }
    await page.click('#aba-audiencia');
    assert.match(await page.textContent('#audiencia-status'), /Carregando audiência|indisponíveis no momento/);
    if (tratador === indisponivel) {
      await page.waitForFunction(() => /indisponíveis no momento/.test(document.getElementById('audiencia-status')?.textContent || ''));
      assert.match(await page.textContent('#audiencia-status'), /nenhum valor é substituído por zero/);
      assert.equal(await page.isHidden('#audience'), true);
    }
    await page.click('#aba-resumo'); assert.match(await page.textContent('#rede-painel'), /Panorama do período/);
    assert.deepEqual(errors, []); await context.close();
  });
}
test('audiência disponível: o aviso de carregamento some e os dados aparecem', {skip}, async () => {
  const {context, page} = await abrir('index.html?rede=instagram&ano=2026&tipo=trimestre&tri=3&aba=audiencia'); await pronta(page);
  await page.waitForFunction(() => document.getElementById('audiencia-status')?.textContent === '');
  assert.equal(await page.isVisible('#audience'), true); assert.match(await page.textContent('#audience'), /De onde são os seguidores/);
  await context.close();
});

// ---------- 4. Compatibilidade (sem URLSearchParams.size) ----------
test('links legados preservam filtros mesmo sem URLSearchParams.size', {skip}, async () => {
  const semSize = {url: 'index.html?acao=relatorios&ano=2026&tipo=trimestre&tri=3&rede=instagram'};
  const ctx = await browser.newContext(); const page = await ctx.newPage();
  await page.route(/supabase\.co/, r => r.fulfill({status: 200, contentType: 'application/json', headers: {'access-control-allow-origin': '*'}, body: '[]'}));
  await page.route(/fonts\./, r => r.abort());
  await page.addInitScript(() => { try { delete URLSearchParams.prototype.size; } catch (_) {} Object.defineProperty(URLSearchParams.prototype, 'size', {get() { return undefined; }, configurable: true}); });
  await page.goto(base + semSize.url, {waitUntil: 'networkidle'});
  assert.match(page.url(), /relatorios\.html\?/); assert.match(page.url(), /ano=2026/); assert.match(page.url(), /tri=3/); assert.match(page.url(), /rede=instagram/); assert.doesNotMatch(page.url(), /acao=/);
  await page.goto(base + 'index.html?ano=2026&tipo=trimestre&tri=3#strategic-analysis', {waitUntil: 'networkidle'});
  assert.match(page.url(), /analise\.html/);
  await page.goto(base + 'index.html#strategic-analysis', {waitUntil: 'networkidle'}); assert.match(page.url(), /analise\.html(\?|$)/); assert.doesNotMatch(page.url(), /#strategic/);
  await ctx.close();
});
test('navegacao.js não usa URLSearchParams.size', () => {
  assert.doesNotMatch(fs.readFileSync(path.join(ROOT, 'historico/interface/navegacao.js'), 'utf8'), /params\.size|\.size\?/);
});

// ---------- 5. Páginas independentes e impressão explícita ----------
test('Análise e Relatórios são páginas próprias e a impressão exige ação explícita', {skip}, async () => {
  for (const p of ['analise.html', 'relatorios.html']) {
    const {context, page, errors} = await abrir(p + '?ano=2026&tipo=trimestre&tri=3');
    await page.evaluate(() => { window.__prints = 0; window.print = () => { window.__prints++; }; });
    await page.waitForSelector('#area'); await page.waitForTimeout(800);
    assert.equal(await page.evaluate(() => window.__prints), 0, p + ' imprimiu sem ação');
    assert.equal(new URL(page.url()).pathname.endsWith(p), true);
    assert.equal(await page.getAttribute('body', 'data-pagina'), p.replace('.html', ''));
    if (p === 'relatorios.html') {
      for (const t of ['Imprimir', 'imprimir']) { const b = await page.$(`#area button:has-text("${t}")`); if (b) { await b.click(); break; } }
      assert.ok(await page.evaluate(() => window.__prints) <= 1);
    }
    assert.deepEqual(errors, []); await context.close();
  }
  const {context, page} = await abrir('index.html?rede=instagram&ano=2026&tipo=trimestre&tri=3'); await pronta(page);
  assert.equal(await page.$('#area'), null);                                                    // o painel das redes não embute Análise nem Relatórios
  assert.deepEqual(await page.$$eval('#app-nav a', a => a.map(x => x.getAttribute('href')).filter(h => /analise|relatorios/.test(h))), ['analise.html', 'relatorios.html']);
  await context.close();
});

// ---------- acessibilidade com Montserrat ----------
test('axe WCAG 2.2 AA com Montserrat: abas Stories e Audiência (desktop e celular) e diálogo de exportação', {skip: skip || (axeSource ? false : 'axe-core não instalado')}, async () => {
  for (const w of [1366, 390]) {
    const {context, page, errors} = await abrir('index.html?rede=instagram&ano=2025&tipo=trimestre&tri=2&formato=reel&aba=stories', {width: w, montserrat: true}); await pronta(page);
    await page.evaluate(() => document.fonts.ready);
    const rodar = async rotulo => { await page.addScriptTag({content: axeSource}); const v = await page.evaluate(async () => (await axe.run(document, {runOnly: ['wcag2a', 'wcag2aa', 'wcag21aa', 'wcag22aa']})).violations.map(x => x.id + ' ' + x.nodes.slice(0, 2).map(n => n.target.join(' ')).join(' ; '))); assert.deepEqual(v, [], `${rotulo} ${w}px`); };
    await rodar('stories'); await page.click('#btnExport'); await page.waitForSelector('#export-dialog[open]'); await rodar('exportação'); await page.keyboard.press('Escape');
    await page.click('#aba-audiencia'); await page.waitForTimeout(400); await rodar('audiência');
    if (fontDir) assert.equal(await page.evaluate(() => [...document.fonts].some(x => x.family.replace(/"/g, '') === 'Montserrat' && x.status === 'loaded')), true);
    assert.deepEqual(errors, []); await context.close();
  }
});

test('Análise e planilha do relatório mantêm o recorte de Reels, sem filtrar Stories', {skip}, async () => {
  const {context,page,errors} = await abrir('analise.html?ano=2026&tipo=trimestre&tri=3&rede=instagram&formato=reel',{montserrat:true});
  try {
    const feed = num(await page.locator('.kpis div:first-child b').innerText());
    const saves = num(await page.locator('[data-metric="saved"] b').innerText());
    assert.ok(feed > 0);
    await page.getByRole('button',{name:'Montar relatório'}).click();
    await page.waitForSelector('.report-page');
    await page.getByLabel('Modelo',{exact:true}).selectOption('2');
    const [file] = await Promise.all([page.waitForEvent('download'),page.getByText('Excel',{exact:true}).click()]);
    const wb = xlsxPlanilhas(fs.readFileSync(await file.path()));
    assert.deepEqual(Object.keys(wb),['Instagram']);
    const campo = key => wb.Instagram.find(r=>r[0]===key)?.[1];
    assert.match(campo('Formato do feed'),/reel/i);
    assert.equal(num(campo('Publicações')),feed);
    assert.equal(num(campo('Salvamentos')),saves);
    assert.equal(num(campo('Stories observados')),425);
    assert.equal(num(campo('Respostas')),5);
    assert.deepEqual(errors,[]);
  } finally { await context.close(); }
});
