'use strict';
const {test}=require('node:test'),assert=require('node:assert/strict'),{execFileSync}=require('node:child_process');
const R=require('../historico/interface/rgi.js');
const data=JSON.parse(execFileSync('python3',['scripts/rgi_snapshot.py'],{cwd:require('node:path').resolve(__dirname,'..'),encoding:'utf8'}));
test('RGI annual totals reconcile with source and preserve missing quarters',()=>{
 const s=data.find(x=>x.ano===2026);R.validate({ano:2026,resumo:s});
 const rows=R.aggregate(s.registros);
 assert.equal(rows.reduce((a,r)=>a+r.total,0),s.registros.reduce((a,r)=>a+r.quantidade,0));
 assert.ok(rows.every(r=>r.q.every(n=>n===null||n>0)));
 const story=rows.find(r=>r.rede==='instagram'&&r.formato==='story');
 assert.equal(story.q[0],693);assert.equal(story.q[1],614);assert.equal(story.q[2],425);
 assert.ok(s.cobertura.some(c=>c.fonte==='meta_stories'&&c.situacao==='observado'));
 assert.ok(s.cobertura.some(c=>c.fonte==='metricool'&&c.situacao==='parcial'));
 assert.equal(R.fields(s).find(x=>x[0]==='G7')[2],'');
 assert.match(R.csv(s),/Registros observados/);
});
test('RGI rejects duplicate and negative count',()=>{
 const s=data[0],row=s.registros[0];
 assert.throws(()=>R.validate({ano:s.ano,resumo:{...s,registros:[row,row]}}));
 assert.throws(()=>R.validate({ano:s.ano,resumo:{...s,registros:[{...row,quantidade:-1}]}}));
});
