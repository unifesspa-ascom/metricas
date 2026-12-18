'use strict';
const test = require('node:test'), assert = require('node:assert/strict');
const crypto = require('node:crypto'), fs = require('node:fs'), path = require('node:path');
const api = require('../historico/interface/app.js');

const record = (group, metrics, year = 2024, quarter = 1) => ({
  id: group + Math.random(), group, network: group === 'facebook' ? 'facebook' : 'instagram', year, quarter,
  date: year + '-0' + (quarter * 3 - 2) + '-10', format: 'image', title: '', metrics, metric_sources: {}
});
const bundle = (group, records) => ({manifest: {periods: ['2024 Q1']}, [group]: {records}});

test('zero contradicted by other metrics of the same record becomes n/d', () => {
  const fb = record('facebook', {reactions: 5, comments: 0, shares: 0, clicks: 0, views: 0, impressions: 0});
  const out = api.flagUncollectedZeros(bundle('facebook', [fb]));
  assert.equal(out.facebook.records[0].metrics.views, null);
  assert.equal(out.facebook.records[0].metrics.impressions, null);
  assert.equal(out.facebook.records[0].metrics.reactions, 5);
  assert.deepEqual(out.manifest.uncollectedZeros['2024 Q1 facebook'], {views: 1, impressions: 1});
  assert.equal(fb.metrics.views, 0, 'input is never mutated');
});

test('legitimate zeros without contradiction are preserved', () => {
  const fb = record('facebook', {reactions: 0, comments: 0, shares: 0, clicks: 0, views: 0, impressions: 0});
  const ig = record('instagram-posts', {reach: 0, likes: 0, comments: 0, shares: 0, saved: 0, views: 0});
  const st = record('instagram-stories', {views: 0, reach: 0, likes: 0, replies: 0, navigation: 0, profile_visits: 0});
  for (const [group, row] of [['facebook', fb], ['instagram-posts', ig], ['instagram-stories', st]]) {
    const input = bundle(group, [row]);
    assert.equal(api.flagUncollectedZeros(input), input, 'same object returned when nothing is flagged');
  }
});

test('instagram stories: reach 0 with views > 0 is flagged; positive values are untouched', () => {
  const st = record('instagram-stories', {views: 120, reach: 0, likes: 3, replies: 0, navigation: 0, profile_visits: 0});
  const out = api.flagUncollectedZeros(bundle('instagram-stories', [st]))['instagram-stories'];
  assert.equal(out.records[0].metrics.reach, null);
  assert.equal(out.records[0].metrics.views, 120);
});

test('flagging is idempotent and keeps record counts', () => {
  const rows = [record('instagram-posts', {reach: 40, likes: 3, comments: 0, shares: 0, saved: 0, views: 0})];
  const once = api.flagUncollectedZeros(bundle('instagram-posts', rows));
  const twice = api.flagUncollectedZeros(once);
  assert.equal(twice.manifest.uncollectedZeros['2024 Q1 instagram-posts'].views, 1);
  assert.equal(twice['instagram-posts'].records.length, 1);
  assert.equal(api.metricSum(twice['instagram-posts'].records, 'views').value, null);
  assert.equal(api.metricSum(twice['instagram-posts'].records, 'count').value, 1);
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
