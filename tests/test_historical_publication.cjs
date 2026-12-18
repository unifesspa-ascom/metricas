
'use strict';
const {test}=require('node:test'),assert=require('node:assert/strict'),fs=require('node:fs'),path=require('node:path'),vm=require('node:vm');
const root=path.resolve(__dirname,'..');
test('homepage references only existing shared historical assets with Pages-compatible paths',()=>{const html=fs.readFileSync(path.join(root,'index.html'),'utf8');assert.ok(!html.includes('<base'));assert.ok(!html.includes('noindex,nofollow'));assert.match(html,/histórico desde 2025/);for(const match of html.matchAll(/(?:src|href)="([^"]+)"/g)){const url=match[1];if(url==='rgi.html'){assert.ok(fs.existsSync(path.join(root,url)));continue;}if(url.startsWith('#')||['https://fonts.googleapis.com','https://fonts.gstatic.com','https://fonts.googleapis.com/css2?family=Montserrat:wght@400;500;600;700;800&display=swap','https://unifesspa-ascom.github.io/clipping/'].includes(url))continue;assert.ok(!/^(?:https?:|file:)/.test(url));const resolved=new URL(url,'https://unifesspa-ascom.github.io/metricas/');assert.ok(fs.existsSync(path.join(root,resolved.pathname.slice('/metricas/'.length))),url);assert.ok(resolved.pathname.startsWith('/metricas/historico/'));}});
test('published source ends in Q3 2026 and never claims Q4 observations',()=>{const manifest=JSON.parse(fs.readFileSync(path.join(root,'historico/data/manifest.json'),'utf8'));assert.equal(manifest.periods.at(-1),'2026 Q3');assert.ok(!manifest.periods.includes('2026 Q4'));for(const name of ['facebook','instagram-posts','instagram-stories']){const doc=JSON.parse(fs.readFileSync(path.join(root,'historico/data',name+'.json'),'utf8'));assert.ok(doc.records.every(r=>r.date<='2026-09-30'));}});
test('shared script resolves data and PDF logo under the repository subpath without localhost',async()=>{const elements=new Map(),get=id=>{if(!elements.has(id))elements.set(id,{innerHTML:'',textContent:'',value:'',dataset:{},addEventListener(){},focus(){}});return elements.get(id);},requested=[];
class FixedDate extends Date{constructor(...args){super(...(args.length?args:['2026-11-14T12:00:00Z']));}}
const context={module:{exports:{}},document:{currentScript:{src:'https://unifesspa-ascom.github.io/metricas/historico/app.js'},body:{dataset:{}},getElementById:get,querySelectorAll:()=>[]},window:{innerWidth:1280,addEventListener(){}},Date:FixedDate,Intl,URL,setTimeout,clearTimeout,console,fetch:async url=>{requested.push(url);return {ok:true,json:async()=>JSON.parse(fs.readFileSync(path.join(root,'historico/data',new URL(url).pathname.split('/').at(-1)),'utf8'))};}};
vm.runInNewContext(fs.readFileSync(path.join(root,'historico/app.js'),'utf8'),context);await new Promise(resolve=>setImmediate(resolve));assert.equal(requested.length,6);assert.ok(requested.every(url=>url.startsWith('https://unifesspa-ascom.github.io/metricas/historico/data/')));assert.ok(!requested.some(url=>url.includes('/dados/')));assert.equal(context.module.exports.historicalAsset('assets/unifesspa.png'),'https://unifesspa-ascom.github.io/metricas/historico/assets/unifesspa.png');assert.match(get('period-status').innerHTML,/Em andamento/);assert.equal((get('content').innerHTML.match(/class="stat-value">n\/d/g)||[]).length,4);});
test('legacy interface stays at a root-level URL and its regressions target the backup',()=>{const html=fs.readFileSync(path.join(root,'painel-anterior.html'),'utf8'),legacyTest=fs.readFileSync(path.join(root,'tests/test_post_rankings.cjs'),'utf8');assert.match(html,/dados\/posts\.json/);assert.match(html,/dados\/stories\.json/);assert.match(legacyTest,/path\.join\(__dirname, '\.\.', 'painel-anterior\.html'\)/);});

test('approved homepage uses shared published data with isolated interface scripts and no preview dependency',()=>{
 const html=fs.readFileSync(path.join(root,'index.html'),'utf8');
 assert.match(html,/historico\/interface\/app.js/);
 assert.match(html,/data-data-root="..\/data\/"/);
 assert.match(html,/data-assets-root="..\/assets\/"/);
 assert.ok(!html.includes('teste-usabilidade'));
 const base=new URL('historico/interface/app.js','https://unifesspa-ascom.github.io/metricas/');
 assert.equal(new URL('manifest.json',new URL('../data/',base)).href,'https://unifesspa-ascom.github.io/metricas/historico/data/manifest.json');
 assert.equal(new URL('unifesspa.png',new URL('../assets/',base)).href,'https://unifesspa-ascom.github.io/metricas/historico/assets/unifesspa.png');
 assert.ok(fs.existsSync(path.join(root,'historico/index.html')));
});
