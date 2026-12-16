const {test}=require('node:test'),assert=require('node:assert/strict');
const A=require('../historico/interface/app.js'),E=require('../historico/interface/exports.js'),F=require('../historico/interface/features.js'),R=require('../historico/interface/rgi.js');
const row=(id,metrics)=>({id,date:'2026-12-01',year:2026,quarter:4,network:'instagram',group:'instagram-posts',format:'image',title:'Test',metrics});
test('missing entire metric remains a blank export column, confirmed zero stays numeric',()=>{
 const rows=[row('1',{views:0}),row('2',{})];
 const cols=E.columns(rows).map(([k])=>k);
 assert.ok(cols.includes('shares'));
 assert.equal(E.cell(rows[0],'views'),0);
 assert.equal(E.cell(rows[1],'views'),null);
 assert.equal(E.cell(rows[1],'shares'),null);
 assert.deepEqual(A.metricSum(rows,'views'),{value:0,known:1,total:2,partial:true});
 assert.equal(A.reportMetric([],'count').value,null);
});
test('summary CSV explicitly identifies partial sums and unavailable metrics',()=>{
 const rows=[row('1',{views:0}),row('2',{})];
 const csv=A.summaryCSV([{period:'2026 Q4',group:'instagram-posts',metrics:{views:0,likes:null},coverage:{views:A.metricSum(rows,'views'),likes:A.metricSum(rows,'likes')}}]);
 assert.match(csv,/"views_com_valor";"views_registros";"views_situacao"/);
 assert.match(csv,/"1";"2";"parcial"/);
 assert.match(csv,/"0";"2";"indisponível"/);
});
test('narrative and RGI do not turn absent network or content into 0',()=>{
 const data={facebook:{records:[]},'instagram-posts':{records:[row('a',{views:0})]},'instagram-stories':{records:[]}};
 const text=F.suggestedAnalysis(data,{network:'both',year:2026,quarter:4,periodType:'quarter'},A);
 assert.match(text,/stories: n\/d/);assert.match(text,/feed: 0/);
 const s={ano:2026,registros:[{rede:'instagram',quantidade:1}],metodologia:'teste'};
 const scope=R.fields(s).find(r=>r[0]==='M7')[2];
 assert.match(scope,/Facebook: n\/d/);
});
