'use strict';
// Seção "Consumo observado da API (Graph)" da página Status das coletas: limites internos preventivos (não oficiais da Meta).
const test = require('node:test'), assert = require('node:assert/strict');
const fs = require('node:fs'), path = require('node:path');
const ST = require('../historico/interface/status.js');
const root = path.join(__dirname, '..');
const read = f => fs.readFileSync(path.join(root, f), 'utf8');
const CFG = JSON.parse(read('historico/interface/status-config.json'));
const bloco = (c, cpu = 0, t = 0) => ({call_count_max: c, total_cputime_max: cpu, total_time_max: t});
const cat = uso => ({arquivos: [{caminho: 'dados/stories.json', uso_api: uso}]});
const usoDe = (app, bus = null, page = null) => ({janela_horas: 24, execucoes_janela: 8, execucoes_com_medicao: 6, ultima_medicao: '2026-12-19T13:30:00+00:00', categorias: {app, page, business_use_case: bus}});
const nivel = (...v) => ST.nivelUso(v, CFG);
const html = u => ST.usoApiHTML(cat(u), CFG);

test('limites operacionais preventivos: 50% atenção, 80% crítico, sem dado N/D (internos, não oficiais)', () => {
  assert.equal(CFG.consumo_api.atencao_percentual, 50); assert.equal(CFG.consumo_api.critico_percentual, 80);
  assert.match(CFG.consumo_api._doc, /NAO sao limites oficiais da Meta/);
  assert.equal(nivel(0, 0, 0), 'normal'); assert.equal(nivel(49.9), 'normal');
  assert.equal(nivel(50), 'atencao'); assert.equal(nivel(79.9), 'atencao');
  assert.equal(nivel(80), 'critico'); assert.equal(nivel(100, 3), 'critico');
  assert.equal(nivel(null, undefined), 'nd'); assert.equal(nivel(), 'nd');
  assert.equal(nivel(null, 12), 'normal');           // uma métrica ausente não anula a presente
});

test('zero legítimo aparece como 0% (normal), ausência como N/D', () => {
  const h = html(usoDe(bloco(0, 0, 0)));
  assert.match(h, /data-uso-nivel="normal"/); assert.match(h, /<td>0%<\/td>/); assert.doesNotMatch(h, /N\/D<\/td>/);
  const h2 = html(usoDe({call_count_max: 3, total_cputime_max: null, total_time_max: null}));
  assert.match(h2, /<td>3%<\/td>/); assert.equal((h2.match(/<td>N\/D<\/td>/g) || []).length, 2);
});

test('sem informações: N/D, nunca zero, com a data da última medição "n/d"', () => {
  for (const u of [undefined, null, {categorias: {app: null, page: null, business_use_case: null}, execucoes_com_medicao: 0, ultima_medicao: null}]) {
    const h = ST.usoApiHTML(cat(u), CFG);
    assert.match(h, /data-uso-nivel="nd"/); assert.match(h, /Sem informações de uso/); assert.match(h, /Última medição disponível: <strong>n\/d<\/strong>/); assert.doesNotMatch(h, /<table/);
  }
  assert.match(ST.usoApiHTML(null, CFG), /Sem informações de uso/);       // catálogo ausente: não quebra
  assert.match(ST.usoApiHTML({arquivos: 'x'}, CFG), /Sem informações de uso/);
});

test('consumo elevado: crítico com texto e símbolo (não só cor) e data/hora da última medição em Brasília', () => {
  const h = html(usoDe(bloco(85, 10, 20), {instagram: {...bloco(92, 5, 5), tempo_recuperacao_max_min: 14}}));
  assert.match(h, /data-uso-nivel="critico"/); assert.match(h, /✖<\/span> Crítico/);
  assert.match(h, /19\/12\/2026 às 10:30 \(horário de Brasília\)/);
  assert.match(h, /Recuperação de acesso estimada: 14 min/);
  assert.match(h, /Execuções com medição nas últimas 24 h: 6 de 8/);
});

test('múltiplos casos de uso e categorias são apresentados separadamente, sem soma', () => {
  const h = html(usoDe(bloco(10), {instagram: bloco(60), pages: bloco(5)}, bloco(1)));
  assert.match(h, /Aplicativo \(X-App-Usage\)/); assert.match(h, /Página \(X-Page-Usage\)/);
  assert.match(h, /Caso de uso: instagram/); assert.match(h, /Caso de uso: pages/);
  assert.equal((h.match(/<tr data-uso-nivel/g) || []).length, 4);
  assert.match(h, /<tr data-uso-nivel="atencao"><th scope="row">Caso de uso: instagram/);
  assert.match(h, /data-uso-nivel="atencao"><span aria-hidden="true">!<\/span> Atenção/);      // geral = maior
});

test('o texto deixa claro que os limites são internos e que volumes por permissão não são cota', () => {
  const h = html(usoDe(bloco(1)));
  assert.match(h, /não limites oficiais da Meta/); assert.match(h, /sem requisições adicionais/); assert.match(h, /não são somados nem equivalem a cota/);
});

test('valores maliciosos ou inválidos são escapados/ignorados', () => {
  const h = html(usoDe(bloco(5), {'<img src=x onerror=1>': bloco(1)}));
  assert.doesNotMatch(h, /<img/);
  assert.equal(ST.nivelUso([-1, 'x', NaN, Infinity], CFG), 'nd');
});

test('a seção entra na página e NÃO altera classificação nem contadores', () => {
  const mk = uso => ({schema_version: 1, gerado_em: new Date().toISOString(), arquivos: [{caminho: 'dados/stories.json', nome: 'stories.json', json_valido: true, registros: 3, coletado_em: new Date().toISOString(), precisao: 'hora', ...(uso ? {uso_api: uso} : {})}],
    execucoes: {disponivel: true, workflows: {}}, supabase: {disponivel: true, tabelas: {}}});
  const agora = new Date();
  const sem = ST.classificarTodas(CFG, mk(null), agora), com = ST.classificarTodas(CFG, mk(usoDe(bloco(99, 99, 99))), agora);
  assert.deepEqual(com.operacionais.map(i => [i.id, i.nivel, i.cor]), sem.operacionais.map(i => [i.id, i.nivel, i.cor]));
  assert.deepEqual(ST.resumir(com.operacionais, com.monitoramento), ST.resumir(sem.operacionais, sem.monitoramento));
  assert.match(ST.paginaHTML(CFG, mk(usoDe(bloco(1))), agora), /id="st-api">Consumo observado da API \(Graph\)/);
});

test('página, configuração e estilos versionados com novo token de cache', () => {
  for (const f of ['status.html', 'index.html', 'rgi.html']) assert.match(read(f), /interface\/status\.js\?v=e6-uso-api/, f);
  assert.match(read('status.html'), /status\.css\?v=e6-uso-api/);
});
