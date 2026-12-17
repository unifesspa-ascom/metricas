const test=require('node:test'),assert=require('node:assert/strict');
const {summarise,range}=require('../historico/interface/accounts.js');
const d=require('../historico/data/account-recovery-2024-2026.json');
test('Q4 recovery does not mix sources and keeps incomplete flows',()=>{
 const fb=summarise(d,null,'facebook',range(2026,4));
 const ig=summarise(d,null,'instagram',range(2026,4));
 assert.equal(fb.history.source,'Supermetrics');assert.equal(fb.history.value,21512);assert.equal(fb.history.days,77);
 assert.equal(fb.gains.days,46);assert.equal(fb.losses.days,52);assert.ok(fb.balance.days<=46);
 assert.equal(ig.history.days,32);assert.equal(ig.gains.value,4309);assert.equal(ig.losses.value,2597);
 assert.equal(ig.balance.value,1712);assert.equal(ig.balance.days,75);assert.equal(ig.reels.length,13);
});
test('new year unavailable, zero is valid, same-source records preserved',()=>{
 let s=summarise(d,null,'instagram',range(2027,1));
 assert.equal(s.gains.value,null);assert.equal(s.history.value,null);
 const ongoing={source:'Metricool',schema_version:1,records:{instagram:[{date:'2027-01-01',IGEV43:0,IGEV44:2},{date:'2027-01-02',IGEV43:1}]}};
 s=summarise(d,{observations:[{date:'2027-01-02',networks:{instagram:{followers_count:43000}}}]},'instagram',range(2027,1),ongoing);
 assert.equal(s.gains.value,1);assert.equal(s.balance.value,-2);assert.equal(s.balance.days,1);assert.equal(s.direct.value,43000);assert.equal(s.history.value,null);
});
test('recovery preserves 730 distinct FB observations',()=>{
 const rows=d.datasets.find(x=>x.id==='sm-fb-followers').records;
 assert.equal(rows.length,730);assert.equal(new Set(rows.map(x=>x.date)).size,730);
});

const {collabRows}=require('../historico/interface/accounts.js');
test('expanded Instagram series preserves actual daily values and old unavailable totals',()=>{
 const s=summarise(d,null,'instagram',range(2026,1));
 assert.equal(s.gains.days,90);assert.equal(s.losses.days,90);assert.equal(s.history.value,null);
 assert.equal(d.datasets.find(x=>x.id==='sm-ig-account').records.length,729);
 assert.equal(summarise(d,null,'instagram',range(2025,1)).views.value,null);
 assert.equal(d.reels.records.length,143);
});
test('collaboration inventory is independent and quarter filters apply',()=>{
 const q4=require('../historico/data/metricool-collabs-2026-q4.json');
 const rows=collabRows(q4,range(2026,4));
 assert.equal(rows.length,96);assert.equal(new Set(rows.map(x=>x.id)).size,96);
 assert.ok(rows.some(x=>x.metrics.views===null));
 assert.equal(collabRows(q4,range(2027,1)).length,0);
 assert.equal(collabRows({...q4,records:[...q4.records,q4.records[0]]},range(2026,4)).length,96);
 assert.equal(collabRows(require('../historico/data/metricool-collabs-2026-q3.json'),range(2026,3)).length,74);
});
