const test=require('node:test'),assert=require('node:assert/strict'),fs=require('node:fs'),path=require('node:path');
const ROOT=path.join(__dirname,'..'),read=f=>fs.readFileSync(path.join(ROOT,f),'utf8');
const app=require('../historico/interface/app.js');

test('index.html: barra de filtros com rótulos associados, botão de recolher acessível e cache da E2',()=>{
 const h=read('index.html');
 for(const id of ['year-select','period-type','period-select','month-select','format-select','compare-select'])
  assert.match(h,new RegExp('<label for="'+id+'">[^<]*<select id="'+id+'"'),id);
 assert.match(h,/<button type="button" class="filter-toggle" id="filters-toggle" aria-expanded="true" aria-controls="filters-body">/);
 assert.match(h,/id="filters-reset"/);assert.match(h,/id="filters-selection"[^>]*aria-live="polite"/);
 assert.match(h,/<option value="nenhuma">Sem comparação<\/option><option value="anterior">Trimestre anterior<\/option><option value="ano-anterior">Mesmo trimestre do ano anterior<\/option>/);   // E3 r2: rótulos curtos (adaptados ao tipo de período em tempo de execução)
 assert.ok(h.indexOf('periodos.js')<h.indexOf('interface/app.js'),'periodos.js carrega antes do app.js');
 for(const f of ['filtros.css','periodos.js'])assert.match(h,new RegExp('interface/'+f.replace('.','\\.')+'\\?v=e3-r2'));   // E3 r2: filtros.css e periodos.js foram alterados (rótulos curtos, largura dos campos)
 assert.match(h,/interface\/app\.js\?v=e3-r2/);
});
test('rgi.html continua sem a barra de filtros (fora do escopo da E2)',()=>{
 assert.doesNotMatch(read('rgi.html'),/filter-bar|compare-select/);
});
test('periodos.js é puro: sem DOM, rede ou relógio implícito',()=>{
 const src=read('historico/interface/periodos.js').replace(/\/\*[\s\S]*?\*\//g,'');
 for(const banned of ['document.','window.','fetch(','new Date()','Date.now','localStorage','sessionStorage','XMLHttpRequest'])assert.ok(!src.includes(banned),banned);
});
test('periodState anual: ano civil inteiro, ano em andamento e ano futuro',()=>{
 const manifest={periods:['2025 Q1','2025 Q2','2025 Q3','2025 Q4','2026 Q1']};
 const now=new Date('2026-12-18T15:00:00Z');
 const y25=app.periodState({year:'2025',quarter:'all',periodType:'year'},manifest,now);
 assert.deepEqual([y25.start,y25.end,y25.status,y25.hasSourcePeriod],['2025-01-01','2025-12-31','historical',true]);
 const y26=app.periodState({year:'2026',quarter:'all',periodType:'year'},manifest,now);
 assert.deepEqual([y26.start,y26.end,y26.status],['2026-01-01','2026-12-31','current']);
 const y27=app.periodState({year:'2027',quarter:'all',periodType:'year'},manifest,now);
 assert.deepEqual([y27.status,y27.hasSourcePeriod],['future',false]);
 // trimestral inalterado
 const q=app.periodState({year:'2026',quarter:'1'},manifest,now);assert.deepEqual([q.start,q.end,q.status],['2026-01-01','2026-03-31','historical']);
});
test('o painel não altera dados nem fórmulas: variação nunca altera percentChange legado',()=>{
 assert.equal(app.percentChange({value:100},{value:150},{comparable:true}),50);
 assert.equal(app.percentChange({value:0},{value:5},{comparable:true}),null);
 assert.equal(app.percentChange({value:100,partial:true},{value:150},{comparable:true}),null);
});
