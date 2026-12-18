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
const cat = (o = {}) => ({schema_version: 1, gerado_em: ago(1), validade_horas: 72, arquivos: [], execucoes: exec(), supabase: {disponivel: true, tabelas: {}}, ...o});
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
  const guardado = cat({supabase: {...t(10).supabase, disponivel: false}});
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

test('catálogo indisponível: todas as fontes operacionais ficam "sem informação"; nada vira zero nem falha', () => {
  const todas = ST.classificarTodas(CFG, null, AGORA);
  assert.ok(todas.operacionais.every(i => i.cor === 'cinza' && i.nivel === 'sem-informacao'));
  const r = ST.resumir(todas.operacionais); assert.equal(r.alertas, 0); assert.equal(r.falha, 0);
  const html = ST.paginaHTML(CFG, null, AGORA);
  assert.match(html, /Catálogo indisponível/); assert.match(html, /continua funcionando normalmente/);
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

test('navegação: Status das coletas visível nas três páginas; páginas carregam catalogo.js e status.js com token da E6', () => {
  const d = NAV.DESTINOS.find(x => x.id === 'status');
  assert.ok(d.pronto); assert.equal(d.href, 'status.html'); assert.deepEqual(d.paginas, ['index', 'rgi', 'status']);
  assert.match(NAV.html('status'), /aria-current="page"[^>]*>.*Status das coletas|href="status\.html" aria-current="page"/);
  for (const f of ['index.html', 'rgi.html', 'status.html']) {
    const h = read(f);
    for (const n of ['navegacao.js', 'catalogo.js', 'status.js']) assert.match(h, new RegExp('interface/' + n.replace('.', '\\.') + '\\?v=e6-status'), f + ' ' + n);
    assert.ok(h.indexOf('navegacao.js') < h.indexOf('status.js'), 'navegacao.js antes de status.js');
    assert.ok(h.indexOf('catalogo.js') < h.indexOf('status.js'));
  }
  assert.match(read('index.html'), /strategy\.js\?v=e6-status/);
  const s = read('status.html');
  assert.match(s, /data-pagina="status"/); assert.match(s, /id="status-conteudo"/); assert.match(s, /id="app-nav-inner"/);
});
