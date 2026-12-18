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
const AGORA = new Date('2026-12-19T14:00:00Z');
const html = (u, agora = AGORA) => ST.usoApiHTML(cat(u), CFG, agora);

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
    const h = ST.usoApiHTML(cat(u), CFG, AGORA);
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
  assert.match(h, /6 de 8 execuções com medição/);   // texto agora no bloco de cobertura
});

test('múltiplos casos de uso e categorias são apresentados separadamente, sem soma', () => {
  const h = html(usoDe(bloco(10), {instagram: bloco(60), pages: bloco(5)}, bloco(1)));
  assert.match(h, /Aplicativo \(X-App-Usage\)/); assert.match(h, /Página \(X-Page-Usage\)/);
  assert.match(h, /Caso de uso: instagram/); assert.match(h, /Caso de uso: pages/);
  assert.equal((h.match(/<tr data-uso-nivel/g) || []).length, 4);
  assert.match(h, /<tr data-uso-nivel="atencao"><th scope="row">Caso de uso: instagram/);
  assert.match(h, /data-uso-nivel="atencao"[^>]*><span aria-hidden="true">!<\/span> Atenção/);      // geral = maior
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
  for (const f of ['status.html', 'index.html', 'rgi.html']) assert.match(read(f), /interface\/status\.js\?v=e6-uso-cobertura/, f);
  assert.match(read('status.html'), /status\.css\?v=e6-uso-cobertura/);
});

const usoCob = (extra = {}, ult = '2026-12-19T13:30:00+00:00') => ({...usoDe(bloco(10)), ultima_medicao: ult, ...extra});

test('atualidade: medição antiga nunca é apresentada como atual; data/hora aparecem', () => {
  assert.equal(CFG.consumo_api.desatualizada_horas, 6);
  const fresca = html(usoCob({respostas_total: 10, respostas_com_cabecalho: 10, cobertura: 'integral', execucoes_com_medicao: 8}));
  assert.match(fresca, /data-uso-atualidade="atual"/); assert.doesNotMatch(fresca, /Medição desatualizada/); assert.doesNotMatch(fresca, /Desatualizado/);
  assert.match(fresca, /19\/12\/2026 às 10:30/);
  const velha = html(usoCob({respostas_total: 10, respostas_com_cabecalho: 10, cobertura: 'integral'}, '2026-12-18T10:00:00+00:00'));
  assert.match(velha, /data-uso-atualidade="desatualizada"/); assert.match(velha, /Desatualizado/);
  assert.match(velha, /Medição desatualizada\./); assert.match(velha, /18\/12\/2026 às 07:00/); assert.match(velha, /não representa o consumo atual/);
  assert.doesNotMatch(velha, /há há/);
  const limite = html(usoCob({}, '2026-12-19T08:00:00+00:00')); assert.match(limite, /data-uso-atualidade="atual"/);   // exatamente 6 h
  const passou = html(usoCob({}, '2026-12-19T07:59:00+00:00')); assert.match(passou, /data-uso-atualidade="desatualizada"/);
  const futuro = html(usoCob({}, '2026-12-20T12:00:00+00:00')); assert.match(futuro, /data-uso-atualidade="desatualizada"/);   // relógio incoerente
  assert.match(html(usoCob({}, 'lixo')), /data-uso-atualidade="desatualizada"/);
});

test('cobertura: integral, parcial e ausente, com "X de Y respostas" e a ressalva', () => {
  const i = html(usoCob({respostas_total: 20, respostas_com_cabecalho: 20, cobertura: 'integral', execucoes_com_medicao: 8, execucoes_janela: 8}));
  assert.match(i, /Cobertura das medições: integral\./); assert.match(i, /20 de 20 respostas da API trouxeram cabeçalhos de uso válidos \(100%\)/);
  assert.doesNotMatch(i, /não garante disponibilidade/); assert.match(i, /data-uso-cobertura="integral"/); assert.match(i, /Baixo|Normal/);
  const p = html(usoCob({respostas_total: 20, respostas_com_cabecalho: 5, cobertura: 'parcial'}));
  assert.match(p, /Cobertura das medições: parcial\./); assert.match(p, /5 de 20 respostas.*\(25%\)/);
  assert.match(p, /Consumo baixo com cobertura parcial não garante disponibilidade da API/);
  assert.match(p, /Baixo, cobertura parcial/); assert.doesNotMatch(p.match(/<p class="status-uso-resumo">.*?<\/p>/)[0], /✔/);
  const n = ST.usoApiHTML(cat({...usoDe(null), execucoes_com_medicao: 0, ultima_medicao: null, respostas_total: 12, respostas_com_cabecalho: 0, cobertura: 'nenhuma'}), CFG, AGORA);
  assert.match(n, /Cobertura das medições: ausente\./); assert.match(n, /0 de 12 respostas/); assert.match(n, /não garante disponibilidade/);
  const semContagem = html(usoCob({cobertura: undefined, respostas_total: undefined, respostas_com_cabecalho: undefined}));
  assert.match(semContagem, /Quantidade de respostas indisponível \(N\/D\)/); assert.match(semContagem, /Cobertura das medições: (parcial|integral)/);
});

test('coberturas parcial/ausente nunca resultam em selo verde de normalidade; crítico continua crítico', () => {
  const h = html(usoCob({respostas_total: 20, respostas_com_cabecalho: 5, cobertura: 'parcial'}, '2026-12-19T13:30:00+00:00'));
  assert.doesNotMatch(h.match(/<p class="status-uso-resumo">.*?<\/p>/)[0], /data-cor="verde"/);
  const c = ST.usoApiHTML(cat({...usoCob({respostas_total: 20, respostas_com_cabecalho: 5, cobertura: 'parcial'}), categorias: {app: bloco(91), page: null, business_use_case: null}}), CFG, AGORA);
  assert.match(c, /✖<\/span> Crítico/);
});

test('classificação pelo maior percentual entre as dimensões disponíveis (cpu, tempo, chamadas, app/página/caso de uso)', () => {
  assert.equal(nivel(10, 85, 20), 'critico'); assert.equal(nivel(10, 10, 55), 'atencao');
  const h = html(usoDe(bloco(5, 5, 5), {instagram: bloco(1, 81, 1)}, bloco(52)));
  assert.match(h.match(/<p class="status-uso-resumo">.*?<\/p>/)[0], /data-uso-nivel="critico"/);
  assert.match(h, /maior percentual observado entre todas as dimensões/);
  assert.match(h, /50% \(atenção\).*80% \(crítico\).*limites operacionais preventivos internos.*não limites oficiais da Meta/);
});

test('segurança: valores hostis na entrada do catálogo são escapados ou ignorados', () => {
  const hostil = '<script>alert(1)</script>';
  const h = html({...usoCob({respostas_total: hostil, respostas_com_cabecalho: {x: 1}, cobertura: hostil, janela_horas: hostil}), ultima_medicao: hostil, categorias: {app: bloco(1), page: null, business_use_case: {[hostil]: bloco(1)}}});
  assert.doesNotMatch(h, /<script/);
  assert.doesNotThrow(() => ST.usoApiHTML(cat('texto'), CFG, AGORA)); assert.doesNotThrow(() => ST.usoApiHTML(cat([]), CFG, AGORA));
  assert.doesNotThrow(() => ST.usoApiHTML(cat({categorias: 5}), CFG, undefined));
});
