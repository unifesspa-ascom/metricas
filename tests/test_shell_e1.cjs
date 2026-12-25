'use strict';
// E1 — shell do painel (identidade do Clipping, navegação com sete destinos, menu recolhível, cache).
// Estes testes são estáticos (sem navegador); os de comportamento/acessibilidade/responsividade estão em tests/browser/shell.browser.cjs.
const test = require('node:test'), assert = require('node:assert/strict');
const fs = require('node:fs'), path = require('node:path');
const root = path.join(__dirname, '..');
const read = f => fs.readFileSync(path.join(root, f), 'utf8');
const NAV = require('../historico/interface/navegacao.js');
const TOKEN = 'e1-shell';

test('registro da navegação: sete destinos aprovados, em cinco grupos, na ordem aprovada', () => {
  assert.deepEqual(NAV.GRUPOS.map(g => g.rotulo), ['Navegação', 'Redes sociais', 'Inteligência estratégica', 'Prestação de contas', 'Sistema']);
  assert.deepEqual(NAV.DESTINOS.map(d => d.rotulo), ['Visão geral', 'Facebook', 'Instagram', 'Análise estratégica', 'Relatórios', 'Indicador RGI', 'Status das coletas']);
  assert.equal(new Set(NAV.DESTINOS.map(d => d.id)).size, 7);
  for (const d of NAV.DESTINOS) assert.ok(NAV.GRUPOS.some(g => g.id === d.grupo) && NAV.ICONES[d.icone], d.id);
});

test('Todos os destinos do menu estão implementados (Visão geral liberada na E3); Status das coletas liberado na E6', () => {
  for (const pagina of ['index', 'rgi', 'status']) {
    const html = NAV.html(pagina);
    assert.ok(/Visão geral/.test(html), pagina + ' mostra a Visão geral (E3)');
    assert.ok(/href="status\.html"/.test(html) && /Status das coletas/.test(html), pagina + ' mostra Status das coletas');
    assert.ok(NAV.agrupados(pagina).some(g => g.id === 'navegacao'), 'grupo Navegação aparece');
  }
  assert.deepEqual(NAV.DESTINOS.filter(d => !d.pronto).map(d => d.etapa).sort(), [], 'nenhum destino pendente');
});

test('index: preserva abas role=tab (#tabs), links de análise e relatórios e link rgi.html', () => {
  const html = NAV.html('index');
  assert.match(html, /id="tabs"[^>]*role="tablist"|role="tablist"[^>]*id="tabs"/);
  assert.match(html, /href="analise.html"/);
  assert.match(html, /href="relatorios.html"/);
  assert.match(html, /href="rgi\.html"/);
});

test('rgi: links para o painel e página atual marcada com aria-current', () => {
  const html = NAV.html('rgi');
  assert.match(html, /href="index\.html\?rede=facebook"/);
  assert.match(html, /href="index\.html\?rede=instagram"/);
  assert.match(html, /href="rgi\.html" aria-current="page"/);
  assert.match(html, /href="analise\.html"/);
  assert.match(html, /href="relatorios\.html"/);
  assert.ok(!/btnReportNav/.test(html), 'o botão de ação existe só no painel');
});

test('páginas: botão de menu acessível, aside .app-nav, scripts e CSS com o token de cache da E1', () => {
  for (const f of ['index.html', 'rgi.html']) {
    const h = read(f);
    assert.match(h, /<button class="nav-toggle" id="nav-toggle" type="button" aria-controls="app-nav" aria-expanded="false"/, f);
    assert.match(h, /<aside class="app-nav[^"]*" id="app-nav"/, f);
    assert.match(h, /id="app-nav-inner"/, f);
    assert.match(h, /<a class="skip" href="#content">/, f);
    for (const name of ['shell.css', 'painel.css', 'navegacao.js']) {
      const u = [...h.matchAll(/(?:src|href)="([^"]*)"/g)].map(m => m[1]).filter(x => x.split('?')[0].endsWith(name));
      assert.equal(u.length, 1, f + ' ' + name);
      assert.ok(u[0].endsWith('?v=' + (name === 'navegacao.js' ? require('./tokens_cache.cjs')['navegacao.js'] : TOKEN)), f + ' ' + u[0]);
    }
  }
  const idx = read('index.html');
  assert.ok(idx.includes('interface/app.js?v=' + require('./tokens_cache.cjs')['app.js']));
  assert.ok(idx.indexOf('navegacao.js') < idx.indexOf('interface/app.js'), 'navegacao.js precisa carregar antes de app.js (cria #tabs)');
  assert.ok(/strategy\.css\?v=e1-shell/.test(idx) && /rgi\.css\?v=rgi-contraste/.test(read('rgi.html')));
});

test('shell.css: tokens e medidas do Clipping', () => {
  const css = read('historico/interface/shell.css');
  for (const t of ['--bg:#eef0ef', '--surface:#fff', '--fg:#17251d', '--muted:#586a5e', '--line:#d7dcd8', '--accent:#1d4ed8', '--accent-ink:#163fb0', '--accent-bg:#eaf0fd', '--pen:#955b06', '--pen-bg:#fdf3d6',
    '--shadow:0 14px 36px -26px rgba(4,32,16,.45)', "'Montserrat',Arial,Helvetica,sans-serif"]) assert.ok(css.includes(t), t);
  assert.match(css, /grid-template-columns:220px minmax\(0,1fr\)/);
  assert.match(css, /\.brand img \{ height:44px; width:auto/);
  assert.match(css, /\.app-nav \{[^}]*padding:24px 14px/);
  assert.match(css, /min-height:48px/);
  assert.match(css, /width:21px; height:21px/);
  assert.match(css, /max-width:850px/);
});

test('shell.css: sem limite global de largura (cabeçalho e conteúdo fluidos)', () => {
  const css = read('historico/interface/shell.css');
  assert.match(css, /\.top>\.wrap \{[^}]*max-width:none/);
  assert.match(css, />main\.wrap \{[^}]*max-width:none/);
  assert.ok(!/max-width:\s*(1[0-9]{3})px/.test(css.replace(/\(max-width:[^)]*\)/g, '')), 'nenhum max-width fixo >= 1000px no shell');
  assert.ok(!/1360px/.test(css + read('historico/interface/painel.css')));
});

test('app.js: abas de rede mantêm id, role=tab, data-p e ganham ícone e nav-item', () => {
  const js = read('historico/interface/app.js');
  assert.match(js, /class="tab nav-item" id="tab-'\+key\+'" data-p="'\+key\+'" role="tab"/);
});

test('arquivos de dados e coletores não foram tocados pela E1 (somente front-end do shell)', () => {
  const { execSync } = require('node:child_process');
  let changed = '';
  try { changed = execSync('git diff --name-only origin/main...HEAD', {cwd: root, encoding: 'utf8'}); } catch (_) { return; }
  // E6 acrescenta (somente) o catálogo de status e seu gerador/workflow, sem tocar nos coletores existentes.
  const e6 = new Set(['historico/data/catalogo.json', 'scripts/gerar_catalogo.py', 'scripts/verificar_publicacao.py', '.github/workflows/catalogo.yml']);
  // PR #45 (monitoramento da Graph API) acrescenta, de forma aditiva, a leitura dos cabeçalhos de uso no coletor de stories.
  e6.add('scripts/graph_usage.py'); e6.add('scripts/update_stories.py');
  // Entrega 1 (base institucional): somente acrescenta psycopg2-binary ao job de testes Python do CI (testes de banco); nenhum coletor/dado de producao.
  e6.add('.github/workflows/tests.yml');
  e6.add('.github/workflows/sincronizar-resumos.yml'); // Frente B: fluxo novo, desligado
  // Coletor de contas Meta (PRs de completude): esquema, coletor e seu workflow, sem tocar nos demais coletores.
  e6.add('scripts/catalogo_artefato.py'); e6.add('tests/test_workflow_permissoes.py'); e6.add('scripts/account_observations.py'); e6.add('scripts/account_schema.py'); e6.add('.github/workflows/update-account-observations.yml');
  for (const f of changed.split('\n').filter(Boolean).filter(f => !e6.has(f)))
    assert.ok(!/^(dados\/|historico\/data\/|scripts\/|\.github\/workflows\/)/.test(f), 'arquivo proibido na E1: ' + f);
});
