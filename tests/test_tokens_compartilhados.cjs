'use strict';
// Tokens de cache compartilhados: cada script compartilhado tem o mesmo ?v= em todas as páginas que o carregam, igual ao de tokens_cache.cjs,
// e o arquivo existe. Impede páginas independentes (Análise, Relatórios) com versão diferente do painel.
const test = require('node:test'), assert = require('node:assert/strict');
const fs = require('node:fs'), path = require('node:path');
const TK = require('./tokens_cache.cjs');
const root = path.join(__dirname, '..');
const paginas = fs.readdirSync(root).filter(f => f.endsWith('.html'));
for (const [arquivo, token] of Object.entries(TK)) {
  test(`token de cache de ${arquivo} é ${token} em todas as páginas que o carregam`, () => {
    const usos = [];
    for (const p of paginas) for (const m of fs.readFileSync(path.join(root, p), 'utf8').matchAll(new RegExp('interface/' + arquivo.replace('.', '\\.') + '\\?v=([^"\']+)', 'g'))) usos.push([p, m[1]]);
    assert.ok(usos.length >= 1, arquivo + ' não é carregado por nenhuma página');
    for (const [p, v] of usos) assert.equal(v, token, `${p}: ${arquivo}?v=${v} ≠ ${token}`);
    assert.ok(fs.existsSync(path.join(root, 'historico/interface', arquivo)));
  });
}
test('Análise e Relatórios carregam o mesmo app.js, audiencia.js e areas.js do painel', () => {
  for (const p of ['analise.html', 'relatorios.html']) {
    const h = fs.readFileSync(path.join(root, p), 'utf8');
    for (const a of ['app.js', 'areas.js', 'audiencia.js', 'navegacao.js']) assert.ok(h.includes(`interface/${a}?v=${TK[a]}`), `${p} ${a}`);
  }
});
