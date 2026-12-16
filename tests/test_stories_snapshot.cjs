'use strict';
const {test}=require('node:test'),assert=require('node:assert/strict'),{execFileSync}=require('node:child_process'),path=require('node:path');
const A=require('../historico/interface/app.js');
const root=path.resolve(__dirname,'..');
const snapshots=JSON.parse(execFileSync('python3',['scripts/stories_snapshot.py'],{cwd:root,encoding:'utf8'}));
const historical=require('../historico/data/instagram-stories.json'),manifest=require('../historico/data/manifest.json');
const items=snapshots.map(s=>({ano:s.ano,trimestre:s.trimestre,resumo:s,sincronizado_em:'2026-12-16T19:00:00Z'}));
test('Stories are reconciled by business ID, without changing consolidated data',()=>{
 const bundle={manifest,'instagram-stories':historical};
 const out=A.addStoryObservations(bundle,items);
 assert.equal(out['instagram-stories'].records.length,historical.records.length+snapshots.reduce((n,s)=>n+s.records.length,0));
 assert.deepEqual(out['instagram-stories'].records.slice(0,historical.records.length),historical.records);
 const q=snapshots.find(s=>s.ano===2026&&s.trimestre===4);
 assert.equal(new Set(q.records.map(r=>r.id)).size,q.records.length);
 assert.ok(q.records.some(r=>r.provenance.metricool&&r.provenance.source==='meta_stories'));
 assert.ok(q.records.every(r=>r.provenance.source!=='metricool_stories'||r.metrics.views===null));
 assert.match(A.coverageNote({year:2026,quarter:4,network:'instagram'},out.manifest),/Cobertura parcial/);
 assert.throws(()=>A.addStoryObservations(bundle,[items[0],items[0]]));
});
