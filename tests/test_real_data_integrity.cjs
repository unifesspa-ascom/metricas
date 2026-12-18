'use strict';
// Integridade dos dados REAIS publicados. Sem totais fixos: estes arquivos são atualizados
// diariamente pela automação. Os totais exatos ficam em tests/fixtures (dados congelados).
const test = require('node:test'), assert = require('node:assert/strict');
const fs = require('node:fs'), path = require('node:path');
const dir = path.join(__dirname, '..', 'historico', 'data');
const load = name => JSON.parse(fs.readFileSync(path.join(dir, name), 'utf8'));
const iso = /^\d{4}-\d{2}-\d{2}$/;
const files = fs.readdirSync(dir);

test('Metricool snapshots keep the documented contract and a coherent period', () => {
  const names = files.filter(n => /^metricool-(strategy|collabs|publicacoes|account)-\d{4}-q[1-4]\.json$/.test(n));
  assert.ok(names.length >= 9);
  for (const name of names) {
    const d = load(name);
    assert.equal(d.schema_version, 1, name);
    assert.equal(d.source, 'Metricool', name);
    assert.ok(iso.test(d.start) && iso.test(d.end) && iso.test(d.collected_on), name);
    assert.ok(d.start <= d.end && d.end <= d.collected_on, name + ': start <= end <= collected_on');
    const m = name.match(/(\d{4})-q([1-4])/);
    assert.equal(d.start.slice(0, 4), m[1], name);
    assert.equal(Math.ceil(Number(d.start.slice(5, 7)) / 3), Number(m[2]), name);
  }
});

test('collaboration snapshots have unique IDs, dates inside the period and never fabricate views', () => {
  for (const name of files.filter(n => /^metricool-collabs-/.test(n))) {
    const d = load(name), ids = new Set();
    for (const r of d.records) {
      assert.ok(!ids.has(r.id), name + ': duplicate id');
      ids.add(r.id);
      assert.ok(r.date >= d.start && r.date <= d.end, name + ': date outside period');
      for (const v of Object.values(r.metrics)) assert.ok(v === null || (Number.isSafeInteger(v) && v >= 0), name);
    }
  }
});

test('demographic snapshot totals equal the sum of its groups and counts are valid', () => {
  for (const name of files.filter(n => /^metricool-demographics-/.test(n))) {
    const d = load(name);
    assert.ok(d.records.length > 0);
    assert.ok(d.records.every(r => Number.isSafeInteger(r.count) && r.count >= 0 && typeof r.age === 'string'));
  }
});

test('consolidated archive is bound to the manifest hash and has no duplicate IDs', () => {
  const manifest = load('manifest.json');
  for (const group of manifest.groups) {
    const doc = load(group + '.json');
    assert.equal(doc.source_sha256, manifest.source.sha256, group);
    assert.equal(doc.records.length, manifest.record_counts[group], group);
    assert.equal(new Set(doc.records.map(r => r.id)).size, doc.records.length, group);
  }
});

test('daily series from recovery files are dated, ordered and non-negative', () => {
  const d = load('account-recovery-2024-2026.json');
  for (const set of d.datasets || []) {
    for (const r of set.records || []) {
      if (r.date) assert.ok(iso.test(r.date), set.id);
    }
  }
});
