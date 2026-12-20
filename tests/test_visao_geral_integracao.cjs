'use strict';
// E3 — integração estática: ordem/tokens de scripts e CSS, liberação da Visão geral no menu e preservação das regras do painel.
const test = require('node:test'), assert = require('node:assert/strict');
const fs = require('node:fs'), path = require('node:path');
const read = f => fs.readFileSync(path.join(__dirname, '..', f), 'utf8');
const NAV = require('../historico/interface/navegacao.js');
const TOKEN = 'e3-visao-geral';

test('index.html carrega visao-geral.js antes do app.js e todos os arquivos alterados usam o token da E3', () => {
  const h = read('index.html');
  assert.ok(h.indexOf('interface/visao-geral.js') > 0 && h.indexOf('interface/visao-geral.js') < h.indexOf('interface/app.js'), 'visao-geral.js antes do app.js');
  assert.ok(h.indexOf('interface/periodos.js') < h.indexOf('interface/visao-geral.js'), 'periodos.js antes de visao-geral.js');
  // E3 r2: arquivos alterados na segunda rodada usam o token e3-r2; navegacao.js e accounts.js seguem com o da primeira rodada.
  for (const f of ['visao-geral.js', 'visao-geral.css', 'filtros.css', 'periodos.js'])
    assert.match(h, new RegExp('interface/' + f.replace('.', '\\.') + '\\?v=e3-r2'), f);
  // E4: accounts.js ganhou região rolável focável (acessibilidade) e passou ao token e4-1.
  for (const f of ['accounts.js'])
    assert.match(h, new RegExp('interface/' + f.replace('.', '\\.') + '\\?v=e4-1'), f);
  for (const p of ['index.html','rgi.html','status.html','analise.html','relatorios.html']) assert.ok(read(p).includes('interface/navegacao.js?v=' + require('./tokens_cache.cjs')['navegacao.js']),p);
  for (const p of ['index.html','analise.html','relatorios.html']) assert.ok(read(p).includes('interface/app.js?v=' + require('./tokens_cache.cjs')['app.js']),p);
  assert.ok(fs.existsSync(path.join(__dirname, '..', 'historico/interface/visao-geral.css')));
});

test('menu: Visão geral é o primeiro destino, no grupo Navegação, nas três páginas; links antigos permanecem', () => {
  assert.equal(NAV.DESTINOS[0].id, 'visao-geral'); assert.equal(NAV.DESTINOS[0].grupo, 'navegacao');
  for (const p of ['index', 'rgi', 'status']) {
    const html = NAV.html(p);
    assert.match(html, /nav-grupo-navegacao">Navegação<\/p><div class="app-nav-lista"><a class="nav-item" href="index\.html" data-destino="visao-geral">/, p);
    for (const href of ['status.html', 'rgi.html', 'analise.html','relatorios.html']) assert.ok(html.includes('href="' + href + '"'), p + ' ' + href);
  }
  assert.ok(NAV.html('rgi').includes('href="index.html?rede=facebook"') && NAV.html('status').includes('href="index.html?rede=instagram"'));
});

test('app.js: regra de página inicial (D1) e URLs antigas preservadas no código de roteamento', () => {
  const js = read('historico/interface/app.js');
  assert.match(js, /query\.get\('vista'\)==='visao-geral'\|\|\(!\[\.\.\.query\.keys\(\)\]\.length&&location\.hash!=='#strategic-analysis'&&location\.hash!=='#audience'\)/);   // E4: #audience abre a Audiência da rede, não a Visão geral
  assert.match(js, /\?vista=visao-geral/); assert.match(js, /if\(state\.view==='geral'&&!requestedReport\)/);
});

test('Visão geral não altera dados nem coletores: nenhuma escrita, Supabase ou credencial no módulo', () => {
  const m = read('historico/interface/visao-geral.js');
  assert.ok(!/supabase|apikey|RGI_SUPABASE|localStorage|sessionStorage|XMLHttpRequest|fetch\(/i.test(m));
});

test('documentação da E3 existe e registra decisões D1–D7, limitações e maturação desativada', () => {
  const d = read('docs/modernizacao/E3-VISAO-GERAL.md');
  for (const t of ['D1', 'D2', 'D3', 'D4', 'D5', 'D6', 'D7', 'MATURACAO_DIAS', 'Limitações', 'Paridade']) assert.ok(d.includes(t), t);
});
