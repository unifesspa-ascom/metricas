'use strict';
const {test} = require('node:test'), assert = require('node:assert/strict');
const A = require('../historico/interface/app.js');

const row = (id, date, metrics = {views: null}) => ({id, date, year: Number(date.slice(0, 4)),
  quarter: Math.ceil(Number(date.slice(5, 7)) / 3), group: 'facebook', network: 'facebook', format: 'image', metrics, metric_sources: {}});
const supplement = (start, end, collected, id = '1_1', date = end) => ({schema_version: 1, source: 'Supermetrics Facebook Insights', start, end,
  collected_on: collected, metric_ids: {views: 'post_media_views', viewers: 'post_total_media_views_unique'},
  records: [{id, date, views: 10, viewers: 7}]});
const bundle = (key, date) => ({manifest: {historicalPeriods: ['2026 Q3'], periods: ['2026 Q3', key], metricoolQuarters: {[key]: {collectedOn: date, end: date}}},
  facebook: {records: [row('1_1', date)]}});

test('supplement period comes from the file: another quarter works and keeps its own origin', () => {
  const out = A.addFacebookViewsSupplement(bundle('2027 Q1', '2027-02-10'), supplement('2027-01-01', '2027-02-10', '2027-02-11', '1_1', '2027-02-10'));
  assert.equal(out.facebook.records[0].metrics.views, 10);
  assert.equal(out.facebook.records[0].metric_sources.views, 'Supermetrics Facebook Insights · 11/02/2027');
  assert.deepEqual(out.manifest.facebookViewsSupplement, {key: '2027 Q1', views: 1, viewers: 1, collectedOn: '2027-02-11', end: '2027-02-10'});
});

test('December 2026 supplement keeps its original source label and date', () => {
  const out = A.addFacebookViewsSupplement(bundle('2026 Q4', '2026-12-15'), supplement('2026-10-01', '2026-12-15', '2026-12-16', '1_1', '2026-12-15'));
  assert.equal(out.facebook.records[0].metric_sources.views, 'Supermetrics Facebook Insights · 16/12/2026');
});

test('records of other quarters are untouched by a supplement for a different quarter', () => {
  const b = bundle('2027 Q1', '2027-02-10');
  b.facebook.records.push(row('1_2', '2026-12-15'));
  const s = supplement('2027-01-01', '2027-02-10', '2027-02-11');
  s.records.push({id: '1_2', date: '2026-12-15', views: 99, viewers: 9});
  assert.throws(() => A.addFacebookViewsSupplement(b, s), /inválido/);
});

test('malformed periods are rejected: start not at quarter start, end past quarter, collection before end', () => {
  const b = bundle('2027 Q1', '2027-02-10');
  for (const s of [supplement('2027-01-02', '2027-02-10', '2027-02-11'), supplement('2027-01-01', '2027-04-02', '2027-04-03', '1_1', '2027-02-10'),
    supplement('2027-01-01', '2027-02-10', '2027-02-09'), supplement('2027-02-01', '2027-02-10', '2027-02-11')]) {
    assert.throws(() => A.addFacebookViewsSupplement(b, s), /inválido/);
  }
});

test('Metricool quarters are accepted for any non-consolidated quarter, never for consolidated ones', () => {
  const base = {manifest: {periods: ['2026 Q3'], historicalPeriods: ['2026 Q3']}, facebook: {records: []}, 'instagram-posts': {records: []}};
  const snap = (start, end) => ({schema_version: 1, source: 'Metricool', start, end, collected_on: end, records: {facebook: [], 'instagram-posts': []}});
  assert.ok(A.addMetricoolQuarter(base, snap('2027-01-01', '2027-01-20')).manifest.periods.includes('2027 Q1'));
  assert.throws(() => A.addMetricoolQuarter(base, snap('2026-07-01', '2026-07-20')), /inválido/);
});
