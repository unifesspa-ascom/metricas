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
