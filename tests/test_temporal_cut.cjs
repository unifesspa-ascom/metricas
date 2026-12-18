'use strict';
// Recorte institucional: o painel considera apenas dados a partir de 1º/jan/2025 (sem limite superior).
const test = require('node:test'), assert = require('node:assert/strict');
const fs = require('node:fs'), path = require('node:path'), crypto = require('node:crypto');
const F = require('../historico/interface/features.js');
const app = require('../historico/interface/app.js');
const legacy = require('../historico/app.js');

const DATA = path.join(__dirname, '..', 'historico', 'data');
const read = n => JSON.parse(fs.readFileSync(path.join(DATA, n + '.json'), 'utf8'));
const groups = ['facebook', 'instagram-posts', 'instagram-stories'];
const bundle = () => { const b = {manifest: read('manifest'), summary: read('summary'), validation: read('validation')}; for (const g of groups) b[g] = read(g); return b; };

test('applyTemporalCut keeps only records and periods from 2025 onwards', () => {
  const raw = bundle(), out = F.applyTemporalCut(raw);
  for (const g of groups) {
    assert.ok(out[g].records.length > 0);
    assert.ok(out[g].records.every(r => r.year >= 2025 && r.date >= '2025-01-01'), g);
    assert.equal(out[g].records.length, raw[g].records.filter(r => r.year >= 2025).length, g);
  }
  assert.ok(out.manifest.periods.every(p => Number(p.slice(0, 4)) >= 2025));
  assert.ok(out.summary.periods.every(p => p.year >= 2025));
  assert.ok(out.validation.checks.every(c => Number(c.period.slice(0, 4)) >= 2025));
  assert.equal(out.manifest.validation.checks, out.validation.checks.length);
  assert.equal(out.manifest.validation.matched + out.manifest.validation.divergences + out.manifest.validation.unavailable, out.manifest.validation.checks);
  assert.deepEqual(out.manifest.record_counts, Object.fromEntries(groups.map(g => [g, out[g].records.length])));
});

test('2025 data stored in the same files as 2024 is not harmed', () => {
  const raw = bundle(), out = F.applyTemporalCut(raw);
  for (const g of groups) {
    const expected = raw[g].records.filter(r => r.year >= 2025);
    assert.deepEqual(out[g].records, expected, g);
  }
  assert.ok(out.manifest.periods.includes('2025 Q1') && out.manifest.periods.includes('2026 Q3'));
});

test('cut is idempotent, non-mutating and keeps future years (2027, 2028, ...)', () => {
  const raw = bundle();
  raw.manifest.periods.push('2027 Q1', '2028 Q4');
  raw.facebook.records.push({id: 'fut', group: 'facebook', network: 'facebook', year: 2027, quarter: 1, date: '2027-02-10', metrics: {}}, {id: 'old', group: 'facebook', network: 'facebook', year: 2024, quarter: 4, date: '2024-12-31', metrics: {}});
  const before = JSON.stringify(raw), once = F.applyTemporalCut(raw);
  assert.equal(JSON.stringify(raw), before, 'input untouched');
  assert.ok(once.manifest.periods.includes('2027 Q1') && once.manifest.periods.includes('2028 Q4'));
  assert.ok(once.facebook.records.some(r => r.id === 'fut'));
  assert.ok(!once.facebook.records.some(r => r.id === 'old'), '31/12/2024 is out');
  assert.deepEqual(F.applyTemporalCut(once), once);
});

test('the original historical files still contain 2024 and are untouched (hash)', () => {
  const manifest = read('manifest');
  for (const g of groups) {
    const doc = read(g);
    assert.equal(doc.source_sha256, manifest.source.sha256);
    assert.ok(doc.records.some(r => r.year === 2024), g + ' keeps 2024 in the repository');
  }
  assert.ok(read('manifest').periods.includes('2024 Q1'));
  assert.ok(read('summary').periods.some(p => p.year === 2024));
});

test('selections for 2024 are rejected; 2025, 2027 and later are accepted', () => {
  const c = {network: 'both', periodType: 'quarter', quarter: 1};
  for (const year of [2024, '2024', 2023, 2000]) assert.throws(() => F.config({...c, year}), /ano/);
  for (const year of [2025, 2026, 2027, 2028, 2035]) assert.equal(F.config({...c, year}).year, year);
  assert.throws(() => F.range({...c, year: 2024, periodType: 'month', month: 12}));
});

test('exports and reports cannot select 2024 records (CSV/PDF go through prepareRows)', () => {
  const out = F.applyTemporalCut(bundle());
  for (const input of [{year: 2025, periodType: 'year'}, {year: 2025, periodType: 'quarter', quarter: 1}, {year: 2025, periodType: 'month', month: 1}]) {
    const rows = F.prepareRows(out, {network: 'both', ...input});
    assert.ok(rows.length > 0);
    assert.ok(rows.every(r => r.date >= '2025-01-01'));
  }
  assert.throws(() => F.prepareRows(out, {network: 'both', year: 2024, periodType: 'year'}));
});

test('navigation periods and comparisons never include 2024', () => {
  const raw = bundle();
  // Mesmo com 2024 presente no manifesto cru, a navegação o descarta.
  assert.ok(app.navigationPeriods(raw.manifest).every(p => Number(p.slice(0, 4)) >= 2025));
  assert.ok(legacy.navigationPeriods(raw.manifest).every(p => Number(p.slice(0, 4)) >= 2025));
  const cut = F.applyTemporalCut(raw);
  const cmp = app.comparison(cut.facebook.records, cut.manifest.periods, 'all', 'count');
  assert.ok(cmp.rows.length > 0 && cmp.rows.every(r => r.year >= 2025));
  assert.deepEqual(app.periodOptions(raw.manifest, 2024), [4, 3, 2, 1].filter(() => false));
});

test('legacy historical page applies the same cut', () => {
  const out = legacy.temporalCut(bundle());
  for (const g of groups) assert.ok(out[g].records.every(r => r.year >= 2025));
  assert.ok(out.manifest.periods.every(p => Number(p.slice(0, 4)) >= 2025));
});

test('source code carries no hard-coded 2024 selectors and RGI filters exercises', () => {
  const dir = path.join(__dirname, '..', 'historico', 'interface');
  for (const f of ['app.js', 'features.js', 'strategy.js', 'rgi.js', 'audience.js', 'exports.js']) {
    const src = fs.readFileSync(path.join(dir, f), 'utf8');
    assert.ok(!/(?<![\d-])2024(?![\d-])/.test(src), f + ' mentions 2024');
  }
  const rgi = fs.readFileSync(path.join(dir, 'rgi.js'), 'utf8');
  assert.match(rgi, /ano=gte\.2025/);
  assert.match(rgi, /filter\(x=>Number\(x\.ano\)>=2025\)/);
  const readme = fs.readFileSync(path.join(__dirname, '..', 'README.md'), 'utf8');
  assert.match(readme, /Recorte temporal/);
});
