'use strict';
// Evita que HTML novo carregue JS/CSS antigos em cache (ex.: app.js novo sem features.js com applyTemporalCut).
const test = require('node:test'), assert = require('node:assert/strict');
const fs = require('node:fs'), path = require('node:path');
const root = path.join(__dirname, '..');
const html = f => fs.readFileSync(path.join(root, f), 'utf8');
const refs = (f, name) => [...html(f).matchAll(/(?:src|href)="([^"]*)"/g)].map(m => m[1]).filter(u => u.split('?')[0].endsWith(name));
const TOKEN = 'recorte-2025';

test('scripts and styles changed by the temporal cut are loaded with the new cache token', () => {
  const expected = {
    'index.html': ['historico/style.css', 'usability.css', 'features.js', 'exports.js'],   // app.js, navegacao.js e accounts.js: token da E3 (ver test_visao_geral_integracao.cjs); strategy.js: token da E6 (ver test_status_e6.cjs)
    'rgi.html': ['historico/style.css', 'usability.css'],   // rgi.js e rgi.css: token rgi-contraste (ver test_rgi_contraste.cjs)
    'historico/index.html': ['style.css', 'app.js']
  };
  for (const [file, names] of Object.entries(expected))
    for (const name of names) {
      const found = refs(file, name);
      assert.ok(found.length >= 1, file + ' ' + name);
      for (const url of found) assert.ok(url.endsWith('?v=' + (name==='exports.js'?'areas-1':TOKEN)), file + ' ' + url);
    }
});

test('every local script/stylesheet referenced by the pages exists', () => {
  for (const file of ['index.html', 'rgi.html', 'historico/index.html','analise.html','relatorios.html'])
    for (const m of html(file).matchAll(/(?:src|href)="([^":]+\.(?:js|css))(?:\?[^"]*)?"/g))
      assert.ok(fs.existsSync(path.join(root, path.dirname(file), m[1])), file + ' ' + m[1]);
});
