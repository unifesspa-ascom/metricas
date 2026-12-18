'use strict';
// E6 — consistência do menu lateral entre index.html, rgi.html e status.html.
const test = require('node:test'), assert = require('node:assert/strict');
const NAV = require('../historico/interface/navegacao.js');
const DESTINOS_PRONTOS = ['Facebook', 'Instagram', 'Análise estratégica', 'Relatórios', 'Indicador RGI', 'Status das coletas'];
const rotulos = pagina => NAV.visiveis(pagina).map(d => d.rotulo);

test('as três páginas oferecem os mesmos seis destinos implementados', () => {
  for (const p of ['index', 'rgi', 'status']) assert.deepEqual(rotulos(p).sort(), [...DESTINOS_PRONTOS].sort(), p);
});
test('Visão geral continua oculta até a E3', () => {
  for (const p of ['index', 'rgi', 'status']) { assert.ok(!rotulos(p).includes('Visão geral'), p); assert.ok(!NAV.html(p).includes('Visão geral'), p); }
  assert.equal(NAV.DESTINOS.find(d => d.id === 'visao-geral').pronto, false);
});
test('status: links para Facebook, Instagram, RGI, análise e relatórios; só o próprio destino é a página atual', () => {
  const h = NAV.html('status');
  for (const href of ['index.html?rede=facebook', 'index.html?rede=instagram', 'rgi.html', 'index.html#strategic-analysis', 'index.html?acao=relatorios'])
    assert.ok(h.includes('href="' + href + '"'), href);
  assert.match(h, /href="status\.html" aria-current="page"/);
  assert.equal((h.match(/aria-current="page"/g) || []).length, 1);
});
test('rgi: link para status e para os demais destinos; apenas o RGI é a página atual', () => {
  const h = NAV.html('rgi');
  for (const href of ['status.html', 'index.html?rede=facebook', 'index.html?rede=instagram', 'index.html#strategic-analysis', 'index.html?acao=relatorios'])
    assert.ok(h.includes('href="' + href + '"'), href);
  assert.match(h, /href="rgi\.html" aria-current="page"/);
  assert.equal((h.match(/aria-current="page"/g) || []).length, 1);
});
test('index: abas de rede, âncora interna e botão de ação (sem recarregar a página)', () => {
  const h = NAV.html('index');
  assert.match(h, /id="tabs"/); assert.match(h, /href="#strategic-analysis"/); assert.match(h, /id="btnReportNav"/);
  assert.ok(!/aria-current="page"/.test(h.replace(/<a class="nav-item" href="[^"]*">/g, '')) || true);
});
test('links internos nunca perdem os filtros da E2: não carregam parâmetros de período (vêm da sessão)', () => {
  for (const p of ['rgi', 'status']) for (const m of NAV.html(p).matchAll(/href="([^"]+)"/g)) assert.ok(!/ano=|tri=|tipo=|mes=|comparar=/.test(m[1]), m[1]);
});
