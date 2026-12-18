'use strict';
const test = require('node:test'), assert = require('node:assert/strict');
const crypto = require('node:crypto'), fs = require('node:fs'), path = require('node:path');
const api = require('../historico/interface/app.js');

const record = (group, metrics, year = 2024, quarter = 1) => ({
  id: group + Math.random(), group, network: group === 'facebook' ? 'facebook' : 'instagram', year, quarter,
  date: year + '-0' + (quarter * 3 - 2) + '-10', format: 'image', title: '', metrics, metric_sources: {}
});
const bundle = (group, records) => ({manifest: {periods: ['2024 Q1']}, [group]: {records}});

const reg = api.UNCOLLECTED_REGISTRY;
const sources = e => e.evidence;

test('registry: only entries with cited documentary evidence are active; the rest are pending with a reason', () => {
  for (const e of reg) {
    if (e.status === 'comprovado') assert.ok(Array.isArray(e.evidence) && e.evidence.length && e.evidence.every(t => String(t).length > 20), e.id);
    else { assert.equal(e.status, 'pendente', e.id); assert.ok(e.motivo, e.id); assert.equal(sources(e), undefined); }
  }
});

test('zero inside a registered period/metric becomes n/d, even when other interactions are zero or positive', () => {
  const fb = record('facebook', {reactions: 5, comments: 0, shares: 0, clicks: 0, views: 0, impressions: 0}, 2024, 1);
  const out = api.flagUncollectedZeros(bundle('facebook', [fb]));
  assert.equal(out.facebook.records[0].metrics.views, null);
  assert.equal(out.facebook.records[0].metrics.impressions, 0, 'impressions is pending: zero preserved');
  assert.equal(out.facebook.records[0].metrics.reactions, 5);
  assert.deepEqual(out.manifest.uncollectedZeros['2024 Q1 facebook'], {views: 1});
  assert.equal(fb.metrics.views, 0, 'input is never mutated');
});

test('other interactions are never proof: zero outside the registered periods is preserved', () => {
  for (const [y, q] of [[2024, 3], [2024, 4], [2025, 1], [2026, 2]]) {
    const fb = record('facebook', {reactions: 50, comments: 9, shares: 3, clicks: 7, views: 0, impressions: 0}, y, q);
    const input = bundle('facebook', [fb]);
    assert.equal(api.flagUncollectedZeros(input), input, y + ' Q' + q);
  }
});

test('legitimate zeros and positive values inside the registered period are preserved', () => {
  const rows = [record('instagram-posts', {reach: 40, likes: 3, comments: 0, shares: 0, saved: 0, views: 0}, 2024, 2),
                record('instagram-posts', {reach: 40, likes: 3, comments: 0, shares: 0, saved: 0, views: 77}, 2024, 2)];
  const out = api.flagUncollectedZeros(bundle('instagram-posts', rows))['instagram-posts'];
  assert.equal(out.records[0].metrics.views, null);
  assert.equal(out.records[1].metrics.views, 77);
  assert.equal(out.records[0].metrics.comments, 0);
  assert.equal(out.records[0].metrics.saved, 0);
});

test('pending entries (impressions, stories reach, 2024 Q3) are not applied', () => {
  const st = record('instagram-stories', {views: 0, reach: 0, likes: 3, replies: 0, navigation: 0, profile_visits: 0}, 2024, 3);
  const input = bundle('instagram-stories', [st]);
  assert.equal(api.flagUncollectedZeros(input), input);
  const q1 = record('instagram-stories', {views: 0, reach: 0, likes: 3, replies: 0, navigation: 0, profile_visits: 0}, 2024, 1);
  const out = api.flagUncollectedZeros(bundle('instagram-stories', [q1]))['instagram-stories'].records[0];
  assert.equal(out.metrics.views, null);
  assert.equal(out.metrics.reach, 0, 'stories reach is pending');
});

test('an injected registry without evidence converts nothing', () => {
  const fb = record('facebook', {views: 0, reactions: 5}, 2024, 1);
  const input = bundle('facebook', [fb]);
  const none = [{id: 'x', group: 'facebook', metric: 'views', periods: ['2024 Q1'], status: 'comprovado', evidence: []}];
  assert.equal(api.flagUncollectedZeros(input, none), input);
});

test('flagging is idempotent and keeps record counts', () => {
  const rows = [record('instagram-posts', {reach: 40, likes: 3, comments: 0, shares: 0, saved: 0, views: 0}, 2024, 1)];
  const once = api.flagUncollectedZeros(bundle('instagram-posts', rows));
  const twice = api.flagUncollectedZeros(once);
  assert.equal(twice.manifest.uncollectedZeros['2024 Q1 instagram-posts'].views, 1);
  assert.equal(twice['instagram-posts'].records.length, 1);
  assert.equal(api.metricSum(twice['instagram-posts'].records, 'views').value, null);
  assert.equal(api.metricSum(twice['instagram-posts'].records, 'count').value, 1);
});

test('real data: exactly the registered quarters change, nothing else', () => {
  const dir = path.join(__dirname, '..', 'historico', 'data');
  const read = n => JSON.parse(fs.readFileSync(path.join(dir, n + '.json'), 'utf8'));
  const expected = {facebook: {views: ['2024 Q1', '2024 Q2']}, 'instagram-posts': {views: ['2024 Q1', '2024 Q2']}, 'instagram-stories': {views: ['2024 Q1', '2024 Q2']}};
  for (const [group, metrics] of Object.entries(expected)) {
    const doc = read(group);
    const out = api.flagUncollectedZeros({manifest: {}, [group]: doc})[group];
    doc.records.forEach((r, i) => {
      for (const [m, v] of Object.entries(r.metrics)) {
        const inScope = metrics[m]?.includes(r.year + ' Q' + r.quarter) && v === 0;
        assert.equal(out.records[i].metrics[m], inScope ? null : v, group + ' ' + r.year + 'Q' + r.quarter + ' ' + m);
      }
    });
  }
});

test('original historical files are not rewritten by this rule (hash from manifest)', () => {
  const dir = path.join(__dirname, '..', 'historico', 'data');
  const manifest = JSON.parse(fs.readFileSync(path.join(dir, 'manifest.json'), 'utf8'));
  for (const name of ['facebook', 'instagram-posts', 'instagram-stories']) {
    const doc = JSON.parse(fs.readFileSync(path.join(dir, name + '.json'), 'utf8'));
    assert.equal(doc.source_sha256, manifest.source.sha256);
    assert.ok(doc.records.some(r => Object.values(r.metrics).some(v => v === 0)), 'zeros remain in the stored file');
    assert.ok(doc.records.every(r => Object.values(r.metrics).every(v => v !== null)), 'stored file has no synthetic nulls');
  }
});
