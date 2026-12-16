'use strict';
const {test}=require('node:test'),assert=require('node:assert/strict');
const A=require('../historico/interface/app.js');
const data={};for(const k of ['facebook','instagram-posts','instagram-stories','manifest'])data[k]=require('../historico/data/'+k+'.json');
test('Q4 accepts missing captions without mutating source and preserves historical rows',()=>{
 const snapshot=require('../historico/data/metricool-publicacoes-2026-q4.json');
 const out=A.addMetricoolQuarter(data,snapshot);
 for(const group of ['facebook','instagram-posts']){
   assert.equal(out[group].records.length,data[group].records.length+snapshot.records[group].length);
   assert.ok(out[group].records.every(r=>typeof r.title==='string'));
 }
 const row=snapshot.records.facebook[0];
 const missing={...snapshot,records:{facebook:[{...row,title:null}], 'instagram-posts':[]}};
 const testOut=A.addMetricoolQuarter(data,missing);
 assert.equal(testOut.facebook.records.at(-1).title,'');
 assert.equal(missing.records.facebook[0].title,null);
});
test('automatic rollover recognizes new quarter and protects period boundaries and duplicate ids',()=>{
 const row={id:'test-2027',group:'facebook',network:'facebook',date:'2027-01-01',year:2027,quarter:1,title:null,metrics:{reach:0}};
 const snapshot={schema_version:1,source:'Metricool',start:'2027-01-01',end:'2027-01-02',collected_on:'2027-01-02',records:{facebook:[row], 'instagram-posts':[]}};
 const out=A.addMetricoolQuarter(data,snapshot);
 assert.ok(out.manifest.periods.includes('2027 Q1'));
 assert.deepEqual(out.manifest.historicalPeriods,data.manifest.periods);
 assert.equal(out.manifest.metricoolQuarters['2027 Q1'].collectedOn,'2027-01-02');
 assert.equal(out.facebook.records.at(-1).metrics.reach,0);
 assert.throws(()=>A.addMetricoolQuarter(out,snapshot));
 assert.throws(()=>A.addMetricoolQuarter(data,{...snapshot,end:'2027-04-01'}));
 assert.throws(()=>A.addMetricoolQuarter(data,{...snapshot,records:{facebook:[{...row,date:'2026-12-31'}],'instagram-posts':[]}}));
});
