'use strict';
// E6: classificação do status das coletas (regras aprovadas), catálogo no front e página.
const test = require('node:test'), assert = require('node:assert/strict');
const fs = require('node:fs'), path = require('node:path');
const ST = require('../historico/interface/status.js'), CAT = require('../historico/interface/catalogo.js'), NAV = require('../historico/interface/navegacao.js');
const root = path.join(__dirname, '..');
const read = f => fs.readFileSync(path.join(root, f), 'utf8');
const CFG = JSON.parse(read('historico/interface/status-config.json'));
const F = id => CFG.fontes.find(f => f.id === id);
const H = 36e5, AGORA = new Date('2026-12-18T16:00:00Z');
const ago = h => new Date(AGORA.getTime() - h * H).toISOString();
const exec = (extra = {}) => ({disponivel: true, workflows: {}, ...extra});
const run = (conclusao, iso) => ({conclusao, evento: 'schedule', iniciada_em: iso, concluida_em: iso});
const cat = (o = {}) => ({schema_version: 1, gerado_em: ago(1), arquivos: [], execucoes: exec(), supabase: {disponivel: true, tabelas: {}}, ...o});
const arq = (nome, extra = {}) => ({nome, caminho: 'historico/data/' + nome, json_valido: true, registros: 5, coletado_em: '2026-12-18', precisao: 'dia', ...extra});
const cls = (id, c, agora = AGORA) => ST.classificar(F(id), c, CFG, agora);
const wf = (nome, ult, suc, estado = 'active') => ({[nome]: {estado, ultima: ult || suc, ultima_conclusiva: ult || suc, ultimo_sucesso: suc}});

test('limites de atualização: diária 36/72 h e stories 6/12 h (configuração central)', () => {
  assert.deepEqual([CFG.limites.diaria.atualizada_horas, CFG.limites.diaria.atencao_horas], [36, 72]);
  assert.deepEqual([CFG.limites['3h'].atualizada_horas, CFG.limites['3h'].atencao_horas], [6, 12]);
  const n = (f, h) => ST.nivelPorIdade(f, h, CFG);
  assert.equal(n('diaria', 36), 'atualizada'); assert.equal(n('diaria', 36.01), 'atraso');
  assert.equal(n('diaria', 72), 'atraso'); assert.equal(n('diaria', 72.01), 'atraso-critico');
  assert.equal(n('3h', 6), 'atualizada'); assert.equal(n('3h', 6.01), 'atraso');
  assert.equal(n('3h', 12), 'atraso'); assert.equal(n('3h', 12.01), 'atraso-critico');
});

test('stories do Instagram (Meta, 3 h): classificação por execução bem-sucedida', () => {
  const arqs = [{nome: 'stories.json', caminho: 'dados/stories.json', json_valido: true, registros: 3, coletado_em: ago(1), precisao: 'hora', coleta: {status: 'complete'}}];
  const c = h => cat({arquivos: arqs, execucoes: exec({workflows: wf('update-stories.yml', null, run('success', ago(h)))})});
  assert.equal(cls('meta-stories', c(5.9)).nivel, 'atualizada');
  assert.equal(cls('meta-stories', c(7)).nivel, 'atraso');
  assert.equal(cls('meta-stories', c(13)).nivel, 'atraso-critico');
  assert.equal(cls('meta-stories', c(13)).cor, 'amarelo');
});

test('só data, sem horário: usa a melhor hipótese (fim do dia em Brasília) e nunca alerta prematuro', () => {
  const c = d => cat({arquivos: [arq('metricool-audience.json', {caminho: 'historico/data/metricool-audience.json', coletado_em: d})]});
  // 18/12 às 16:00Z = 13:00 BRT; dado de 17/12 (fim do dia = 18/12 02:59Z) tem no máximo ~13 h.
  assert.equal(cls('metricool-publico', c('2026-12-17')).nivel, 'atualizada');
  assert.equal(cls('metricool-publico', c('2026-12-16')).nivel, 'atraso');         // fim de 16/12 = 17/12 02:59Z => 37 h
});
test('só data: fronteira exata de 36 h e 72 h a partir do fim do dia', () => {
  const doc = d => cat({arquivos: [arq('metricool-audience.json', {caminho: 'historico/data/metricool-audience.json', coletado_em: d})]});
  const fimDia = d => Date.parse(d + 'T23:59:59-03:00');
  const em = (d, h) => new Date(fimDia(d) + h * H);
  assert.equal(ST.classificar(F('metricool-publico'), doc('2026-12-10'), CFG, em('2026-12-10', 36)).nivel, 'atualizada');
  assert.equal(ST.classificar(F('metricool-publico'), doc('2026-12-10'), CFG, em('2026-12-10', 37)).nivel, 'atraso');
  assert.equal(ST.classificar(F('metricool-publico'), doc('2026-12-10'), CFG, em('2026-12-10', 73)).nivel, 'atraso-critico');
  const r = ST.classificar(F('metricool-publico'), doc('2026-12-10'), CFG, em('2026-12-10', 10));
  assert.equal(r.ultima.precisao, 'dia'); assert.match(r.ultima.texto, /só a data é informada/); assert.doesNotMatch(r.ultima.texto, /\d{2}:\d{2}/);
});

test('atraso isolado não é falha; execução cancelada não é falha; sucesso posterior resolve o alerta', () => {
  const base = {arquivos: [{nome: 'posts.json', caminho: 'dados/posts.json', json_valido: true, registros: null, coletado_em: '2026-12-17', precisao: 'dia'}]};
  const atrasado = cat({...base, execucoes: exec({workflows: wf('update-metrics.yml', null, run('success', ago(80)))})});
  const r = cls('meta-publicacoes', atrasado);
  assert.equal(r.nivel, 'atraso-critico'); assert.notEqual(r.cor, 'vermelho');
  // cancelada mais recente + sucesso antes: (o catálogo já ignora cancelada em ultima_conclusiva)
  const cancelada = cat({...base, execucoes: exec({workflows: {'update-metrics.yml': {estado: 'active', ultima: run('cancelled', ago(1)), ultima_conclusiva: run('success', ago(10)), ultimo_sucesso: run('success', ago(10))}}})});
  assert.equal(cls('meta-publicacoes', cancelada).nivel, 'atualizada');
  // falha antiga resolvida por sucesso posterior (última conclusiva = sucesso)
  const resolvido = cat({...base, execucoes: exec({workflows: wf('update-metrics.yml', run('success', ago(2)), run('success', ago(2)))})});
  assert.equal(cls('meta-publicacoes', resolvido).cor, 'verde');
});

test('falha confirmada: última execução concluída falhou, sem sucesso posterior; dados anteriores são preservados na mensagem', () => {
  const c = cat({arquivos: [{nome: 'posts.json', caminho: 'dados/posts.json', json_valido: true, coletado_em: '2026-12-17', precisao: 'dia'}],
    execucoes: exec({workflows: wf('update-metrics.yml', run('failure', ago(2)), run('success', ago(30)))})});
  const r = cls('meta-publicacoes', c);
  assert.equal(r.nivel, 'falha'); assert.equal(r.cor, 'vermelho');
  assert.match(r.explicacao, /últimos dados válidos/); assert.match(r.explicacao, /\d{2}\/\d{2}\/2026/);
  assert.ok(r.acao); assert.ok(r.ultima, 'mantém a data da última atualização comprovada');
});

test('arquivo ilegível é falha confirmada; Supabase indisponível é "sem informação" (nunca falha nem zero)', () => {
  const quebrado = cat({arquivos: [arq('metricool-audience.json', {caminho: 'historico/data/metricool-audience.json', json_valido: false, coletado_em: null})]});
  assert.equal(cls('metricool-publico', quebrado).nivel, 'falha');
  const sem = cat({supabase: {disponivel: false, motivo: 'supabase_indisponivel', tabelas: {}}});
  const r = cls('supabase-rgi', sem);
  assert.equal(r.nivel, 'sem-informacao'); assert.equal(r.cor, 'cinza'); assert.match(r.explicacao, /não comprova falha/);
});

test('Supabase: usa a última sincronização e, se a consulta falhou, a última conhecida sem agravar', () => {
  const t = h => ({supabase: {disponivel: true, tabelas: {metricas_rgi_resumos: {linhas: 3, ultima_sincronizacao: ago(h)}}}});
  assert.equal(cls('supabase-rgi', cat(t(30))).nivel, 'atualizada');
  assert.equal(cls('supabase-rgi', cat(t(40))).nivel, 'atraso');
  assert.equal(cls('supabase-rgi', cat(t(80))).nivel, 'atraso-critico');
  const guardado = cat({supabase: {...t(10).supabase, disponivel: false, obtido_em: ago(5)}});
  const r = cls('supabase-rgi', guardado);
  assert.equal(r.nivel, 'atualizada'); assert.match(r.explicacao, /última sincronização conhecida/);
});

test('coleta efetivamente parcial é atenção; resultado vazio legítimo não é alerta', () => {
  const p = cat({arquivos: [{nome: 'stories.json', caminho: 'dados/stories.json', json_valido: true, registros: 10, coletado_em: ago(1), precisao: 'hora', coleta: {status: 'partial'}}],
    execucoes: exec({workflows: wf('update-stories.yml', null, run('success', ago(1)))})});
  const r = cls('meta-stories', p); assert.equal(r.nivel, 'parcial'); assert.equal(r.cor, 'amarelo');
  const vazio = cat({arquivos: [arq('metricool-collabs-2026-q4.json', {registros: 0, periodo: {tipo: 'trimestre', ano: 2026, trimestre: 4}})]});
  const v = cls('metricool-colaboracoes', vazio);
  assert.equal(v.cor, 'verde'); assert.ok(v.notas.some(n => n.tipo === 'ausencia-legitima'));
});

test('período em andamento não é atraso nem alerta; completude do inventário aparece como não verificada', () => {
  const c = cat({arquivos: [arq('metricool-publicacoes-2026-q4.json', {periodo: {tipo: 'trimestre', ano: 2026, trimestre: 4}})]});
  const r = cls('metricool-publicacoes', c);
  assert.equal(r.cor, 'verde');
  assert.ok(r.notas.some(n => n.tipo === 'periodo-andamento' && /T4\/2026/.test(n.texto)));
  assert.ok(r.notas.some(n => n.tipo === 'completude' && /não verificada/.test(n.texto)));
  assert.ok(r.notas.some(n => n.tipo === 'limitacao' && /Sem acesso aos registros de execução/.test(n.texto)));
  // trimestre encerrado: sem a nota de período em andamento
  const depois = new Date('2027-01-05T15:00:00Z');
  const enc = cat({gerado_em: depois.toISOString(), arquivos: [arq('metricool-publicacoes-2026-q4.json', {coletado_em: '2027-01-05', periodo: {tipo: 'trimestre', ano: 2026, trimestre: 4}})]});
  assert.ok(!ST.classificar(F('metricool-publicacoes'), enc, CFG, depois).notas.some(n => n.tipo === 'periodo-andamento'));
});

test('virada de período: arquivo do período corrente ainda inexistente é "sem informação", não falha', () => {
  const depois = new Date('2027-01-01T12:00:00Z');
  const r = ST.classificar(F('metricool-estrategia'), cat({gerado_em: depois.toISOString(), arquivos: [arq('metricool-strategy-2026-q4.json')]}), CFG, depois);
  assert.equal(r.nivel, 'sem-informacao'); assert.match(r.explicacao, /metricool-strategy-2027-q1\.json/);
});

test('catálogo indisponível: um alerta geral; fontes "sem informação atual"; nada vira zero, falha ou 15 alertas', () => {
  const todas = ST.classificarTodas(CFG, null, AGORA);
  assert.equal(todas.monitoramento, 'indisponivel');
  assert.ok(todas.operacionais.every(i => i.cor === 'cinza' && i.nivel === 'sem-informacao-atual'));
  const r = ST.resumir(todas.operacionais, todas.monitoramento);
  assert.equal(r.alertas, 0); assert.equal(r.falha, 0); assert.equal(r.alertaGeral, true);
  const html = ST.paginaHTML(CFG, null, AGORA);
  assert.match(html, /Monitoramento indisponível/); assert.match(html, /continua funcionando normalmente/);
});

test('fontes históricas/legadas/desativadas: seção própria, fora das contagens e do contador do menu', () => {
  const c = cat({execucoes: exec({workflows: {'backfill-posts.yml': {estado: 'disabled_manually', ultima: null, ultima_conclusiva: null, ultimo_sucesso: null},
    'facebook-six-diagnostic-pinned.yml': {estado: 'active', ultima: run('failure', '2026-11-13T17:18:45Z'), ultima_conclusiva: run('failure', '2026-11-13T17:18:45Z'), ultimo_sucesso: null}}})});
  const t = ST.classificarTodas(CFG, c, AGORA);
  assert.ok(t.preservadas.every(i => i.categoria !== 'operacional' && !('cor' in i)));
  const ids = t.preservadas.map(i => i.id);
  for (const id of ['planilha-institucional', 'recuperacao-conta', 'supermetrics-suplemento', 'legado-metricas', 'legado-backfill', 'backfill-posts', 'diagnosticos']) assert.ok(ids.includes(id), id);
  assert.match(t.preservadas.find(i => i.id === 'backfill-posts').explicacao, /Desativada manualmente/);
  assert.match(t.preservadas.find(i => i.id === 'diagnosticos').explicacao, /nenhum resultado antigo gera alerta/);
  const r = ST.resumir(t.operacionais);
  assert.equal(r.total, t.operacionais.length); assert.equal(r.total, CFG.fontes.filter(f => f.categoria === 'operacional').length);
});

test('página: seis campos de origem/mecanismo, ação recomendada só com problema, sem identificadores privados', () => {
  const c = cat({arquivos: [{nome: 'posts.json', caminho: 'dados/posts.json', json_valido: true, coletado_em: '2026-12-17', precisao: 'dia'}],
    execucoes: exec({workflows: wf('update-metrics.yml', run('failure', ago(2)), run('success', ago(30)))})});
  const html = ST.paginaHTML(CFG, c, AGORA);
  for (const rotulo of ['Origem dos dados', 'Mecanismo de coleta', 'Mecanismo de armazenamento', 'Mecanismo de atualização', 'Frequência esperada', 'Última atualização comprovada']) assert.ok(html.includes(rotulo), rotulo);
  for (const ident of ['Meta Graph API — GitHub Actions', 'Metricool — Automação externa', 'Supabase — Sincronização externa', 'Planilha institucional — Importação manual', 'Supermetrics — Suplemento histórico']) assert.ok(html.includes(ident), ident);
  assert.match(html, /Verificar a última execução da automação Metricool/);
  assert.match(html, /Verificar a sincronização dos resumos do Supabase/);
  assert.match(html, /Verificar o workflow de coleta de stories/);
  assert.match(html, /não comprova o sucesso de cada execução/);
  assert.doesNotMatch(html, /ChatGPT|trig_|session_|apikey|sb_publishable/i);
  const card = id => html.split('data-fonte="' + id + '"')[1].split('</article>')[0];
  assert.match(card('meta-publicacoes'), /status-acao/);                      // com problema: tem ação
  const verdes = html.split('<article').filter(a => /data-status="verde"/.test(a.slice(0, 120)));
  const ok = ST.paginaHTML(CFG, cat({arquivos: [arq('metricool-audience.json', {caminho: 'historico/data/metricool-audience.json'})]}), AGORA).split('<article').filter(a => /data-status="verde"/.test(a.slice(0, 120)));
  assert.ok(ok.length >= 1 && ok.every(a => !/status-acao/.test(a)), 'fonte atualizada não mostra ação recomendada');
  assert.ok(verdes.every(a => !/status-acao/.test(a)));
});

test('catálogo no front: sem catálogo confiável tudo é pedido; com catálogo só o que existe (períodos correntes sempre)', () => {
  const c = {schema_version: 1, gerado_em: ago(1), arquivos: [{nome: 'metricool-demographics-2026-12.json'}, {nome: 'metricool-strategy-2026-q4.json'}]};
  assert.equal(CAT.permitido(null, 'metricool-demographics-2026-10.json', AGORA), true);              // sem catálogo => comportamento anterior
  assert.equal(CAT.permitido({...c, schema_version: 9}, 'metricool-demographics-2026-10.json', AGORA), true);
  assert.equal(CAT.permitido({...c, gerado_em: ago(100)}, 'metricool-demographics-2026-10.json', AGORA), true); // catálogo velho => não confiável
  assert.equal(CAT.permitido(c, 'metricool-demographics-2026-10.json', AGORA), false);
  assert.equal(CAT.permitido(c, 'metricool-demographics-2026-11.json', AGORA), false);
  assert.equal(CAT.permitido(c, 'metricool-demographics-2026-12.json', AGORA), true);
  assert.equal(CAT.permitido(c, 'historico/data/metricool-strategy-2026-q4.json', AGORA), true);
  assert.equal(CAT.permitido(c, 'metricool-collabs-2026-q4.json', AGORA), true);   // período corrente ainda não listado: pede (pode ter acabado de ser gerado)
  assert.equal(CAT.permitido(c, 'metricool-strategy-2025-q1.json', AGORA), false);
  assert.equal(CAT.permitido(c, 'manifest.json', AGORA), true);                    // sem período no nome: nunca é opcional
  assert.equal(CAT.permitido(c, 'metricool-demographics-2027-01.json', AGORA), true); // futuro
});

test('catálogo real: só lista arquivos que existem, e os 404 conhecidos são eliminados', () => {
  // Só "listado => existe": arquivos novos podem chegar minutos antes da regeração do catálogo (não derruba a CI).
  const real = JSON.parse(read('historico/data/catalogo.json'));
  for (const a of real.arquivos) assert.ok(fs.existsSync(path.join(root, a.caminho)), a.caminho);
  const agora = new Date(Date.parse(real.gerado_em) + H);
  for (const f of ['metricool-demographics-2026-10.json', 'metricool-demographics-2026-11.json']) assert.equal(CAT.permitido(real, f, agora), false, f);
  for (const a of real.arquivos) assert.equal(CAT.permitido(real, a.nome, agora), true, a.nome);
});

test('app.js e strategy.js usam o catálogo com o comportamento anterior como reserva', () => {
  const app = read('historico/interface/app.js'), strat = read('historico/interface/strategy.js');
  assert.match(app, /CATALOGO\.carregar\(historicalAsset\('data\/catalogo\.json'\)\)/);
  assert.match(app, /typeof CATALOGO==='undefined'\|\|CATALOGO\.permitido/);
  assert.match(strat, /typeof CATALOGO==='undefined'\?Promise\.resolve\(true\)/);
});

test('navegação: Status das coletas visível nas cinco páginas; páginas carregam catalogo.js e status.js com token da E6', () => {
  const d = NAV.DESTINOS.find(x => x.id === 'status');
  assert.ok(d.pronto); assert.equal(d.href, 'status.html'); assert.deepEqual(d.paginas, ['index', 'rgi', 'status','analise','relatorios']);
  assert.match(NAV.html('status'), /aria-current="page"[^>]*>.*Status das coletas|href="status\.html" aria-current="page"/);
  for (const f of ['index.html', 'rgi.html', 'status.html','analise.html','relatorios.html']) {
    const h = read(f);
    // status.js recebeu novo token ao ganhar a seção de consumo da API (cache); os demais seguem com o token da E6
    for (const n of ['catalogo.js']) assert.match(h, new RegExp('interface/' + n.replace('.', '\\.') + '\\?v='+'e6-status'), f + ' ' + n);
    assert.match(h, /interface\/status\.js\?v=e6-completude/, f + ' status.js');
    assert.ok(h.includes('interface/navegacao.js?v=' + require('./tokens_cache.cjs')['navegacao.js']), f + ' navegacao.js (token compartilhado)');
    assert.ok(h.indexOf('navegacao.js') < h.indexOf('status.js'), 'navegacao.js antes de status.js');
    assert.ok(h.indexOf('catalogo.js') < h.indexOf('status.js'));
  }
  assert.match(read('index.html'), /strategy\.js\?v=areas-1/);
  const s = read('status.html');
  assert.match(s, /data-pagina="status"/); assert.match(s, /id="status-conteudo"/); assert.match(s, /id="app-nav-inner"/);
});

// ---------- Ajustes da revisão independente do PR #41 ----------
const OK = {valida: true, problemas: []};
const postsOk = (extra = {}) => ({nome: 'posts.json', caminho: 'dados/posts.json', json_valido: true, registros: 10, coletado_em: '2026-12-17', precisao: 'dia', estrutura: OK, ...extra});
const comPosts = (arquivoExtra, ex) => cat({arquivos: [postsOk(arquivoExtra)], execucoes: exec({workflows: wf('update-metrics.yml', null, run('success', ago(2)))}), ...(ex || {})});

test('catálogo com validade expirada (96 h): alerta geral único, fontes "sem informação atual" com última informação preservada', () => {
  const velho = cat({gerado_em: ago(96), arquivos: [{nome: 'metricool-audience.json', caminho: 'historico/data/metricool-audience.json', json_valido: true, registros: 3, coletado_em: ago(100).slice(0, 10), precisao: 'dia', estrutura: OK}],
    execucoes: exec({workflows: wf('update-metrics.yml', null, run('success', ago(100)))}), supabase: {disponivel: true, tabelas: {metricas_rgi_resumos: {linhas: 3, ultima_sincronizacao: ago(110)}}}});
  const t = ST.classificarTodas(CFG, velho, AGORA);
  assert.equal(t.monitoramento, 'desatualizado');
  assert.equal(t.operacionais.length, 15);
  assert.ok(t.operacionais.every(i => i.nivel === 'sem-informacao-atual' && i.cor === 'cinza'), 'nenhuma fonte vira atrasada só porque o catálogo venceu');
  const r = ST.resumir(t.operacionais, t.monitoramento);
  assert.equal(r.alertas, 0, 'nada de 15 alertas individuais'); assert.equal(r.atencao, 0); assert.equal(r.alertaGeral, true);
  const rgi = t.operacionais.find(i => i.id === 'supabase-rgi');
  assert.ok(rgi.ultima && /\d{2}\/\d{2}\/2026/.test(rgi.ultima.texto), 'preserva a última informação conhecida, com data');
  assert.match(rgi.explicacao, /desatualizado/); assert.match(rgi.explicacao, /Última informação conhecida/); assert.match(rgi.explicacao, /não indica atraso nem falha/);
  const html = ST.paginaHTML(CFG, velho, AGORA);
  assert.match(html, /data-aviso="monitoramento-desatualizado"/); assert.match(html, /Monitoramento desatualizado/);
  assert.equal((html.match(/data-nivel="sem-informacao-atual"/g) || []).length, 15);
});

test('fronteira da validade do catálogo: 72 h vale; acima disso vence', () => {
  assert.equal(ST.estadoMonitoramento(cat({gerado_em: ago(72)}), CFG, AGORA), 'ok');
  assert.equal(ST.estadoMonitoramento(cat({gerado_em: ago(72.01)}), CFG, AGORA), 'desatualizado');
  assert.equal(ST.estadoMonitoramento(null, CFG, AGORA), 'indisponivel');
  assert.equal(ST.estadoMonitoramento(cat({gerado_em: 'lixo'}), CFG, AGORA), 'indisponivel');
});

test('bloco de evidências vencido (GitHub fora do ar há dias) afeta só as fontes que dependem dele', () => {
  const c = cat({arquivos: [postsOk()], execucoes: exec({disponivel: false, obtido_em: ago(100), workflows: wf('update-metrics.yml', null, run('success', ago(101)))}),
    supabase: {disponivel: true, tabelas: {metricas_rgi_resumos: {linhas: 3, ultima_sincronizacao: ago(5)}}}});
  assert.equal(cls('meta-publicacoes', c).nivel, 'sem-informacao-atual');
  assert.equal(cls('supabase-rgi', c).nivel, 'atualizada');
  const recente = cat({arquivos: [postsOk()], execucoes: exec({disponivel: false, obtido_em: ago(10), workflows: wf('update-metrics.yml', null, run('success', ago(11)))})});
  assert.equal(cls('meta-publicacoes', recente).nivel, 'atualizada', 'consulta falhou há pouco: usa a última evidência conhecida');
});

test('JSON inválido com workflow bem-sucedido NÃO é "atualizada" (workflows e arquivos próprios)', () => {
  for (const id of ['meta-publicacoes']) {
    const r = cls(id, comPosts({json_valido: false}));
    assert.equal(r.nivel, 'falha'); assert.equal(r.cor, 'vermelho'); assert.match(r.explicacao, /ilegível \(JSON inválido\)/);
    assert.match(r.explicacao, /não oculta esse problema/);
  }
  const stories = cat({arquivos: [{nome: 'stories.json', caminho: 'dados/stories.json', json_valido: false, coletado_em: null}], execucoes: exec({workflows: wf('update-stories.yml', null, run('success', ago(1)))})});
  assert.equal(cls('meta-stories', stories).nivel, 'falha');
  const contas = cat({arquivos: [{nome: 'contas.json', caminho: 'dados/contas.json', json_valido: false}], execucoes: exec({workflows: wf('update-account-observations.yml', null, run('success', ago(1)))})});
  assert.equal(cls('meta-contas', contas).nivel, 'falha');
  const metricool = cat({arquivos: [arq('metricool-strategy-2026-q4.json', {json_valido: false})]});
  assert.equal(cls('metricool-estrategia', metricool).nivel, 'falha');
});

test('arquivo obrigatório ausente é falha confirmada mesmo com workflow bem-sucedido', () => {
  const c = cat({arquivos: [], execucoes: exec({workflows: wf('update-metrics.yml', null, run('success', ago(2)))})});
  const r = cls('meta-publicacoes', c);
  assert.equal(r.nivel, 'falha'); assert.match(r.explicacao, /arquivo obrigatório \(posts\.json\) não foi encontrado/);
  assert.equal(cls('metricool-publico', cat()).nivel, 'falha', 'arquivo fixo do Metricool ausente');
});

test('estrutura incompatível, metadados ausentes e compatibilidade do conteúdo viram falha com o motivo em linguagem simples', () => {
  const casos = [
    [['chave_ausente:facebook'], /falta o campo “facebook”/],
    [['tipo_incompativel:instagram'], /o campo “instagram” tem tipo inesperado/],
    [['data_de_coleta_ausente_ou_invalida'], /data de coleta está ausente ou inválida/],
    [['fonte_incompativel'], /origem declarada não confere/],
    [['periodo_incompativel_com_o_nome'], /período interno não corresponde ao nome/]];
  for (const [problemas, regex] of casos) {
    const r = cls('meta-publicacoes', comPosts({estrutura: {valida: false, problemas}}));
    assert.equal(r.nivel, 'falha', problemas[0]); assert.match(r.explicacao, regex);
  }
  const periodo = cat({arquivos: [arq('metricool-strategy-2026-q4.json', {estrutura: {valida: false, problemas: ['periodo_incompativel_com_o_nome']}})]});
  assert.equal(cls('metricool-estrategia', periodo).nivel, 'falha');
});

test('resultado vazio legítimo continua válido (estrutura íntegra com zero registros)', () => {
  const vazio = cat({arquivos: [arq('metricool-collabs-2026-q4.json', {registros: 0, estrutura: OK, periodo: {tipo: 'trimestre', ano: 2026, trimestre: 4}})]});
  const r = cls('metricool-colaboracoes', vazio);
  assert.equal(r.cor, 'verde'); assert.ok(r.notas.some(n => n.tipo === 'ausencia-legitima'));
  // zero registros + estrutura inválida NÃO ganha a nota de resultado legítimo
  const quebrado = cat({arquivos: [arq('metricool-collabs-2026-q4.json', {registros: 0, estrutura: {valida: false, problemas: ['chave_ausente:records']}, periodo: {tipo: 'trimestre', ano: 2026, trimestre: 4}})]});
  const q = cls('metricool-colaboracoes', quebrado);
  assert.equal(q.nivel, 'falha'); assert.ok(!q.notas.some(n => n.tipo === 'ausencia-legitima'));
});

test('evidência de coleta parcial continua valendo para fontes com arquivo íntegro', () => {
  const p = cat({arquivos: [{nome: 'stories.json', caminho: 'dados/stories.json', json_valido: true, registros: 3, coletado_em: ago(1), precisao: 'hora', estrutura: OK, coleta: {status: 'partial'}}],
    execucoes: exec({workflows: wf('update-stories.yml', null, run('success', ago(1)))})});
  assert.equal(cls('meta-stories', p).nivel, 'parcial');
});

test('recuperação após falha: falha de integridade e de execução somem quando os dados e a execução se normalizam', () => {
  const quebrado = comPosts({json_valido: false});
  assert.equal(cls('meta-publicacoes', quebrado).cor, 'vermelho');
  const corrigido = comPosts({});
  assert.equal(cls('meta-publicacoes', corrigido).cor, 'verde', 'arquivo válido de novo + workflow ok = resolvido');
  const falhou = cat({arquivos: [postsOk()], execucoes: exec({workflows: wf('update-metrics.yml', run('failure', ago(3)), run('success', ago(27)))})});
  assert.equal(cls('meta-publicacoes', falhou).cor, 'vermelho');
  const depois = cat({arquivos: [postsOk()], execucoes: exec({workflows: wf('update-metrics.yml', run('success', ago(1)), run('success', ago(1)))})});
  assert.equal(cls('meta-publicacoes', depois).cor, 'verde');
  // catálogo vencido que volta a ser regerado: o alerta geral desaparece
  const velho = cat({gerado_em: ago(96)}), novo = cat({gerado_em: ago(0.5)});
  assert.equal(ST.classificarTodas(CFG, velho, AGORA).monitoramento, 'desatualizado');
  assert.equal(ST.classificarTodas(CFG, novo, AGORA).monitoramento, 'ok');
});

test('contador sem duplicação: uma falha real = 1 alerta; falha do monitoramento = 1 alerta geral, nunca 15', () => {
  const um = cat({arquivos: [postsOk({json_valido: false})], execucoes: exec({workflows: wf('update-metrics.yml', null, run('success', ago(1)))})});
  const t = ST.classificarTodas(CFG, um, AGORA), r = ST.resumir(t.operacionais, t.monitoramento);
  assert.equal(r.alertas, r.atencao + r.falha); assert.equal(r.alertaGeral, false);
  const vermelhas = t.operacionais.filter(i => i.cor === 'vermelho').map(i => i.id);
  assert.ok(vermelhas.includes('meta-publicacoes')); assert.equal(new Set(vermelhas).size, vermelhas.length); assert.equal(r.falha, vermelhas.length, 'cada fonte conta uma única vez');
  for (const c of [cat({gerado_em: ago(96)}), null]) {
    const tt = ST.classificarTodas(CFG, c, AGORA), rr = ST.resumir(tt.operacionais, tt.monitoramento);
    assert.equal(rr.alertas, 0); assert.equal(rr.alertaGeral, true); assert.ok(rr.total === 15 && rr.semInformacao === 15);
  }
});

test('filtros por rede social, origem e situação (combináveis)', () => {
  const c = cat({arquivos: [postsOk({json_valido: false})], execucoes: exec({workflows: wf('update-metrics.yml', null, run('success', ago(1)))})});
  const ops = ST.classificarTodas(CFG, c, AGORA).operacionais, ids = f => ST.filtrar(ops, f).map(i => i.id);
  assert.equal(ST.filtrar(ops, {}).length, 15);
  assert.ok(ids({rede: 'facebook'}).includes('metricool-stories-fb') && !ids({rede: 'facebook'}).includes('metricool-stories-ig'));
  assert.ok(ids({rede: 'instagram'}).includes('metricool-colaboracoes') && !ids({rede: 'instagram'}).includes('supabase-stories-fb'));
  assert.deepEqual(ids({origem: 'Supabase'}).sort(), ['supabase-rgi', 'supabase-stories-fb', 'supabase-stories-ig']);
  assert.ok(ids({origem: 'Meta Graph API'}).includes('meta-stories'));
  assert.ok(ids({situacao: 'vermelho'}).includes('meta-publicacoes'));
  assert.ok(ST.filtrar(ops, {situacao: 'vermelho'}).every(i => i.cor === 'vermelho'));
  assert.ok(ids({situacao: 'verde', origem: 'Meta Graph API'}).every(id => ids({origem: 'Meta Graph API'}).includes(id)));
  assert.ok(ids({rede: 'facebook', origem: 'Meta Graph API', situacao: 'vermelho'}).includes('meta-publicacoes'));
  assert.ok(!ids({rede: 'facebook', origem: 'Supabase', situacao: 'vermelho'}).includes('meta-publicacoes'));
  for (const f of CFG.fontes.filter(x => x.categoria === 'operacional')) assert.ok(f.redes.length && f.origem_grupo, f.id);
});

test('matriz de cobertura histórica desde 2025: fonte × ano/trimestre, só com evidências reais', () => {
  const real = JSON.parse(read('historico/data/catalogo.json')), agora = new Date(Date.parse(real.gerado_em) + H);
  const html = ST.matrizHTML(real, CFG, agora);
  assert.match(html, /Cobertura histórica desde 2025 T1/);
  for (const p of ['2025 T1', '2025 T4', '2026 T4']) assert.ok(html.includes(p), p);
  assert.match(html, /\(em andamento\)/);
  assert.match(html, /<th scope="col">/); assert.match(html, /<th scope="row">Planilha institucional · Facebook/);
  assert.match(html, /não indica falha nem ausência de atividade/);
  assert.ok(!/2024/.test(html), 'sem 2024');
  const linha = id => real.cobertura.linhas.find(l => l.id === id).celulas;
  assert.equal(linha('planilha-facebook')['2025-Q1'].estado, 'coberto');
  assert.equal(linha('planilha-facebook')['2026-Q4'].estado, 'sem-arquivo');
  assert.equal(linha('metricool-colaboracoes')['2026-Q1'].estado, 'vazio');
  assert.equal(linha('metricool-publicacoes')['2025-Q1'].estado, 'sem-arquivo', 'não inventa cobertura onde não há arquivo');
  assert.match(ST.matrizHTML(cat(), CFG, AGORA), /não está disponível/);
});

test('histórico de ocorrências: só evidências reais; limitação explícita quando não há histórico', () => {
  const w = wf('update-metrics.yml', null, run('success', ago(1)));
  w['update-metrics.yml'].ocorrencias = [{conclusao: 'failure', evento: 'schedule', concluida_em: ago(50)}, {conclusao: 'cancelled', evento: 'workflow_dispatch', concluida_em: ago(70)}];
  const html = ST.ocorrenciasHTML(cat({execucoes: exec({workflows: w})}), CFG);
  assert.match(html, /Falha/); assert.match(html, /Cancelada/); assert.match(html, /Agendada/); assert.match(html, /Manual/);
  assert.match(html, /Publicações e visualizações da Meta/);
  assert.match(html, /não fornecem registros de execução/); assert.match(html, /E6-STATUS\.md/);
  const vazio = ST.ocorrenciasHTML(cat({execucoes: exec({workflows: wf('update-metrics.yml', null, run('success', ago(1)))})}), CFG);
  assert.match(vazio, /Nenhuma falha ou cancelamento/); assert.match(vazio, /Limitação/);
  assert.match(ST.ocorrenciasHTML(null, CFG), /Sem evidência de execuções/);
});

test('página: cartões de resumo são botões de filtro; filtros de rede, origem e situação', () => {
  const html = ST.paginaHTML(CFG, cat(), AGORA);
  assert.equal((html.match(/<button type="button" class="status-resumo-item"/g) || []).length, 4);
  assert.match(html, /aria-pressed="false"/);
  for (const id of ['flt-rede', 'flt-origem', 'flt-situacao', 'flt-limpar']) assert.ok(html.includes('id="' + id + '"'), id);
  assert.match(html, /data-redes="facebook instagram"/);
  assert.match(html, /id="st-matriz"/); assert.match(html, /id="st-ocorrencias"/);
});

test('cadência observada da rotina agendada aparece como evidência, sem alterar os limites', () => {
  const w = wf('update-stories.yml', null, run('success', ago(2)));
  w['update-stories.yml'].cadencia = {janela_dias: 30, execucoes: 52, agendadas: 51, intervalo_mediano_horas: 12.9, intervalo_maximo_horas: 28.9};
  const c = cat({arquivos: [{nome: 'stories.json', caminho: 'dados/stories.json', json_valido: true, registros: 3, coletado_em: ago(2), precisao: 'hora', estrutura: OK, coleta: {status: 'complete'}}], execucoes: exec({workflows: w})});
  const r = cls('meta-stories', c);
  const nota = r.notas.find(n => n.tipo === 'cadencia');
  assert.match(nota.texto, /51 execuções agendadas \(previstas: cerca de 240\)/); assert.match(nota.texto, /28,9 h/);
  assert.equal(r.nivel, 'atualizada'); assert.deepEqual([CFG.limites['3h'].atualizada_horas, CFG.limites['3h'].atencao_horas], [6, 12]);
});

// ---- Completude das coletas: atualidade do arquivo não prova Insights coletados ----
const OBS_LEGADA = { nome: 'contas.json', caminho: 'dados/contas.json', json_valido: true, registros: 5, coletado_em: ago(1), precisao: 'hora' };
const cobertura = (redes, status = 'partial') => ({ status, data: '2026-12-18', origem: 'registrada', redes });
const rede = (obs, esp, problemas = {}) => ({ status: obs === esp ? 'complete' : obs > 1 ? 'partial' : 'no_data_available', observados: obs, esperados: esp, problemas });
const contasCat = coleta => cat({ arquivos: [{ ...OBS_LEGADA, ...(coleta ? { coleta } : {}) }], execucoes: exec({ workflows: wf('update-account-observations.yml', null, run('success', ago(1))) }) });

test('contas: arquivo atualizado com só seguidores NÃO é “atualizada” (coleta parcial, com problema, impacto e ação)', () => {
  const sf = ['page_daily_follows_unique', 'page_media_view'], si = ['reach', 'views'];
  const r = cls('meta-contas', contasCat(cobertura({ facebook: rede(1, 7, { sem_registro: sf }), instagram: rede(1, 6, { sem_registro: si }) }, 'no_data_available')));
  assert.equal(r.nivel, 'parcial'); assert.equal(r.cor, 'amarelo');
  assert.match(r.explicacao, /Apenas o número de seguidores foi coletado/);
  assert.match(r.explicacao, /Facebook: 1 de 7 itens; Instagram: 1 de 6 itens/);
  assert.match(r.explicacao, /não significa que todos os Insights foram coletados/);
  const n = r.notas.find(x => x.tipo === 'completude-sem_registro');
  assert.match(n.texto, /Problema:.*Facebook: novos seguidores, visualizações\.? ?.*Impacto:.*n\/d/);
  assert.match(n.texto, /Ação recomendada:/);
  assert.ok(r.acao);
});
test('contas: cada tipo de problema tem mensagem própria e a ação segue a prioridade (permissão primeiro)', () => {
  const r = cls('meta-contas', contasCat(cobertura({
    facebook: rede(3, 7, { no_data_available: ['page_media_view'], insufficient_permission: ['page_views_total'], communication_failure: ['reach'] }),
    instagram: rede(6, 6) })));
  assert.equal(r.nivel, 'parcial');
  for (const c of ['no_data_available', 'insufficient_permission', 'communication_failure']) assert.ok(r.notas.some(x => x.tipo === 'completude-' + c), c);
  assert.match(r.acao, /token e as permissões/);
  assert.match(r.notas.find(x => x.tipo === 'completude-insufficient_permission').texto, /permissão insuficiente/);
  assert.match(r.notas.find(x => x.tipo === 'completude-no_data_available').texto, /não como zero/);
  assert.match(cls('meta-contas', contasCat(cobertura({ facebook: rede(6, 7, { validation_error: ['page_media_view'] }), instagram: rede(6, 6) }))).notas[0].texto, /descartados de propósito/);
  assert.match(cls('meta-contas', contasCat(cobertura({ facebook: rede(6, 7, { unsupported_metric: ['page_media_view'] }), instagram: rede(6, 6) }))).notas[0].texto, /não é oferecida/);
});
test('contas: coleta completa continua “atualizada”; sem campo de cobertura nada muda para as demais fontes', () => {
  assert.equal(cls('meta-contas', contasCat(cobertura({ facebook: rede(7, 7), instagram: rede(6, 6) }, 'complete'))).nivel, 'atualizada');
  assert.equal(cls('meta-contas', contasCat(null)).nivel, 'atualizada');
});
test('contas: atraso continua sendo exibido como atraso, com o problema de completude em nota', () => {
  const c = cat({ arquivos: [{ ...OBS_LEGADA, coletado_em: ago(80), coleta: cobertura({ facebook: rede(1, 7, { sem_registro: ['page_media_view'] }), instagram: rede(6, 6) }) }], execucoes: exec({ workflows: wf('update-account-observations.yml', null, run('success', ago(80))) }) });
  const r = cls('meta-contas', c);
  assert.equal(r.nivel, 'atraso-critico'); assert.ok(r.notas.some(x => x.tipo === 'completude-sem_registro'));
});
test('contas: o texto das mensagens não vaza dados sensíveis e escapa HTML ao renderizar', () => {
  const r = cls('meta-contas', contasCat(cobertura({ facebook: rede(1, 7, { sem_registro: ['<img src=x onerror=1>'] }), instagram: rede(6, 6) })));
  const html = ST.paginaHTML(CFG, contasCat(cobertura({ facebook: rede(1, 7, { sem_registro: ['<img src=x onerror=1>'] }), instagram: rede(6, 6) })), AGORA);
  assert.ok(!html.includes('<img src=x')); assert.ok(html.includes('&lt;img src=x'));
  assert.ok(html.includes('data-nota="completude-sem_registro"') && html.includes('O que fazer:'));
  assert.ok(/data-fonte="meta-contas"[^>]*>|data-status="amarelo"/.test(html));
  assert.ok(r.notas.length);
});

test('contas: rede inteira sem autorização, conta indisponível e consulta não executada têm mensagens próprias', () => {
  const r = cls('meta-contas', contasCat(cobertura({ facebook: rede(7, 7), instagram: { status: 'no_data_available', observados: 0, esperados: 6, problemas: { insufficient_permission: ['reach', 'views'] }, diagnostico: 'insufficient_permission' } })));
  assert.equal(r.nivel, 'parcial');
  assert.match(r.explicacao, /Instagram: 0 de 6 itens \(rede sem autorização\)/);
  assert.ok(!/Apenas o número de seguidores/.test(r.explicacao), 'nenhum seguidor foi coletado nessa rede');
  const u = cls('meta-contas', contasCat(cobertura({ facebook: rede(7, 7), instagram: { status: 'no_data_available', observados: 0, esperados: 6, problemas: { account_unavailable: ['reach'], not_executed: ['views'] }, diagnostico: 'account_unavailable' } })));
  assert.match(u.explicacao, /conta indisponível/);
  assert.ok(u.notas.some(n => n.tipo === 'completude-account_unavailable') && u.notas.some(n => n.tipo === 'completude-not_executed'));
  assert.match(u.acao, /vínculo da conta do Instagram/);
});
test('contas: requisição recusada não é apresentada como métrica não suportada, e registro inconsistente nunca é completo', () => {
  const r = cls('meta-contas', contasCat(cobertura({ facebook: rede(6, 7, { request_error: ['page_media_view'] }), instagram: rede(6, 6) })));
  const n = r.notas.find(x => x.tipo === 'completude-request_error');
  assert.match(n.texto, /a causa exata não foi identificada/); assert.ok(!r.notas.some(x => x.tipo === 'completude-unsupported_metric'));
  const i = cls('meta-contas', contasCat({ ...cobertura({ facebook: rede(6, 7, { inconsistente: ['page_media_view'] }), instagram: rede(6, 6) }), inconsistencias: ['facebook:page_media_view'] }));
  assert.equal(i.nivel, 'parcial'); assert.match(i.acao, /Não usar essa observação como completa/);
});
