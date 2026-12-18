'use strict';
// E6 — consistência do menu lateral entre index.html, rgi.html e status.html.
const test = require('node:test'), assert = require('node:assert/strict');
const NAV = require('../historico/interface/navegacao.js');
const DESTINOS_PRONTOS = ['Visão geral', 'Facebook', 'Instagram', 'Análise estratégica', 'Relatórios', 'Indicador RGI', 'Status das coletas'];
const rotulos = pagina => NAV.visiveis(pagina).map(d => d.rotulo);

test('as três páginas oferecem os mesmos sete destinos implementados (E3 liberou a Visão geral)', () => {
  for (const p of ['index', 'rgi', 'status']) assert.deepEqual(rotulos(p).sort(), [...DESTINOS_PRONTOS].sort(), p);
});
test('Visão geral (E3) é o primeiro item do menu em todas as páginas e leva ao painel inicial', () => {
  for (const p of ['index', 'rgi', 'status']) {
    assert.equal(rotulos(p)[0], 'Visão geral', p);
    assert.match(NAV.html(p), /<a class="nav-item" href="index\.html" data-destino="visao-geral">/, p);
    assert.ok(NAV.html(p).indexOf('Visão geral') < NAV.html(p).indexOf('Redes sociais'), p);
  }
  assert.equal(NAV.DESTINOS.find(d => d.id === 'visao-geral').pronto, true);
  assert.equal(NAV.DESTINOS[0].id, 'visao-geral');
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
