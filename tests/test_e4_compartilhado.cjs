'use strict';
// E4 — componentes compartilhados entre o painel das redes (análise individual) e a Análise estratégica (comparação entre redes).
const test = require('node:test'), assert = require('node:assert/strict');
const fs = require('node:fs'), path = require('node:path');
const read = f => fs.readFileSync(path.join(__dirname, '..', f), 'utf8');
const A = require('../historico/interface/audiencia.js');
const D = require('../historico/interface/app.js');
const snap = {collectedOn: '2026-12-17', networks: {instagram: {cities: [['Marabá', 40], ['Belém', 20.5], [null, 3], ['X', 'a']], countries: [['BR', 99]], hours: [[1, 2]]}, facebook: {cities: []}}};

test('audiência: validação, data e normalização únicas', () => {
  assert.equal(A.valido(snap), true);
  assert.equal(A.valido({collectedOn: '17/12/2026', networks: {}}), false);
  assert.equal(A.valido(null), false);
  assert.equal(A.dataBR(snap), '17/12/2026');
  assert.deepEqual(A.cidades(snap, 'Instagram'), [['Marabá', 40], ['Belém', 20.5]]);       // descarta linhas inválidas, não inventa zero
  assert.deepEqual(A.cidades(snap, 'instagram', 1), [['Marabá', 40]]);
  assert.deepEqual(A.cidades(snap, 'tiktok'), []); assert.deepEqual(A.paises(snap, 'instagram'), [['BR', 99]]);
  assert.equal(A.horas(snap, 'facebook'), null);
});
test('audiência: uma única requisição por URL; falhas viram null', async () => {
  let n = 0;
  const ok = async () => { n++; return {ok: true, json: async () => snap}; };
  const [a, b] = await Promise.all([A.carregar('x://a', ok), A.carregar('x://a', ok)]);
  assert.equal(n, 1); assert.equal(a, b);
  assert.equal(await A.carregar('x://404', async () => ({ok: false})), null);
  assert.equal(await A.carregar('x://ruim', async () => ({ok: true, json: async () => ({collectedOn: 'x'})})), null);
  assert.equal(await A.carregar('x://erro', async () => { throw new Error('rede'); }), null);
});
test('formatos: rótulo, contagem e resumo compartilhados; sem soma entre formatos; n/d não vira zero', () => {
  assert.equal(D.formatLabel('reel'), 'Reel'); assert.equal(D.formatLabel(undefined), 'Sem classificação');
  assert.deepEqual(D.contarRotulos(['Reel', 'Imagem', 'Reel', 'Carrossel']), [['Reel', 2], ['Carrossel', 1], ['Imagem', 1]]);   // empate: ordem alfabética
  const r = (format, views) => ({format, group: 'instagram-posts', network: 'instagram', metrics: views === undefined ? {} : {views, likes: 1, comments: 1, shares: 1, saved: 1}});
  const s = D.resumoPorFormato([r('reel', 10), r('reel', 5), r('image', undefined), r('image', undefined)]);
  assert.deepEqual(s.map(x => [x.label, x.count]), [['Imagem', 2], ['Reel', 2]]);
  const reel = s.find(x => x.format === 'reel'), img = s.find(x => x.format === 'image');
  assert.equal(reel.views.value, 15); assert.equal(img.views.value, null);                  // sem valor informado = n/d
  assert.equal(s.some(x => /total/i.test(x.label)), false);
});
test('painel das redes e Análise usam os mesmos módulos (audiência, formatos, abas)', () => {
  const areas = read('historico/interface/areas.js'), aud = read('historico/interface/audience.js'), app = read('historico/interface/app.js');
  assert.ok(!/metricool-audience\.json/.test(aud.replace(/new URL\('\.\.\/data\/metricool-audience\.json'[^)]*\)/, '')), 'audience.js não carrega o arquivo por conta própria');
  assert.ok(!/fetch\(\s*["']historico\/data\/metricool-audience/.test(areas));
  assert.match(areas, /AUDIENCIA\.carregar/); assert.match(aud, /AUDIENCIA\.carregar/);
  assert.match(areas, /dashboard\.contarRotulos/); assert.match(areas, /dashboard\.formatLabel/);
  assert.match(app, /resumoPorFormato\(records\(\)\)/);
  assert.match(areas, /ui-abas/); assert.match(app, /rede-abas ui-abas/); assert.match(app, /rede-aba ui-aba/);
  for (const f of ['index.html', 'analise.html', 'relatorios.html']) {
    const h = read(f);
    assert.match(h, /interface\/abas\.css\?v=e4-2/, f);
    assert.ok(h.indexOf('interface/audiencia.js') > 0 && h.indexOf('interface/audiencia.js') < Math.max(h.indexOf('interface/audience.js'), h.indexOf('interface/areas.js')), f + ': audiencia.js antes dos consumidores');
  }
  assert.ok(fs.existsSync(path.join(__dirname, '..', 'historico/interface/abas.css')));
});
