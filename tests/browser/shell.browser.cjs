'use strict';
// E1 — comportamento do shell no navegador: sem rolagem horizontal em 8 larguras, menu recolhível acessível (teclado),
// largura fluida, axe WCAG 2.2 AA e fonte Montserrat carregada × alternativa. Offline: Supabase interceptado.
// Executar: node --test tests/browser/*.cjs  (requer playwright; axe-core e @fontsource/montserrat são opcionais).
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
const WIDTHS = [320, 375, 390, 412, 768, 1024, 1366, 1920];
const PAGES = [['index.html?rede=facebook', 'Facebook'], ['index.html?rede=instagram', 'Instagram'], ['rgi.html', 'RGI']];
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

async function open(width, url, {montserrat = false} = {}) {
  const context = await browser.newContext({viewport: {width, height: width < 600 ? 800 : 900}});
  const page = await context.newPage(), errors = [];
  page.on('pageerror', e => errors.push(e.message));
  await page.route(/supabase\.co/, r => r.fulfill({status: 200, contentType: 'application/json', headers: {'access-control-allow-origin': '*'}, body: '[]'}));
  if (montserrat) {
    await page.route(/fonts\.googleapis\.com/, r => r.fulfill({contentType: 'text/css', body: [400, 500, 600, 700, 800].map(w => `@font-face{font-family:Montserrat;font-weight:${w};src:url(https://fonts.gstatic.com/m/${w}.woff2) format('woff2')}`).join('')}));
    await page.route(/fonts\.gstatic\.com\/m\/(\d+)\.woff2/, r => r.fulfill({contentType: 'font/woff2', body: fs.readFileSync(path.join(fontDir, `montserrat-latin-${r.request().url().match(/m\/(\d+)\./)[1]}-normal.woff2`))}));
  } else await page.route(/fonts\.(googleapis|gstatic)\.com/, r => r.abort());
  await page.goto(base + url, {waitUntil: 'networkidle'});
  if (!url.startsWith('rgi')) await page.waitForSelector('.stat-card');
  await page.evaluate(() => document.fonts.ready);
  return {context, page, errors};
}
const overflow = page => page.evaluate(() => {
  const W = document.documentElement.clientWidth, off = [];
  document.querySelectorAll('body *').forEach(e => {
    const c = e.getBoundingClientRect(); if (!c.width || c.right <= W + 1 || getComputedStyle(e).position === 'fixed') return;
    for (let a = e.parentElement; a; a = a.parentElement) { const o = getComputedStyle(a).overflowX; if ((o === 'auto' || o === 'scroll' || o === 'hidden') && a.getBoundingClientRect().right <= W + 1) return; }
    off.push(e.tagName + '.' + String(e.className).slice(0, 30) + '@' + Math.round(c.right));
  });
  return {sw: document.documentElement.scrollWidth, W, off: off.slice(0, 5)};
});

for (const w of WIDTHS) for (const [url, nome] of PAGES) {
  test(`sem rolagem horizontal, corte ou sobreposição: ${nome} em ${w}px (menu fechado e aberto)`, {skip}, async () => {
    const {context, page, errors} = await open(w, url);
    assert.deepEqual(errors, []);
    let m = await overflow(page); assert.ok(m.sw <= m.W, `scrollWidth ${m.sw} > ${m.W}`); assert.deepEqual(m.off, []);
    if (w <= 850) {
      await page.click('#nav-toggle');
      m = await overflow(page); assert.ok(m.sw <= m.W, 'menu aberto: scrollWidth ' + m.sw); assert.deepEqual(m.off, []);
      // itens do menu não se sobrepõem
      const boxes = await page.$$eval('#app-nav .nav-item', els => els.map(e => { const r = e.getBoundingClientRect(); return [r.top, r.bottom, r.left, r.right]; }));
      for (let i = 1; i < boxes.length; i++) assert.ok(boxes[i][0] >= boxes[i - 1][1] - 0.5, 'itens do menu sobrepostos');
      assert.ok(boxes.every(b => b[3] <= w), 'item do menu cortado');
    }
    await context.close();
  });
}

test('desktop: cabeçalho em toda a largura, menu rente à borda esquerda e conteúdo fluido (sem limite de 1360px)', {skip}, async () => {
  for (const w of [1366, 1920, 2560]) {
    const {context, page} = await open(w, 'index.html?rede=facebook');
    const g = await page.evaluate(() => { const r = s => document.querySelector(s).getBoundingClientRect(); const wrap = r('.top > .wrap'), nav = r('#app-nav'), main = r('main.wrap'), img = r('.brand img'), toggle = getComputedStyle(document.querySelector('#nav-toggle')).display; return {W: innerWidth, wrapW: wrap.width, wrapL: wrap.left, navL: nav.left, navW: nav.width, mainW: main.width, mainR: main.right, imgH: img.height, toggle}; });
    assert.equal(g.wrapW, g.W, 'cabeçalho ocupa toda a largura'); assert.equal(g.wrapL, 0);
    assert.equal(g.navL, 0); assert.equal(g.navW, 220);
    assert.equal(g.mainR, g.W); assert.ok(g.mainW >= g.W - 220 - 1, `conteúdo ${g.mainW} deveria ocupar ${g.W - 220}`);
    assert.equal(Math.round(g.imgH), 44, 'logomarca com 44px de altura (Clipping)');
    assert.equal(g.toggle, 'none', 'sem botão de menu no desktop');
    await context.close();
  }
});

test('desktop: menu lateral com Clipping — 48–49px por item, ícones 21px, grupos rotulados, item ativo com borda/fundo de destaque', {skip}, async () => {
  const {context, page} = await open(1366, 'index.html?rede=facebook');
  const m = await page.evaluate(() => ({
    labels: [...document.querySelectorAll('.app-nav-label')].map(e => e.textContent.trim()),
    items: [...document.querySelectorAll('#app-nav .nav-item')].map(e => e.querySelector('span').textContent.trim()),
    h: [...document.querySelectorAll('#app-nav .nav-item')].map(e => Math.round(e.getBoundingClientRect().height)),
    icon: [...document.querySelectorAll('#app-nav .nav-item svg')].map(e => Math.round(e.getBoundingClientRect().width)),
    sel: getComputedStyle(document.querySelector('#tab-facebook')).backgroundColor + '|' + getComputedStyle(document.querySelector('#tab-facebook')).borderColor,
    font: getComputedStyle(document.querySelector('#tab-facebook')).fontSize + ' ' + getComputedStyle(document.querySelector('#tab-facebook')).fontWeight
  }));
  assert.deepEqual(m.labels, ['Navegação', 'Redes sociais', 'Inteligência estratégica', 'Prestação de contas', 'Sistema']);
  assert.deepEqual(m.items, ['Visão geral', 'Facebook', 'Instagram', 'Análise estratégica', 'Relatórios', 'Indicador RGI', 'Status das coletas']);
  assert.ok(m.h.every(h => h >= 48 && h <= 49), 'min-height 48px do Clipping (49px com a borda de 1px): ' + m.h.join()); assert.ok(m.icon.every(w => w === 21));
  assert.equal(m.sel, 'rgb(234, 240, 253)|rgb(29, 78, 216)'); assert.equal(m.font, '13px 800');
  await context.close();
});

test('celular: menu recolhido por padrão, botão com aria-expanded, Enter/Espaço abrem, Esc fecha e devolve o foco, escolher destino fecha', {skip}, async () => {
  const {context, page} = await open(390, 'index.html?rede=facebook');
  const st = () => page.evaluate(() => ({exp: document.getElementById('nav-toggle').getAttribute('aria-expanded'), hidden: document.getElementById('app-nav').hidden, vis: document.getElementById('app-nav').getBoundingClientRect().height > 0}));
  assert.deepEqual(await st(), {exp: 'false', hidden: true, vis: false});
  await page.focus('#nav-toggle'); await page.keyboard.press('Enter');
  assert.deepEqual(await st(), {exp: 'true', hidden: false, vis: true});
  await page.keyboard.press('Escape');
  assert.deepEqual(await st(), {exp: 'false', hidden: true, vis: false});
  assert.equal(await page.evaluate(() => document.activeElement.id), 'nav-toggle');
  await page.keyboard.press('Space'); assert.equal((await st()).exp, 'true');
  assert.equal(await page.evaluate(() => document.activeElement.textContent.trim()), 'Visão geral', 'ao abrir, o foco vai para o primeiro item do menu (Visão geral, E3)');
  await page.focus('#tab-facebook'); await page.keyboard.press('ArrowDown'); // setas continuam alternando as abas de rede
  await page.waitForFunction(() => document.body.dataset.network === 'instagram');
  await page.click('#tab-instagram'); assert.equal((await st()).hidden, true, 'escolher destino recolhe o menu');
  await page.click('#nav-toggle'); await page.click('[href="analise.html"]');
  await page.waitForSelector('.analysis-tabs');
  assert.deepEqual(await st(), {exp:'false', hidden:true, vis:false});
  // ao alargar a janela, o menu volta fixo e sem botão
  await page.setViewportSize({width: 1200, height: 800});
  await page.waitForFunction(() => !document.getElementById('app-nav').hidden); // o evento matchMedia é assíncrono
  assert.deepEqual(await st(), {exp: 'false', hidden: false, vis: true});
  assert.equal(await page.evaluate(() => getComputedStyle(document.getElementById('nav-toggle')).display), 'none');
  await context.close();
});

test('celular: ao escolher Facebook/Instagram pelo teclado, o foco vai ao título da página após o menu se fechar; Esc devolve o foco ao botão', {skip}, async () => {
  for (const [alvo, titulo, aba] of [['instagram', 'Instagram', '#tab-instagram'], ['facebook', 'Facebook', '#tab-facebook']]) {
    const {context, page} = await open(390, alvo === 'instagram' ? 'index.html?rede=facebook' : 'index.html?rede=instagram');
    await page.focus('#nav-toggle'); await page.keyboard.press('Enter');
    await page.focus(aba); await page.keyboard.press('Enter');
    await page.waitForFunction(t => document.body.dataset.network === t, alvo);
    await page.waitForFunction(() => document.getElementById('app-nav').hidden);
    await page.waitForTimeout(300);
    const f = await page.evaluate(() => ({id: document.activeElement.id, txt: document.activeElement.textContent.trim(), tag: document.activeElement.tagName}));
    assert.deepEqual(f, {id: 'page-title', txt: titulo, tag: 'H2'}, 'foco no título de ' + titulo);
    assert.equal(await page.getAttribute('#nav-toggle', 'aria-expanded'), 'false');
    // Esc continua devolvendo o foco ao botão do menu
    await page.focus('#nav-toggle'); await page.keyboard.press('Enter'); await page.keyboard.press('Escape');
    assert.equal(await page.evaluate(() => document.activeElement.id), 'nav-toggle');
    await context.close();
  }
});

test('celular: foco no título também funciona com a seleção por clique/toque e no desktop o foco permanece na aba', {skip}, async () => {
  let {context, page} = await open(390, 'index.html?rede=facebook');
  await page.click('#nav-toggle'); await page.click('#tab-instagram');
  await page.waitForFunction(() => document.body.dataset.network === 'instagram'); await page.waitForTimeout(300);
  assert.equal(await page.evaluate(() => document.activeElement.id), 'page-title');
  await context.close();
  ({context, page} = await open(1366, 'index.html?rede=facebook'));
  await page.click('#tab-instagram'); await page.waitForFunction(() => document.body.dataset.network === 'instagram'); await page.waitForTimeout(300);
  assert.equal(await page.evaluate(() => document.activeElement.id), 'tab-instagram');
  await context.close();
});

test('celular: alvos do menu com pelo menos 44px de altura e botão de menu com nome acessível', {skip}, async () => {
  const {context, page} = await open(320, 'index.html?rede=facebook');
  const b = await page.evaluate(() => { const r = document.getElementById('nav-toggle').getBoundingClientRect(); return [r.width, r.height, document.getElementById('nav-toggle').getAttribute('aria-label')]; });
  assert.ok(b[0] >= 44 && b[1] >= 44); assert.equal(b[2], 'Menu de navegação');
  await page.click('#nav-toggle');
  assert.ok((await page.$$eval('#app-nav .nav-item', els => els.map(e => e.getBoundingClientRect().height))).every(h => h >= 44));
  await context.close();
});

test('links atuais preservados: ?rede=instagram, rgi.html, analise.html e retorno do RGI ao painel', {skip}, async () => {
  let {context, page} = await open(1366, 'index.html?rede=instagram');
  assert.equal(await page.getAttribute('#tab-instagram', 'aria-selected'), 'true');
  assert.equal(await page.getAttribute('#app-nav [href="rgi.html"]', 'href'), 'rgi.html');
  assert.equal(await page.getAttribute('#app-nav [href="analise.html"]', 'href'), 'analise.html');
  await context.close();
  ({context, page} = await open(1366, 'rgi.html'));
  assert.equal(await page.getAttribute('#app-nav [aria-current=page]', 'href'), 'rgi.html');
  assert.equal(await page.getAttribute('#app-nav [href="index.html?rede=instagram"]', 'href'), 'index.html?rede=instagram');
  await page.click('#app-nav [href="index.html?rede=facebook"]'); await page.waitForSelector('.stat-card');
  assert.match(page.url(), /index\.html(\?.*)?$/); // E2: a URL passa a refletir os filtros (compartilhável)
  await context.close();
});

test('botão Relatórios do menu abre a configuração antes da impressão', {skip}, async () => {
  const {context, page} = await open(1366, 'index.html?rede=facebook');
  await page.click('[href="relatorios.html"]'); await page.waitForSelector('.config'); assert.equal(await page.locator('dialog[open]').count(),0);
  await page.keyboard.press('Escape'); await context.close();
});

for (const w of WIDTHS) test(`acessibilidade: axe WCAG 2.2 AA em ${w}px (menu aberto no celular)`, {skip: skip || (axeSource ? false : 'axe-core não instalado')}, async () => {
  for (const url of ['index.html?rede=facebook', 'rgi.html']) {
    const {context, page} = await open(w, url);
    if (w <= 850) await page.click('#nav-toggle');
    await page.addScriptTag({content: axeSource});
    const v = await page.evaluate(async () => (await axe.run(document, {runOnly: ['wcag2a', 'wcag2aa', 'wcag21aa', 'wcag22aa']})).violations.map(x => x.id + ' ' + x.nodes.length + ' ' + x.nodes[0].target.join(' ')));
    assert.deepEqual(v, [], `${url} ${w}`);
    await context.close();
  }
});

test('fonte: Montserrat carregada e fonte alternativa (Arial) — sem rolagem horizontal nem corte nas duas situações', {skip: skip || (fontDir ? false : '@fontsource/montserrat não instalado (npm i @fontsource/montserrat)')}, async () => {
  for (const montserrat of [true, false]) for (const w of [320, 390, 1024, 1920]) {
    const {context, page} = await open(w, 'index.html?rede=facebook', {montserrat});
    const f = await page.evaluate(() => ({ok: [...document.fonts].some(x => x.family.replace(/"/g, '') === 'Montserrat' && x.status === 'loaded'), fam: getComputedStyle(document.querySelector('#tab-facebook')).fontFamily}));
    assert.equal(f.ok, montserrat, 'Montserrat ' + (montserrat ? 'deveria estar' : 'não deveria estar') + ' carregada');
    assert.match(f.fam, /Montserrat.*Arial/);
    if (w <= 850) await page.click('#nav-toggle');
    const m = await overflow(page); assert.ok(m.sw <= m.W, `${montserrat ? 'Montserrat' : 'Arial'} ${w}: scrollWidth ${m.sw}`); assert.deepEqual(m.off, []);
    // textos dos itens do menu e dos botões do cabeçalho cabem na caixa (sem corte)
    const cut = await page.$$eval('#app-nav .nav-item, .header-actions .button', els => els.filter(e => e.scrollWidth > e.clientWidth + 1).map(e => e.textContent.trim()));
    assert.deepEqual(cut, []);
    await context.close();
  }
});
