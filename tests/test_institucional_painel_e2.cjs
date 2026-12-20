'use strict';
const test = require('node:test'), assert = require('node:assert/strict');
const I = require('../historico/interface/institucional.js');
const fs = require('node:fs'), path = require('node:path');
const doc = (...ind) => ({schema_version: 1, gerado_em: '2026-12-20T00:00:00Z', indicadores: ind});
const ind = (o = {}) => Object.assign({indicador: 'publicacoes', rede: 'instagram', formato: null, tipo_periodo: 'year', periodo: '2026', valor: 10, cobertura: null, situacao_tecnica: 'validated', versao: 1, publicado_em: '2026-12-19T10:00:00Z'}, o);

test('desativada por padrão: não consulta o arquivo', async () => {
  let chamou = false;
  assert.equal(I.habilitado, false);
  assert.equal(await I.carregar(async () => { chamou = true; return {ok: true, json: async () => doc()}; }), null);
  assert.equal(chamou, false);
});
test('habilitada explicitamente (teste): lê arquivo válido; inválido, 404 e erro de rede → null', async () => {
  const f = d => async () => ({ok: true, json: async () => d});
  assert.ok(await I.carregar(f(doc(ind())), {habilitado: true}));
  assert.equal(await I.carregar(f({schema_version: 2, indicadores: []}), {habilitado: true}), null);
  assert.equal(await I.carregar(f(doc(ind({segredo: 'x'}))), {habilitado: true}), null);   // campo fora da lista
  assert.equal(await I.carregar(async () => ({ok: false}), {habilitado: true}), null);
  assert.equal(await I.carregar(async () => { throw new Error('rede'); }, {habilitado: true}), null);
});
test('buscar usa a maior versão e devolve null (nunca 0) quando não há indicador', () => {
  const d = doc(ind({versao: 1, valor: 10}), ind({versao: 2, valor: 12}));
  assert.equal(I.buscar(d, {indicador: 'publicacoes', rede: 'instagram', periodo: '2026'}).valor, 12);
  assert.equal(I.buscar(d, {indicador: 'alcance', rede: 'instagram'}), null);
  assert.equal(I.buscar(null, {}), null);
});
test('apresentar: ausente é n/d; parcial acompanha a cobertura', () => {
  assert.equal(I.apresentar(null).texto, 'n/d');
  assert.equal(I.apresentar(ind({valor: null})).texto, 'n/d');
  const a = I.apresentar(ind({valor: 7, cobertura: 'Parcial: 10 de 100 publicações (10%)'}));
  assert.equal(a.texto, '7'); assert.equal(a.parcial, true); assert.match(a.ressalva, /10 de 100/);
});
test('conciliar: sem institucional não é divergência; divergência é mostrada', () => {
  assert.equal(I.conciliar(5, null).estado, 'sem_institucional');
  assert.equal(I.conciliar(null, ind()).estado, 'sem_painel');
  assert.equal(I.conciliar(10, ind()).estado, 'igual');
  const c = I.conciliar(8, ind()); assert.equal(c.estado, 'divergente'); assert.equal(c.diferenca, 2);
  assert.equal(I.conciliar(9, ind(), 1).estado, 'igual');
});
test('o painel ainda não carrega o módulo nem o arquivo (integração desligada)', () => {
  const idx = fs.readFileSync(path.join(__dirname, '..', 'index.html'), 'utf8');
  assert.ok(!idx.includes('institucional.js') && !idx.includes('institucional-publico'));
  assert.ok(!fs.existsSync(path.join(__dirname, '..', 'historico/data/institucional-publico.json')));
});
