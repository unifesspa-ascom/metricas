const test=require('node:test'),assert=require('node:assert/strict');
const {summary,demographic,range,collabCount}=require('../historico/interface/strategy.js');
const ds=[1,2,3,4].map(q=>require('../historico/data/metricool-strategy-2026-q'+q+'.json'));
test('2026 daily series and Q4 coverage do not invent zero',()=>{
 const q1=summary(ds,'instagram',range(2026,1)),q4=summary(ds,'instagram',range(2026,4));
 assert.equal(q1.views.known,90);assert.equal(q1.reachDays,0);assert.equal(q1.follows.value,null);
 assert.equal(q4.views.known,76);assert.equal(q4.reachDays,37);assert.equal(q4.follows.known,73);assert.equal(q4.skipCount,13);assert.equal(q4.watchCount,13);
 assert.equal(summary(ds,'facebook',range(2026,4)).views.known,76);
 assert.equal(summary(ds,'instagram',range(2027,1)).views.value,null);
});
test('month selection filters dates and duplicate reconsultations are not summed',()=>{
 const p=range(2026,4,12),a=summary(ds,'instagram',p),b=summary([...ds,ds[3]],'instagram',p);
 assert.equal(a.views.known,15);assert.equal(a.views.value,b.views.value);assert.ok(a.posts.every(r=>r.date.startsWith('2026-12')));
});
test('demographics are a snapshot, unknown gender retained',()=>{
 const r=demographic(require('../historico/data/metricool-demographics-2026-12.json'));
 assert.equal(r.total,42019);assert.equal(r.gender.find(x=>x[0]==='U')[1],6397);assert.equal(r.ages.find(x=>x[0]==='25-34')[1],15313);
});
test('collabs stay separate and missing is not confirmed zero',()=>{
 const d=require('../historico/data/metricool-collabs-2026-q4.json');
 assert.equal(collabCount([d,d],range(2026,4)),96);assert.equal(collabCount([d],range(2027,1)),null);
});
