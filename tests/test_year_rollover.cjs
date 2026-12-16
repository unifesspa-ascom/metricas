'use strict';
const {test}=require('node:test'),assert=require('node:assert/strict');
const a=require('../historico/interface/app.js');
test('virada civil de 2026 para 2027 abre Q1 e mantém Q4',()=>{
 const manifest={periods:['2026 Q3','2026 Q4']};
 const before=new Date('2027-01-01T02:59:59Z'),after=new Date('2027-01-01T03:00:00Z');
 assert.deepEqual(a.initialPeriod(before),{year:'2026',quarter:'4'});
 assert.deepEqual(a.initialPeriod(after),{year:'2027',quarter:'1'});
 assert.deepEqual(a.navigationPeriods(manifest,after),['2026 Q3','2026 Q4','2027 Q1']);
 assert.equal(a.periodState({year:'2027',quarter:'1'},manifest,after).hasSourcePeriod,false);
});
