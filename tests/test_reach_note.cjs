'use strict';
const test = require('node:test'), assert = require('node:assert/strict');
const api = require('../historico/interface/app.js');
const exportsApi = require('../historico/interface/exports.js');

test('summary CSV keeps the reach column and explains it is not unique reach', () => {
  const csv = api.summaryCSV([{period: '2026 Q3', group: 'instagram-posts', metrics: {count: 2, views: 5, likes: 1, reactions: null, reach: null},
    coverage: {count: {known: 2, total: 2, value: 2}}}], {file: 'f.xlsx', sha256: 'abc'});
  const [header, row] = csv.replace('\ufeff', '').split('\r\n');
  assert.ok(header.includes('"soma_alcances_individuais"'));
  assert.ok(header.endsWith('"nota_alcance"'));
  assert.match(row, /mesma pessoa pode ser contabilizada mais de uma vez/);
  assert.match(row, /não representa o alcance único do período/);
});

test('record export labels per-post reach as not additive', () => {
  const csv = exportsApi.csv([{network: 'instagram', group: 'instagram-posts', id: '1', date: '2026-01-01', format: 'image', title: 't', url: null,
    metrics: {views: 3, reach: 2, likes: 1, comments: 0, shares: 0, saved: 0}}]);
  assert.match(csv.split('\r\n')[0], /Alcance individual \(não somar/);
});
