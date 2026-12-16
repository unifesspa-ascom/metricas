'use strict';
const {test}=require('node:test'),assert=require('node:assert/strict');
const A=require('../historico/interface/app.js'),E=require('../historico/interface/exports.js');
const row=(id,date='2026-12-15',metrics={views:null,reach:44,impressions:59})=>({id,date,year:Number(date.slice(0,4)),quarter:Math.ceil(Number(date.slice(5,7))/3),group:'facebook',network:'facebook',format:'image',metrics});
const supplement={schema_version:1,source:'Supermetrics Facebook Insights',start:'2026-10-01',end:'2026-12-15',collected_on:'2026-12-16',metric_ids:{views:'post_media_views',viewers:'post_total_media_views_unique'},records:[{id:'1_1',date:'2026-12-15',views:100,viewers:70},{id:'1_2',date:'2026-12-15',views:0,viewers:0},{id:'1_3',date:'2026-12-14',views:20,viewers:10},{id:'1_4',date:'2026-12-15',views:50,viewers:30}]};
const bundle={manifest:{historicalPeriods:['2026 Q3'],periods:['2026 Q3','2026 Q4'],metricoolQuarters:{'2026 Q4':{collectedOn:'2026-12-16',end:'2026-12-16'}}},facebook:{records:[row('1_1'),row('1_2'),row('1_3'),row('1_4','2026-09-30'),row('1_5'),row('1_6')] }};
test('exact ID/date match, zero, historic and unmatched rows unchanged; no mutation',()=>{
 const original=JSON.stringify(bundle),out=A.addFacebookViewsSupplement(bundle,supplement);
 assert.equal(JSON.stringify(bundle),original);
 assert.equal(out.facebook.records.length,bundle.facebook.records.length);
 assert.deepEqual(out.facebook.records[0].metrics,{views:100,reach:44,impressions:59,viewers:70});
 assert.equal(out.facebook.records[1].metrics.views,0);
 for(let i=2;i<6;i++)assert.deepEqual(out.facebook.records[i],bundle.facebook.records[i]);
 assert.equal(out.manifest.facebookViewsSupplement.views,2);
 assert.match(A.coverageNote({year:2026,quarter:4,network:'facebook'},out.manifest),/Supermetrics/);
 assert.match(E.csv(out.facebook.records),/Fonte: Visualizações/);
 assert.match(A.individualMetricsHTML(out.facebook.records[0]),/Visualizadores únicos desta publicação/);
});
test('confirmed values and consolidated periods never replaced; malformed supplements rejected',()=>{
 const existing={...bundle,facebook:{records:[row('1_1','2026-12-15',{views:5,viewers:3})]}};
 assert.deepEqual(A.addFacebookViewsSupplement(existing,supplement).facebook.records[0].metrics,{views:5,viewers:3});
 const consolidated={...bundle,manifest:{...bundle.manifest,historicalPeriods:['2026 Q4']}};
 assert.equal(A.addFacebookViewsSupplement(consolidated,supplement),consolidated);
 assert.throws(()=>A.addFacebookViewsSupplement(bundle,{...supplement,records:[...supplement.records,supplement.records[0]]}));
 assert.throws(()=>A.addFacebookViewsSupplement(bundle,{...supplement,records:[{...supplement.records[0],views:null}]}));
});

test('Meta direct is preferred before Supermetrics with confirmed zero and exact date',()=>{
 const collector={atualizado:'2026-12-16',facebook:[{id:'1_1',data:'2026-12-15',views:105,viewers:71},{id:'1_2',data:'2026-12-15',views:0,viewers:0},{id:'1_3',data:'2026-12-14',views:999,viewers:777},{id:'1_4',data:'2026-09-30',views:55,viewers:33},{id:'1_9',data:'2026-12-15',views:20,viewers:10}]};
 const before=JSON.stringify(bundle),direct=A.addFacebookMetaViews(bundle,collector),out=A.addFacebookViewsSupplement(direct,supplement);
 assert.equal(JSON.stringify(bundle),before);
 assert.equal(out.facebook.records.length,bundle.facebook.records.length);
 assert.deepEqual(out.facebook.records[0].metrics,{views:105,reach:44,impressions:59,viewers:71});
 assert.equal(out.facebook.records[1].metrics.views,0);
 for(let i=2;i<6;i++)assert.deepEqual(out.facebook.records[i],bundle.facebook.records[i]);
 assert.equal(out.manifest.facebookMetaViewQuarters['2026 Q4'].views,2);
 assert.equal(out.manifest.facebookViewsSupplement.views,0);
 assert.match(E.csv(out.facebook.records),/Meta Graph API/);
 assert.match(A.coverageNote({year:2026,quarter:4,network:'facebook'},out.manifest),/Complemento direto da Meta Graph API/);
 assert.doesNotMatch(A.coverageNote({year:2026,quarter:4,network:'instagram'},out.manifest),/Complemento direto/);
});
test('Meta direct works for 2027 and never overwrites consolidated or confirmed counters',()=>{
 const resolver={manifest:{historicalPeriods:['2026 Q4'],periods:['2026 Q4','2027 Q1'],metricoolQuarters:{'2026 Q4':{},'2027 Q1':{}}},facebook:{records:[row('1_1'),row('1_2','2027-01-01',{views:7,viewers:null}),row('1_3','2027-01-02',{views:null}),row('1_4','2027-01-03',{views:null}),{...row('1_5','2027-01-03'),format:'story'}]}};
 const source={atualizado:'2027-01-04',facebook:[{id:'1_1',data:'2026-12-15',views:55},{id:'1_2',data:'2027-01-01',views:8,viewers:6},{id:'1_3',data:'2027-01-02',views:0},{id:'1_4',data:'2027-01-03',views:1,viewers:2},{id:'1_5',data:'2027-01-03',views:99}]};
 const out=A.addFacebookMetaViews(resolver,source);
 assert.deepEqual(out.facebook.records[0],resolver.facebook.records[0]);
 assert.deepEqual(out.facebook.records[1].metrics,{views:7,viewers:6});
 assert.equal(out.facebook.records[2].metrics.views,0);
 assert.deepEqual(out.facebook.records[3],resolver.facebook.records[3]);
 assert.deepEqual(out.facebook.records[4],resolver.facebook.records[4]);
 assert.equal(out.manifest.facebookMetaViewQuarters['2027 Q1'].views,1);
 assert.equal(out.manifest.facebookMetaViewQuarters['2027 Q1'].viewers,1);
 assert.throws(()=>A.addFacebookMetaViews(resolver,{...source,facebook:[...source.facebook,source.facebook[0]]}));
});
test('Meta file missing counters leaves the Supermetrics fallback intact',()=>{
 const direct=A.addFacebookMetaViews(bundle,{atualizado:'2026-12-16',facebook:[{id:'1_1',data:'2026-12-15',views:null,viewers:false}]});
 const out=A.addFacebookViewsSupplement(direct,supplement);
 assert.equal(out.facebook.records[0].metrics.views,100);
 assert.equal(out.facebook.records[0].metrics.viewers,70);
 assert.equal(out.manifest.facebookViewsSupplement.views,2);
});
