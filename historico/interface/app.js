(function(root,factory){const api=factory();if(typeof module==='object'&&module.exports)module.exports=api;else root.HistoricalDashboard=api;if(typeof document!=='undefined'&&!document.currentScript?.hasAttribute('data-library'))api.mount();})(typeof globalThis!=='undefined'?globalThis:this,function(){
'use strict';
const SCRIPT=typeof document!=='undefined'?document.currentScript:null;
const HISTORICAL_BASE=SCRIPT?.src?new URL('.',SCRIPT.src).href:null;
const historicalAsset=path=>{if(!HISTORICAL_BASE)return path;const key=path.startsWith('data/')?'dataRoot':path.startsWith('assets/')?'assetsRoot':null,custom=key?SCRIPT.dataset?.[key]:null;return custom?new URL(path.split('/').slice(1).join('/'),new URL(custom,HISTORICAL_BASE)).href:new URL(path,HISTORICAL_BASE).href;};
const FEATURES=typeof require==='function'?require('./features.js'):globalThis.HistoricalFeatures;
const EXPORTS=typeof require==='function'?require('./exports.js'):globalThis.HistoricalExports;
const PERIODOS=typeof require==='function'?require('./periodos.js'):globalThis.PERIODOS;
const VG=typeof require==='function'?require('./visao-geral.js'):globalThis.VISAO_GERAL;
const GROUPS={facebook:{name:'Facebook',short:'Facebook',color:'#4975bd',network:'facebook'},'instagram-posts':{name:'Instagram · posts e reels',short:'Posts do Instagram',color:'#126c4b',network:'instagram'},'instagram-stories':{name:'Instagram · stories',short:'Stories do Instagram',color:'#a17abb',network:'instagram'}};
const FORMAT={image:'Imagem',reel:'Reel',carousel:'Carrossel',video:'Vídeo',album:'Álbum',link:'Link',text:'Texto',story:'Story',unknown:'Não informado'};
// Cálculos por formato compartilhados (painel de cada rede e Análise estratégica): mesmo rótulo, mesma contagem e mesma ordem.
// Não somam formatos entre si; ausência é n/d, nunca zero.
function formatLabel(code){return FORMAT[code]||'Sem classificação';}
function contarRotulos(rotulos){const g=new Map();for(const r of rotulos)g.set(r,(g.get(r)||0)+1);return [...g].sort((a,b)=>b[1]-a[1]||String(a[0]).localeCompare(String(b[0]),'pt-BR'));}
function resumoPorFormato(rows){
 const por=new Map();for(const r of rows){const k=r.format||'unknown';if(!por.has(k))por.set(k,[]);por.get(k).push(r);}
 return [...por].map(([format,list])=>({format,label:formatLabel(format),count:list.length,views:metricSum(list,'views'),interactions:metricSum(list,'interactions')})).sort((a,b)=>b.count-a.count||a.label.localeCompare(b.label,'pt-BR'));
}
const COLORS=['#176d4b','#80ad8a','#d0e3d2','#9c81b3','#6786b4'];
const MONTHS=['jan','fev','mar','abr','mai','jun','jul','ago','set','out','nov','dez'];
const TITLES={overview:['A comunicação, em perspectiva.','Uma leitura da presença digital da Unifesspa e das histórias que compartilhamos.'],instagram:['Instagram, em detalhe.','Conteúdos, formatos e resultados registrados na base histórica.'],facebook:['Facebook, em detalhe.','A trajetória da comunicação institucional na rede.'],comparison:['Uma história em evolução.','Compare a mesma métrica, na mesma rede e em períodos equivalentes.'],reports:['Dados que contam a nossa história.','Relatórios do recorte selecionado, com fonte, cobertura e critérios de leitura.']};
const PATHS={grid:'M3 3h6v6H3zM15 3h6v6h-6zM3 15h6v6H3zM15 15h6v6h-6z',camera:'M8 4h8l2 3h3v13H3V7h3zM8 13a4 4 0 108 0 4 4 0 00-8 0',facebook:'M14 22V12h4l1-4h-5V6c0-2 1-2 4-2V1h-3c-4 0-5 2-5 5v2H7v4h3v10',chart:'M3 20h19M5 16V9M11 16V4M17 16v-6M3 4l5 1 5-3',report:'M5 2h10l4 4v16H5zM14 2v5h5M8 12h8M8 16h8',views:'M2 12s4-7 10-7 10 7 10 7-4 7-10 7S2 12 2 12zM9 12a3 3 0 106 0 3 3 0 00-6 0',reel:'M3 5h18v16H3zM3 9h18M7 5l3 4M13 5l3 4M10 12l5 3-5 3z',image:'M3 3h18v18H3zM4 17l5-6 4 4 3-4 5 6M15 7h.01',carousel:'M6 3h15v15H6zM3 7v14h14M8 14l4-5 7 6',check:'M4 12l5 5L20 5',heart:'M12 21S2 15 2 8c0-6 8-7 10-1 2-6 10-5 10 1 0 7-10 13-10 13z',saved:'M6 3h12v19l-6-4-6 4z',reply:'M3 4h18v13H9l-6 5z'};
const icon=(name)=>'<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="'+(PATHS[name]||PATHS.grid)+'"/></svg>';
const esc=value=>String(value??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const valid=value=>Number.isSafeInteger(value)&&value>=0;
const fmt=value=>valid(value)?value.toLocaleString('pt-BR'):'n/d';
const short=value=>value>=1e6?(value/1e6).toLocaleString('pt-BR',{maximumFractionDigits:1})+' mi':value>=1000?(value/1000).toLocaleString('pt-BR',{maximumFractionDigits:0})+' mil':fmt(value);
const dateBR=value=>/^\d{4}-\d{2}-\d{2}$/.test(value||'')?value.split('-').reverse().join('/'):'n/d';
function safeURL(value){try{const u=new URL(value);return u.protocol==='https:'&&['facebook.com','www.facebook.com','m.facebook.com','fb.watch','instagram.com','www.instagram.com'].includes(u.hostname)&&!u.username&&!u.password&&![...u.searchParams.keys()].some(k=>['access_token','token','password','secret'].includes(k.toLowerCase()))?value:null;}catch(_){return null;}}
function selectRecords(records,state){return records.filter(r=>(state.year==='all'||r.year===Number(state.year))&&(state.quarter==='all'||r.quarter===Number(state.quarter))&&(!state.month||Number(r.date.slice(5,7))===Number(state.month))&&(state.network==='all'||r.network===state.network));}
function metricSum(records,metric){if(metric==='count')return {value:records.length,known:records.length,total:records.length,partial:false};let sum=0,known=0;for(const r of records){const n=metricValue(r,metric);if(valid(n)){sum+=n;known++;}}return {value:known&&Number.isSafeInteger(sum)?sum:null,known,total:records.length,partial:known<records.length};}
function ranking(records,metric,limit=5,query=''){const needle=query.toLocaleLowerCase('pt-BR');const all=records.filter(r=>!needle||(r.title+' '+r.source_format).toLocaleLowerCase('pt-BR').includes(needle));const eligible=all.filter(r=>valid(metricValue(r,metric)));return {total:all.length,eligible:eligible.length,rows:eligible.slice().sort((a,b)=>metricValue(b,metric)-metricValue(a,metric)||b.date.localeCompare(a.date)||a.id.localeCompare(b.id)).slice(0,limit)};}
function monthly(records,metric){const map=new Map();for(const r of records){const key=r.date.slice(0,7);if(!map.has(key))map.set(key,[]);map.get(key).push(r);}return [...map].sort(([a],[b])=>a.localeCompare(b)).map(([month,rows])=>({month,...metricSum(rows,metric),count:rows.length}));}
function distribution(records){const map=new Map();for(const r of records)map.set(r.format,(map.get(r.format)||0)+1);return [...map].sort((a,b)=>b[1]-a[1]).map(([format,count])=>({format,count}));}
function commonQuarters(periods,quarter='all'){const byYear=new Map();for(const p of periods){const [y,q]=p.split(' Q');if(!byYear.has(Number(y)))byYear.set(Number(y),new Set());byYear.get(Number(y)).add(Number(q));}const years=[...byYear.keys()].sort();const qs=quarter==='all'?[1,2,3,4].filter(q=>years.every(y=>byYear.get(y).has(q))):[Number(quarter)];return {years:years.filter(y=>qs.every(q=>byYear.get(y).has(q))),quarters:qs};}
function comparison(records,periods,quarter,metric){const {years,quarters}=commonQuarters(periods,quarter);return {quarters,rows:years.map(year=>({year,...metricSum(records.filter(r=>r.year===year&&quarters.includes(r.quarter)),metric)}))};}
function csvCell(value){let s=value==null?'':String(value);if(/^[=+@-]/.test(s))s="'"+s;return '"'+s.replace(/"/g,'""')+'"';}
function summaryCSV(rows,source={}){const columns=['count','views','likes','reactions','reach'],headers=['periodo','grupo','registros','visualizacoes_informadas','curtidas','reacoes','soma_alcances_individuais','arquivo_fonte','sha256_fonte',...columns.flatMap(k=>[k+'_com_valor',k+'_registros',k+'_situacao']),'nota_alcance'];return '\ufeff'+headers.map(csvCell).join(';')+'\r\n'+rows.map(r=>[r.period,r.group,...columns.map(k=>r.metrics[k]),source.file,source.sha256,...columns.flatMap(k=>{const c=r.coverage?.[k];return c?[c.known,c.total,c.value===null?'indisponível':c.partial?'parcial':'observado']:['','',''];}),REACH_NOTE].map(csvCell).join(';')).join('\r\n');}
function validationNotes(report){const shared=report.issues.filter(i=>i.category==='shared_link_distinct_ids').length;const other=report.issues.length-shared;return [shared?shared+' ocorrência de link associado a IDs distintos. Os registros foram preservados, sem deduplicação automática por URL.':'',other?other+' outras ocorrências estão detalhadas no relatório de validação.':''].filter(Boolean).join(' ');}
function validationBadge(v){const ok=v.checks>0&&v.matched===v.checks&&v.divergences===0&&v.unavailable===0;return '<span class="verified'+(ok?'':' needs-review')+'"><i></i> '+(ok?'Totais conferidos na planilha':'Conferências com pendências')+'</span>';}
function validateBundle(bundle,groups=Object.keys(GROUPS)){if(bundle.manifest?.schema_version!==1||bundle.manifest.source?.kind!=='official_consolidated_workbook'||!Array.isArray(bundle.summary?.periods)||bundle.summary.source_sha256!==bundle.manifest.source.sha256||bundle.validation?.source_sha256!==bundle.manifest.source.sha256)throw Error('Contrato histórico incompatível.');for(const group of groups){const doc=bundle[group];if(doc?.schema_version!==1||doc.source_sha256!==bundle.manifest.source.sha256||!Array.isArray(doc.records))throw Error('Documento histórico incompatível: '+GROUPS[group].short);const seen=new Set();for(const r of doc.records){if(typeof r.id!=='string'||seen.has(r.id)||r.group!==group||!/^\d{4}-\d{2}-\d{2}$/.test(r.date)||typeof r.metrics!=='object')throw Error('Registro histórico inválido.');seen.add(r.id);}}return bundle;}

function addMetricoolQuarter(bundle,snapshot){
 const start=typeof snapshot.start==='string'?snapshot.start.match(/^(\d{4})-(01|04|07|10)-01$/):null;
 if(!start||snapshot.schema_version!==1||snapshot.source!=='Metricool'||!/^\d{4}-\d{2}-\d{2}$/.test(snapshot.end||'')||!/^\d{4}-\d{2}-\d{2}$/.test(snapshot.collected_on||''))throw Error('Carga do Metricool inválida.');
 const year=Number(start[1]),quarter=Math.ceil(Number(start[2])/3),key=year+' Q'+quarter,quarterEnd=new Date(Date.UTC(year,quarter*3,0)).toISOString().slice(0,10);
 if((bundle.manifest.historicalPeriods??bundle.manifest.periods).includes(key)||snapshot.end<snapshot.start||snapshot.end>quarterEnd||snapshot.end>snapshot.collected_on)throw Error('Período do Metricool inválido.');
 const documents={};
 for(const group of ['facebook','instagram-posts']){
  const records=snapshot.records[group],historical=bundle[group],seen=new Set(historical.records.map(r=>r.id));
  if(!Array.isArray(records))throw Error('Grupo do Metricool ausente.');
  for(const row of records){
   if(row.group!==group||row.network!==GROUPS[group].network||row.year!==year||row.quarter!==quarter||typeof row.id!=='string'||!row.id||seen.has(row.id)||!/^\d{4}-\d{2}-\d{2}$/.test(row.date)||row.date<snapshot.start||row.date>snapshot.end||(row.title!=null&&typeof row.title!=='string')||!row.metrics)throw Error('Publicação do Metricool inválida.');
   seen.add(row.id);
  }
  documents[group]={...historical,records:[...historical.records,...records.map(row=>({...row,title:row.title??''}))]};
 }
 const source={collectedOn:snapshot.collected_on,end:snapshot.end};
 return {...bundle,...documents,manifest:{...bundle.manifest,periods:[...new Set([...bundle.manifest.periods,key])],historicalPeriods:bundle.manifest.historicalPeriods??bundle.manifest.periods,metricoolQuarters:{...bundle.manifest.metricoolQuarters,[key]:source},...(key==='2026 Q4'?{metricoolQuarter:source}:{})}};
}
// One inventory per network and quarter. Instagram IDs differ across providers;
 // do not union the lists or try to deduplicate by caption or URL.
function addMetaFeedFallback(bundle,collector,group){
 if(!['facebook','instagram-posts'].includes(group)||!collector||!/^\d{4}-\d{2}-\d{2}$/.test(collector.atualizado||''))throw Error('Inventário Meta incompatível.');
 const network=GROUPS[group].network,source=collector[network],doc=bundle[group];
 if(!Array.isArray(source)||!Array.isArray(doc?.records))throw Error('Inventário Meta indisponível.');
 const fileDate=collector.atualizado,consolidated=bundle.manifest.historicalPeriods??bundle.manifest.periods;
 const calendarDate=d=>typeof d==='string'&&/^\d{4}-\d{2}-\d{2}$/.test(d)&&Number.isFinite(+new Date(d+'T00:00:00Z'))&&new Date(d+'T00:00:00Z').toISOString().slice(0,10)===d;
 if(!calendarDate(fileDate))throw Error('Data da coleta inválida.');
 const seen=new Set(),existingIds=new Set(doc.records.map(r=>r.id)),occupied=new Set(doc.records.filter(r=>r.format!=='story').map(r=>r.year+' Q'+r.quarter));
 const rows=[],quarters={...bundle.manifest.metaFeedQuarters};
 const formats=network==='facebook'?{PHOTO:'image',IMAGE:'image',ALBUM:'album',VIDEO:'video',REEL:'reel',LINK:'link',STATUS:'text',TEXT:'text'}:{IMAGE:'image',CAROUSEL_ALBUM:'carousel',VIDEO:'video',REEL:'reel'};
 const fields=network==='facebook'?{views:'views',viewers:'viewers',reac:'reactions',comp:'shares',com:'comments'}:{views:'views',alc:'reach',curt:'likes',com:'comments',salv:'saved',comp:'shares'};
 for(const r of source){
  if(!r||typeof r.id!=='string'||!(network==='facebook'?/^\d+_\d+$/:/^\d+$/).test(r.id)||!calendarDate(r.data)||r.data>fileDate||seen.has(r.id))throw Error('Registro Meta incompatível.');
  seen.add(r.id);
  if(r.data<'2026-10-01'||String(r.tipo||'').toUpperCase()==='STORY')continue;
  const year=Number(r.data.slice(0,4)),quarter=Math.ceil(Number(r.data.slice(5,7))/3),key=year+' Q'+quarter;
  if(consolidated.includes(key)||occupied.has(key)||existingIds.has(r.id))continue;
  const metrics={},metric_sources={};
  for(const [k,name] of Object.entries(fields))if(valid(r[k])){metrics[name]=r[k];metric_sources[name]='Meta Graph API · arquivo atualizado em '+dateBR(fileDate);}
  if(valid(metrics.views)&&valid(metrics.viewers)&&metrics.viewers>metrics.views){delete metrics.viewers;delete metric_sources.viewers;}
  const kind=typeof r.tipo==='string'?r.tipo.toUpperCase():'';
  rows.push({id:r.id,date:r.data,year,quarter,group,network,format:Object.hasOwn(formats,kind)?formats[kind]:'unknown',source_format:kind||'',title:typeof r.txt==='string'?r.txt:'',url:safeURL(r.url),metrics,metric_sources,inventory_source:'Meta Graph API'});
  const k=key+' '+network,previous=quarters[k],q=previous?{...previous}:{count:0,first:r.data,last:r.data,fileUpdatedOn:fileDate};
  q.count++;q.first=q.first<r.data?q.first:r.data;q.last=q.last>r.data?q.last:r.data;quarters[k]=q;
 }
 return {...bundle,[group]:{...doc,records:[...doc.records,...rows]},manifest:{...bundle.manifest,historicalPeriods:consolidated,periods:[...new Set([...bundle.manifest.periods,...rows.map(r=>r.year+' Q'+r.quarter)])],metaFeedQuarters:quarters}};
}
// The public collector file is a retained inventory, not proof of full
// quarter coverage. Match only already validated feed records, never add
// posts or rewrite the consolidated archive. Unknown counters stay absent.
function addFacebookMetaViews(bundle,collector){
 if(!collector||!/^\d{4}-\d{2}-\d{2}$/.test(collector.atualizado||'')||!Array.isArray(collector.facebook))throw Error('Coleta Meta inválida.');
 const date=collector.atualizado,consolidated=bundle.manifest.historicalPeriods??bundle.manifest.periods,byId=new Map();
 for(const r of collector.facebook){
  if(!r||typeof r.id!=='string'||!/^\d+_\d+$/.test(r.id)||!/^\d{4}-\d{2}-\d{2}$/.test(r.data||'')||r.data>date||byId.has(r.id))throw Error('Inventário Meta inválido.');
  byId.set(r.id,r);
 }
 const quarters={};
 const records=bundle.facebook.records.map(r=>{
  const key=r.year+' Q'+r.quarter;
  if(r.network!=='facebook'||r.group!=='facebook'||r.format==='story'||consolidated.includes(key)||!bundle.manifest.metricoolQuarters?.[key])return r;
  const source=byId.get(r.id);
  if(!source||source.data!==r.date)return r;
  if(valid(source.views)&&valid(source.viewers)&&source.viewers>source.views)return r;
  const metrics={...r.metrics},metric_sources={...r.metric_sources};
  let changed=false;
  for(const k of ['views','viewers']){
   if(valid(metrics[k])||!valid(source[k]))continue;
   metrics[k]=source[k];metric_sources[k]='Meta Graph API · arquivo atualizado em '+dateBR(date);
   const q=quarters[key]??(quarters[key]={views:0,viewers:0,fileUpdatedOn:date});
   q[k]++;changed=true;
  }
  return changed?{...r,metrics,metric_sources}:r;
 });
 return {...bundle,facebook:{...bundle.facebook,records},manifest:{...bundle.manifest,facebookMetaViewQuarters:quarters}};
}
// O período do suplemento vem do próprio arquivo: início no primeiro dia de um trimestre,
// fim dentro do mesmo trimestre e coleta não anterior ao fim. Sem datas fixas no código.
function supplementPeriod(snapshot){
 const m=typeof snapshot?.start==='string'?snapshot.start.match(/^(\d{4})-(01|04|07|10)-01$/):null;
 if(!m||!/^\d{4}-\d{2}-\d{2}$/.test(snapshot.end||'')||!/^\d{4}-\d{2}-\d{2}$/.test(snapshot.collected_on||''))return null;
 const year=Number(m[1]),quarter=Math.ceil(Number(m[2])/3),quarterEnd=new Date(Date.UTC(year,quarter*3,0)).toISOString().slice(0,10);
 if(snapshot.end<snapshot.start||snapshot.end>quarterEnd||snapshot.collected_on<snapshot.end)return null;
 return {year,quarter,key:year+' Q'+quarter};
}
// Supplemental, lifetime post counters. Exact ID AND date match only; never
// insert inventory, change historical quarters, or replace confirmed metrics.
function addFacebookViewsSupplement(bundle,snapshot){
 if(snapshot?.schema_version!==1||snapshot.source!=='Supermetrics Facebook Insights'||!supplementPeriod(snapshot)||snapshot.metric_ids?.views!=='post_media_views'||snapshot.metric_ids?.viewers!=='post_total_media_views_unique'||!Array.isArray(snapshot.records))throw Error('Suplemento de visualizações inválido.');
 const period=supplementPeriod(snapshot),key=period.key,consolidated=bundle.manifest.historicalPeriods??bundle.manifest.periods;
 if(consolidated.includes(key)||!bundle.manifest.metricoolQuarters?.[key])return bundle;
 const byId=new Map();
 for(const r of snapshot.records){
  if(typeof r.id!=='string'||!/^\d+_\d+$/.test(r.id)||byId.has(r.id)||!/^\d{4}-\d{2}-\d{2}$/.test(r.date)||r.date<snapshot.start||r.date>snapshot.end||!valid(r.views)||!valid(r.viewers)||r.viewers>r.views)throw Error('Registro de visualizações inválido.');
  byId.set(r.id,r);
 }
 let views=0,viewers=0;
 const records=bundle.facebook.records.map(r=>{
  if(r.year!==period.year||r.quarter!==period.quarter||r.network!=='facebook'||r.format==='story')return r;
  const match=byId.get(r.id);
  if(!match||match.date!==r.date)return r;
  const metrics={...r.metrics},metric_sources={...r.metric_sources};
  for(const k of ['views','viewers'])if(!valid(metrics[k])){metrics[k]=match[k];metric_sources[k]='Supermetrics Facebook Insights · '+dateBR(snapshot.collected_on);if(k==='views')views++;else viewers++;}
  return {...r,metrics,metric_sources};
 });
 return {...bundle,facebook:{...bundle.facebook,records},manifest:{...bundle.manifest,facebookViewsSupplement:{key,views,viewers,collectedOn:snapshot.collected_on,end:snapshot.end}}};
}
function quarterSource(state,manifest){
 return manifest.metricoolQuarters?.[Number(state.year)+' Q'+Number(state.quarter)]??(Number(state.year)===2026&&Number(state.quarter)===4?manifest.metricoolQuarter:null);
}
function storySource(state,manifest){return manifest.storyQuarters?.[Number(state.year)+' Q'+Number(state.quarter)];}
function addStoryObservations(bundle,snapshots){
 const historical=bundle['instagram-stories'],seen=new Set(historical.records.map(r=>r.id)),records=[],quarters={};
 const consolidated=bundle.manifest.historicalPeriods??bundle.manifest.periods;
 for(const item of snapshots){
  const s=item.resumo;
  if(s?.schema_version!==1||s.ano!==item.ano||s.trimestre!==item.trimestre||!Array.isArray(s.records)||!Number.isInteger(s.ano)||![1,2,3,4].includes(s.trimestre))throw Error('Resumo de stories inválido.');
  const key=s.ano+' Q'+s.trimestre;
  if(consolidated.includes(key))continue;
  if(quarters[key])throw Error('Trimestre de stories repetido.');
  for(const row of s.records){
   if(row.group!=='instagram-stories'||row.network!=='instagram'||row.format!=='story'||row.year!==s.ano||row.quarter!==s.trimestre||typeof row.id!=='string'||!/^\d+$/.test(row.id)||seen.has(row.id)||!/^\d{4}-\d{2}-\d{2}$/.test(row.date)||Number(row.date.slice(0,4))!==s.ano||Math.ceil(Number(row.date.slice(5,7))/3)!==s.trimestre||!row.metrics||Object.values(row.metrics).some(v=>v!==null&&!valid(v)))throw Error('Story inválido.');
   seen.add(row.id);records.push(row);
  }
  quarters[key]={count:s.records.length,meta:s.meta_coleta,metricool:s.metricool_coleta,synced:item.sincronizado_em,first:s.records.map(r=>r.date).sort()[0],last:s.records.map(r=>r.date).sort().at(-1)};
 }
 return {...bundle,'instagram-stories':{...historical,records:[...historical.records,...records]},manifest:{...bundle.manifest,historicalPeriods:consolidated,periods:[...new Set([...bundle.manifest.periods,...Object.keys(quarters)])],storyQuarters:quarters}};
}
function metricoolNote(source){
 return 'Fonte Metricool · Dados parciais · Consulta de '+dateBR(source.collectedOn)+'. Cobertura de publicações e reels até '+dateBR(source.end)+'.';
}
function addFacebookStoryObservations(bundle,snapshots){
 const consolidated=bundle.manifest.historicalPeriods??bundle.manifest.periods;
 const historic=bundle.facebook,seen=new Set(historic.records.map(r=>r.id)),records=[],quarters={};
 for(const item of snapshots){
  const s=item.resumo;
  if(s?.schema_version!==1||s.ano!==item.ano||s.trimestre!==item.trimestre||!Array.isArray(s.records)||!Number.isInteger(s.ano)||![1,2,3,4].includes(s.trimestre))throw Error('Resumo Facebook stories inválido.');
  const key=s.ano+' Q'+s.trimestre;
  if(consolidated.includes(key))continue;
  if(quarters[key])throw Error('Trimestre de stories repetido.');
  for(const row of s.records){
   if(row.group!=='facebook'||row.network!=='facebook'||row.format!=='story'||row.year!==s.ano||row.quarter!==s.trimestre||!/^fb-story-\d{14}-(photo|video|unknown)-[1-9]\d*$/.test(row.id)||seen.has(row.id)||!/^\d{4}-\d{2}-\d{2}$/.test(row.date)||Number(row.date.slice(0,4))!==s.ano||Math.ceil(Number(row.date.slice(5,7))/3)!==s.trimestre||!row.metrics||Object.values(row.metrics).some(v=>v!==null)||row.provenance?.source!=='metricool_facebook_stories')throw Error('Story Facebook inválido.');
   seen.add(row.id);records.push(row);
  }
  quarters[key]={count:s.records.length,collected:s.metricool_coleta,synced:item.sincronizado_em,first:s.records.map(r=>r.date).sort()[0],last:s.records.map(r=>r.date).sort().at(-1)};
 }
 return {...bundle,facebook:{...historic,records:[...historic.records,...records]},manifest:{...bundle.manifest,historicalPeriods:consolidated,periods:[...new Set([...bundle.manifest.periods,...Object.keys(quarters)])],facebookStoryQuarters:quarters}};
}
function facebookStorySource(state,manifest){return manifest.facebookStoryQuarters?.[Number(state.year)+' Q'+Number(state.quarter)];}
function coverageNote(state,manifest){
 if(state.periodType==='year')return '';
 const feed=quarterSource(state,manifest),story=storySource(state,manifest);
 const key=Number(state.year)+' Q'+Number(state.quarter),selected=state.network==='both'?['facebook','instagram']:[state.network],fallbacks=selected.map(n=>[n,manifest.metaFeedQuarters?.[key+' '+n]]).filter(([,f])=>f);
 const notes=feed&&fallbacks.length<selected.length?[metricoolNote(feed)]:[];
 for(const [n,f] of fallbacks)notes.push((n==='facebook'?'Facebook':'Instagram')+' · inventário alternativo Meta Graph API: '+fmt(f.count)+' publicações de '+dateBR(f.first)+' a '+dateBR(f.last)+'. Arquivo atualizado em '+dateBR(f.fileUpdatedOn)+'; cobertura parcial, formatos e métricas não confirmados permanecem indisponíveis.');
 if(state.network==='facebook'||state.network==='both'){
  const direct=manifest.facebookMetaViewQuarters?.[Number(state.year)+' Q'+Number(state.quarter)];
  if(direct&&(direct.views||direct.viewers))notes.push('Complemento direto da Meta Graph API: '+fmt(direct.views)+' publicações com visualizações e '+fmt(direct.viewers)+' com visualizadores únicos no trimestre. Arquivo atualizado em '+dateBR(direct.fileUpdatedOn)+'. Contadores acumulados por publicação; não equivalem a audiência única do período.');
  const supplemental=manifest.facebookViewsSupplement;
  if(supplemental?.key===Number(state.year)+' Q'+Number(state.quarter)&&(supplemental.views||supplemental.viewers))notes.push('Visualizações e visualizadores únicos por publicação: complemento Supermetrics (Meta), coletado em '+dateBR(supplemental.collectedOn)+', para posts publicados até '+dateBR(supplemental.end)+'. Contadores acumulados; visualizadores únicos de posts diferentes podem se repetir.');
  const fb=facebookStorySource(state,manifest);
  if(fb)notes.push('Stories do Facebook · Metricool · '+fmt(fb.count)+' registros observados no trimestre, de '+dateBR(fb.first)+' a '+dateBR(fb.last)+'. Sem ID original, alcance, visualizações ou interações; republicações podem não estar disponíveis. Sincronização: '+dateBR(fb.synced?.slice(0,10))+'.');
  else if(feed||fallbacks.length||manifest.facebookStoryLoadFailed)notes.push('Stories do Facebook indisponíveis neste recorte; lacunas não representam zero.');
 }

 if(state.network==='instagram'||state.network==='both'){
  if(story)notes.push('Stories do Instagram · Meta e Metricool, sem duplicidades por ID · '+fmt(story.count)+' registros observados no trimestre, de '+dateBR(story.first)+' a '+dateBR(story.last)+'. Cobertura parcial; lacunas não representam zero. Sincronização: '+dateBR(story.synced?.slice(0,10))+'.');
  else if(feed||fallbacks.length||manifest.storyLoadFailed)notes.push('Stories adicionais indisponíveis neste recorte; nenhuma ausência foi tratada como zero.');
 }

 return notes.join(' ');
}
function civilToday(now=new Date()){const parts=new Intl.DateTimeFormat('en-CA',{timeZone:'America/Sao_Paulo',year:'numeric',month:'2-digit',day:'2-digit'}).formatToParts(now);return ['year','month','day'].map(k=>parts.find(p=>p.type===k).value).join('-');}
function navigationPeriods(manifest,now=new Date()){const today=civilToday(now),current=today.slice(0,4)+' Q'+Math.ceil(Number(today.slice(5,7))/3);return [...new Set([...manifest.periods,current])].filter(FEATURES.inScope).sort();}
function periodState(state,manifest,now=new Date()){const today=civilToday(now);if(state.periodType==='year'||state.quarter==='all'){const y=Number(state.year),start=y+'-01-01',end=y+'-12-31';return {start,end,today,status:today<start?'future':today>end?'historical':'current',hasSourcePeriod:manifest.periods.some(p=>p.startsWith(y+' Q')),lastCollectionAt:null};}const year=Number(state.year),quarter=Number(state.quarter),start=new Date(Date.UTC(year,(quarter-1)*3,1)).toISOString().slice(0,10),end=new Date(Date.UTC(year,quarter*3,0)).toISOString().slice(0,10);return {start,end,today,status:today<start?'future':today>end?'historical':'current',hasSourcePeriod:manifest.periods.includes(year+' Q'+quarter),lastCollectionAt:null};}
function yearSelection(state,year,periods){const qs=periods.filter(p=>p.startsWith(year+' Q')).map(p=>p.split(' Q')[1]);return {...state,year:String(year),quarter:qs.includes(state.quarter)?state.quarter:qs.at(-1)};}
const NETWORK_OPTIONS=[['facebook','Facebook'],['instagram','Instagram'],['all','Consolidado']];
function networkTabsHTML(network){return NETWORK_OPTIONS.filter(([key])=>key!=='all').map(([key,name])=>'<button class="tab nav-item" id="tab-'+key+'" data-p="'+key+'" role="tab" aria-controls="content" aria-selected="'+(network===key)+'" tabindex="'+(network===key?'0':'-1')+'">'+(globalThis.NAVEGACAO?NAVEGACAO.iconeRede(key):'')+'<span>'+name+'</span></button>').join('');}
function initialPeriod(now=new Date()){const today=civilToday(now);return {year:today.slice(0,4),quarter:String(Math.ceil(Number(today.slice(5,7))/3))};}
function periodOptions(manifest,year,now=new Date()){return navigationPeriods(manifest,now).filter(p=>p.startsWith(year+' Q')).map(p=>Number(p.split(' Q')[1])).sort((a,b)=>b-a);}
function periodStatusHTML(p){return '<div><strong class="period-badge">'+({current:'Em andamento · Dados parciais',historical:'Histórico',future:'Período futuro'}[p.status])+'</strong><span>'+dateBR(p.start)+' — '+dateBR(p.end)+'</span><span>Última coleta: '+(p.lastCollectionAt?dateBR(p.lastCollectionAt):'n/d')+'</span></div>'+(p.status==='current'?'<p>Os indicadores ainda podem mudar.'+(!p.hasSourcePeriod?' Ainda não há dados deste período.':'')+'</p>':!p.hasSourcePeriod?'<p>Dados indisponíveis neste período.</p>':'')+'<details><summary>Sobre este recorte</summary><p>Períodos encerrados podem conter lacunas. n/d indica informação indisponível.</p></details>';}
function individualMetricsHTML(r){const keys=['views','viewers','reach','impressions','likes','reactions','comments','shares','saved','replies','navigation','profile_visits','follows','interactions'].filter(k=>k==='interactions'||Object.hasOwn(r.metrics,k));const names={views:'Visualizações',viewers:'Visualizadores únicos desta publicação',reach:'Alcance da postagem (individual; não somar entre publicações)',impressions:'Impressões',likes:'Curtidas',reactions:'Reações',comments:'Comentários',shares:'Compartilhamentos',saved:'Salvamentos',replies:'Respostas',navigation:'Navegação',profile_visits:'Visitas ao perfil',follows:'Seguimentos atribuídos',interactions:'Interações'};return '<details class="post-metrics"><summary>Ver métricas</summary><dl>'+keys.map(k=>'<div><dt>'+names[k]+'</dt><dd>'+fmt(metricValue(r,k))+'</dd></div>').join('')+'</dl></details>';}
function uniqueRecords(rows){const seen=new Set();return rows.filter(r=>{if(typeof r.id!=='string'||seen.has(r.id))return false;seen.add(r.id);return true;});}
function isCollab(r){return r.collab===true||r.is_collab===true||(Array.isArray(r.collaborators)&&r.collaborators.length>0);}
function filterContent(rows,{scope='all',format='all',collab=false}={}){return uniqueRecords(rows).filter(r=>(scope==='all'||(scope==='stories'?r.group==='instagram-stories':r.group!=='instagram-stories'))&&(format==='all'||r.format===format)&&(!collab||isCollab(r)));}
function metricValue(r,metric){if(metric!=='interactions')return valid(r.metrics?.[metric])?r.metrics[metric]:null;const keys=r.group==='instagram-stories'?['likes','replies']:r.network==='facebook'?['reactions','comments','shares']:['likes','comments','shares','saved'];if(!keys.every(k=>valid(r.metrics?.[k])))return null;const sum=keys.reduce((n,k)=>n+r.metrics[k],0);return valid(sum)?sum:null;}
function quarterMonthly(rows,metric,state){const start=(Number(state.quarter)-1)*3;return [0,1,2].map(i=>{const month=state.year+'-'+String(start+i+1).padStart(2,'0'),selected=rows.filter(r=>r.date.slice(0,7)===month);return {month,...(selected.length?metricSum(selected,metric):{value:null,known:0,total:0,partial:true}),count:selected.length};});}
function yearMonthly(rows,metric,year){return Array.from({length:12},(_,i)=>{const month=year+'-'+String(i+1).padStart(2,'0'),selected=rows.filter(r=>r.date.slice(0,7)===month);return {month,...(selected.length?metricSum(selected,metric):{value:null,known:0,total:0,partial:true}),count:selected.length};});}
function niceAxis(peak){if(!Number.isFinite(peak)||peak<=0)return {max:4,step:1};const raw=peak/4,power=10**Math.floor(Math.log10(raw)),step=Math.max(1,Math.ceil([1,2,2.5,5,10].map(n=>n*power).find(n=>n>=raw)||10*power));return {max:Math.max(4*step,peak),step};}
function percentChange(previous,current,{comparable=false}={}){if(!comparable||previous.partial||current.partial||!valid(previous.value)||!valid(current.value)||previous.value===0)return null;return (current.value-previous.value)/previous.value*100;}


const REACH_NOTE='Soma dos alcances individuais: cada publicação informa o próprio alcance, e uma mesma pessoa pode ser contabilizada mais de uma vez. Por isso o indicador não representa o alcance único do período.';
const FEED_SHARES='Compartilhamentos · feed';
const FEED_SHARES_NOTE='Soma dos compartilhamentos acumulados das publicações do feed publicadas no período. A fonte não informa o total de compartilhamentos de stories nem detalha os canais de envio.';
function reportMetric(rows,metric){return rows.length?metricSum(rows,metric):{value:null,known:0,total:0,partial:true};}
function reportModel(rows,state,manifest){
 const unique=uniqueRecords(rows),both=state.network==='instagram'&&state.scope==='all'&&state.format==='all'&&!state.collab;
 const keys=state.network==='facebook'?['facebook']:both?['instagram-posts','instagram-stories']:[state.scope==='stories'?'instagram-stories':'instagram-posts'];
 const groups=keys.map(key=>({key,name:key==='facebook'?'Facebook':key==='instagram-posts'?'Feed':'Stories',rows:unique.filter(r=>r.group===key)}));
 const hasMetric=(metric,list=groups)=>list.some(g=>g.rows.some(r=>metric==='count'||valid(metricValue(r,metric))));
 const chartMetric=hasMetric(state.metric)?state.metric:['views','count','interactions','likes','reactions','saved','replies'].find(k=>hasMetric(k))||null;
 return {state:{...state},network:state.network==='facebook'?'Facebook':'Instagram',groups,rows:unique,both,total:reportMetric(unique,'count'),chartMetric,rankMetric:state.rankMetric||'views',period:state.periodType&&state.periodType!=='quarter'?FEATURES.periodState(state,manifest,civilToday()):periodState(state,manifest),annualQuarters:state.periodType==='year'?FEATURES.annualQuarters(manifest,state.year):null,generated:civilToday()};
}
function reportLabel(metric){return {count:'Postagens',views:'Visualizações',likes:'Curtidas',reactions:'Reações',shares:'Compartilhamentos',saved:'Salvamentos',replies:'Respostas',comments:'Comentários',interactions:'Interações',navigation:'Navegação',profile_visits:'Visitas ao perfil',impressions:'Impressões'}[metric]||metric;}
function reportNumber(result){return fmt(result.value)+(result.value!==null&&result.partial?' <span class="pdf-partial">*</span>':'');}
function annualCoverage(model){
 if(!model.annualQuarters)return '';
 const quarters=model.annualQuarters.map(q=>q+'º').join(', ');
 return '<p class="pdf-alert">'+(model.annualQuarters.length<4?'Cobertura anual parcial. ':'')+'Fonte: planilha histórica consolidada. Trimestres incluídos: '+quarters+'.</p>';
}
function reportHead(model,continuation=false){const section='<header class="pdf-network-heading"><h2>'+model.network+'</h2></header>';if(continuation)return section+annualCoverage(model);return '<header class="pdf-header"><img class="pdf-logo" src="'+esc(historicalAsset('assets/unifesspa.png'))+'" alt="Unifesspa / ASCOM"><div class="pdf-header-main"><h1>Métricas das redes sociais</h1><p class="pdf-period">'+esc(FEATURES.periodText(model.state))+'<span>'+dateBR(model.period.start)+' a '+dateBR(model.period.end)+'</span></p></div><div class="pdf-kind">ASCOM / UNIFESSPA<small>Emitido em '+dateBR(model.generated)+'</small></div></header>'+(!model.annualQuarters&&model.period.status==='current'?'<p class="pdf-alert">Em andamento · Dados parciais. Os indicadores ainda podem mudar.</p>':'')+section+annualCoverage(model);}

function reportCards(model,group=null){const groups=group?[group]:model.groups,rows=group?group.rows:model.rows;let defs;if(model.state.network==='facebook'&&rows.some(r=>r.format==='story')){const feed=rows.filter(r=>r.format!=='story'),stories=rows.filter(r=>r.format==='story');defs=[['Postagens',reportMetric(rows,'count'),'Feed '+fmt(reportMetric(feed,'count').value)+' · Stories '+fmt(reportMetric(stories,'count').value)],['Stories',reportMetric(stories,'count'),'Registros observados'],['Visualizações · feed',reportMetric(feed,'views'),''],['Reações · feed',reportMetric(feed,'reactions'),'']];}else if(!group&&model.both){const feed=groups[0],story=groups[1];defs=[['Postagens',model.total,'Feed '+fmt(reportMetric(feed.rows,'count').value)+' · Stories '+fmt(reportMetric(story.rows,'count').value)],['Visualizações · feed',reportMetric(feed.rows,'views'),'Acumuladas por publicação'],['Visualizações · stories',reportMetric(story.rows,'views'),'Acumuladas por story'],[FEED_SHARES,reportMetric(feed.rows,'shares'),'Acumulados por publicação']];}else{const g=groups[0],story=g.key==='instagram-stories',fb=g.key==='facebook';defs=[['Postagens',reportMetric(rows,'count'),model.annualQuarters?'Conteúdos cobertos no ano':model.state.periodType==='month'?'Conteúdos do mês':'Conteúdos do trimestre'],['Visualizações',reportMetric(rows,'views'),'Acumuladas por conteúdo'],[fb?'Reações':'Curtidas',reportMetric(rows,fb?'reactions':'likes'),''],[story?'Respostas':fb?'Compartilhamentos':'Salvamentos',reportMetric(rows,story?'replies':fb?'shares':'saved'),'']];}return '<section class="pdf-kpis pdf-kpis-'+defs.length+'" aria-label="Indicadores do período">'+defs.map(([title,result,note])=>'<div class="pdf-kpi"><span class="pdf-kpi-label">'+title+'</span><strong>'+reportNumber(result)+'</strong><small>'+note+(result.partial&&result.value!==null?' · '+result.known+'/'+result.total+' com valor':'')+'</small></div>').join('')+'</section>';}

function reportAxisLabel(value){return value>=1000000?(value/1000000).toLocaleString('pt-BR',{maximumFractionDigits:1})+' mi':value>=1000?(value/1000).toLocaleString('pt-BR',{maximumFractionDigits:1})+' mil':String(value);}
function reportPoints(rows,metric,state){
 if(state.periodType==='year')return [1,2,3,4].map(quarter=>({
  label:quarter+'º tri.',...reportMetric(rows.filter(row=>Math.ceil(Number(row.date.slice(5,7))/3)===quarter),metric)
 }));
 return state.periodType==='month'?FEATURES.timeline(rows,metric,state,metricSum):quarterMonthly(rows,metric,state);}
function reportBars(groups,metric,state){if(!metric)return '';const monthly=state.periodType==='month',annual=state.periodType==='year',colors=['var(--pdf-accent)','var(--pdf-secondary)'],sets=groups.map((g,i)=>({...g,color:colors[i%2],points:reportPoints(g.rows,metric,state)})).filter(g=>g.points.some(p=>valid(p.value)));if(!sets.length)return '';const n=sets[0].points.length,W=650,H=155,L=60,R=12,T=12,B=31,ph=H-T-B,pw=W-L-R,axis=niceAxis(Math.max(...sets.flatMap(g=>g.points.map(p=>p.value??0)))),y=v=>T+ph-v/axis.max*ph;let svg='';for(let i=0;i<=4;i++){const yy=y(i*axis.step);svg+='<line x1="'+L+'" x2="'+(W-R)+'" y1="'+yy+'" y2="'+yy+'" stroke="#e1e5eb" stroke-width=".8"/><text x="'+(L-10)+'" y="'+(yy+4)+'" text-anchor="end" fill="#536270" font-size="12">'+reportAxisLabel(i*axis.step)+'</text>';}for(let i=0;i<n;i++){const cx=L+pw*(i+.5)/n,bw=Math.min(48,pw/n/(sets.length+1));if(!monthly||i===0||i===n-1||((i+1)%5===0&&n-(i+1)>=3))svg+='<text x="'+cx+'" y="'+(H-9)+'" text-anchor="middle" fill="#475467" font-size="12">'+(monthly?i+1:annual?sets[0].points[i].label:MONTHS[(Number(state.quarter)-1)*3+i])+'</text>';sets.forEach((g,j)=>{const p=g.points[i],x=cx+(j-(sets.length-1)/2)*bw-bw*.4;if(valid(p.value))svg+='<rect x="'+x+'" y="'+(p.value===0?y(0)-1:y(p.value))+'" width="'+bw*.8+'" height="'+Math.max(1,y(0)-y(p.value))+'" rx="2" fill="'+g.color+'"><title>'+g.name+' · '+(p.date||p.month||p.label)+' · '+fmt(p.value)+'</title></rect>';else if(!monthly)svg+='<text x="'+(x+bw*.4)+'" y="'+(y(0)-7)+'" text-anchor="middle" font-size="10" fill="#667085">n/d</text>';});}return '<section class="pdf-trend"><div class="pdf-section-heading"><h2>'+(monthly?'Evolução diária':annual?'Evolução trimestral':'Evolução mensal')+'</h2><span>'+reportLabel(metric)+'</span></div><svg class="pdf-chart" viewBox="0 0 '+W+' '+H+'" role="img" aria-label="'+esc(reportLabel(metric)+(monthly?' por dia':annual?' por trimestre':' por mês')+' de publicação; eixo iniciado em zero; lacunas indicam dados indisponíveis')+'">'+svg+'</svg>'+(sets.length>1?'<div class="pdf-chart-legend">'+sets.map(g=>'<span><i style="background:'+g.color+'"></i>'+g.name+'</span>').join('')+'</div>':'')+'</section>';}
function reportMonthly(model,group=null){const groups=group?[group]:model.groups,both=!group&&model.both,monthly=model.state.periodType==='month',annual=Boolean(model.annualQuarters);if(!groups.some(g=>g.rows.length))return '';const fields=both?[{g:groups[0],m:'count',title:'Feed · postagens'},{g:groups[1],m:'count',title:'Stories · postagens'},{g:groups[0],m:'views',title:'Visualizações · feed'},{g:groups[1],m:'views',title:'Visualizações · stories'},{g:groups[0],m:'shares',title:FEED_SHARES}]:['count','views',groups[0].key==='facebook'?'reactions':'likes','interactions',groups[0].key==='instagram-stories'?'replies':groups[0].key==='facebook'?'shares':'saved'].map(m=>({g:groups[0],m,title:m==='shares'?'Compart.':reportLabel(m)})),months=annual?[0,1,2,3]:monthly?[Number(model.state.month)-1]:[0,1,2].map(i=>(Number(model.state.quarter)-1)*3+i);
return '<section class="pdf-monthly"><div class="pdf-section-heading"><h2>'+(monthly?'Resultados do mês':annual?'Resultados por trimestre':'Resultados mensais')+'</h2></div><table class="pdf-table pdf-month-table"><thead><tr><th scope="col">'+(annual?'Trimestre':'Mês')+'</th>'+fields.map(f=>'<th scope="col" class="pdf-num">'+f.title+'</th>').join('')+'</tr></thead><tbody>'+months.map(m=>'<tr><th scope="row">'+(annual?(m+1)+'º trimestre':MONTHS[m])+'</th>'+fields.map(f=>{const rows=f.g.rows.filter(r=>annual?Math.floor((Number(r.date.slice(5,7))-1)/3)===m:r.date.startsWith(model.state.year+'-'+String(m+1).padStart(2,'0')));return '<td class="pdf-num">'+reportNumber(reportMetric(rows,f.m))+'</td>';}).join('')+'</tr>').join('')+'</tbody>'+(!monthly?'<tfoot><tr><th scope="row">'+(annual?'Total disponível':'Trimestre')+'</th>'+fields.map(f=>'<td class="pdf-num">'+reportNumber(reportMetric(f.g.rows,f.m))+'</td>').join('')+'</tr></tfoot>':'')+'</table></section>';}
function reportHighlights(groups,metric,limit=3){const lists=groups.filter(g=>g.key!=='instagram-stories').map(g=>({...g,ranked:ranking(g.rows.filter(r=>r.format!=='story'),metric,limit).rows,selected:[]}));let slots=limit;while(slots>0){let used=false;for(const g of lists){if(g.selected.length<g.ranked.length&&slots>0){g.selected.push(g.ranked[g.selected.length]);slots--;used=true;}}if(!used)break;}return lists;}
function reportRanking(model,groups,limit){groups=groups.filter(g=>g.key!=='instagram-stories');if(!groups.length)return '';const lists=reportHighlights(groups,model.rankMetric,limit),has=lists.some(g=>g.selected.length);return '<section class="pdf-ranking"><div class="pdf-section-heading"><h2>Publicações em destaque</h2><span>Por '+esc(reportLabel(model.rankMetric).toLowerCase())+'</span></div>'+(has?'<table class="pdf-table pdf-rank-table"><colgroup><col style="width:15%"><col style="width:64%"><col style="width:21%"></colgroup><thead><tr><th>Data</th><th>Publicação</th><th class="pdf-num">'+esc(reportLabel(model.rankMetric))+'</th></tr></thead><tbody>'+lists.filter(g=>g.selected.length).map(g=>(groups.length>1?'<tr class="pdf-group-row"><th colspan="3">'+g.name+'</th></tr>':'')+g.selected.map(r=>{const url=safeURL(r.url),title=r.title.trim()||(r.group==='instagram-stories'?'Story do Instagram':'Publicação sem título');return '<tr><td class="pdf-date">'+dateBR(r.date)+'</td><td>'+(url?'<a class="pdf-post-title" href="'+esc(url)+'" target="_blank" rel="noopener noreferrer">'+esc(title)+'</a>':'<span class="pdf-post-title">'+esc(title)+'</span>')+'</td><td class="pdf-num">'+fmt(metricValue(r,model.rankMetric))+'</td></tr>';}).join('')).join('')+'</tbody></table>':'<p class="pdf-empty">Nenhuma publicação com '+esc(reportLabel(model.rankMetric).toLowerCase())+' disponível neste recorte.</p>')+'</section>';}
function reportNote(model,group=null){const groups=group?[group]:model.groups;if(!groups.some(g=>g.rows.length))return '<footer class="pdf-note">n/d: informação indisponível.</footer>';const notes=['Visualizações acumuladas dos conteúdos publicados no período.'];if(groups.some(g=>g.key!=='facebook'))notes.push('Alcance: '+REACH_NOTE);if(groups.some(g=>g.key==='instagram-posts'))notes.push(FEED_SHARES_NOTE);{const formula=g=>g.key==='facebook'?'reações + comentários + compartilhamentos':g.key==='instagram-stories'?'curtidas + respostas':'curtidas + comentários + compartilhamentos + salvamentos';notes.push('Interações: '+groups.map(g=>(groups.length>1?g.name+' = ':'')+formula(g)).join('; ')+'.');}const results=groups.flatMap(g=>{const metrics=['count','views',g.key==='facebook'?'reactions':'likes','interactions',g.key==='instagram-stories'?'replies':'shares'];if(g.key==='instagram-posts')metrics.push('saved');return metrics.flatMap(metric=>[reportMetric(g.rows,metric),...reportPoints(g.rows,metric,model.state)]);});if(results.some(r=>r.value===null))notes.push('n/d: informação indisponível.');if(results.some(r=>r.value!==null&&r.partial))notes.push('* Soma parcial.');return '<footer class="pdf-note">'+notes.join(' ')+'</footer>';}
function reportFormats(group){const formats=distribution(group.rows).filter(f=>f.format&&f.format!=='unknown');return formats.length?'<div class="pdf-format-group"><h3>'+esc(group.name)+'</h3><p>'+formats.map(f=>'<span>'+esc(FORMAT[f.format]||f.format)+' <b>'+fmt(f.count)+'</b></span>').join('')+'</p>'+(formats.reduce((n,f)=>n+f.count,0)<group.rows.length?'<small>Há registros sem formato identificado.</small>':'')+'</div>':'';}
function reportDocument(rows,state,manifest,options={}){const model=reportModel(rows,state,manifest),formats=model.groups.map(reportFormats).join(''),pages='<article class="pdf-page pdf-institutional">'+reportHead(model,options.continuation===true)+(coverageNote(state,manifest)?'<p class="pdf-note">'+esc(coverageNote(state,manifest))+'</p>':'')+reportCards(model)+(model.rows.length?reportBars(model.groups,model.chartMetric,state)+reportMonthly(model)+(model.both?'<section class="pdf-content-results"><div class="pdf-section-heading"><h2>Métricas por conteúdo</h2></div><table class="pdf-table"><thead><tr><th>Conteúdo</th><th class="pdf-num">Curtidas</th><th class="pdf-num">Interações</th><th class="pdf-num">Salvamentos</th><th class="pdf-num">Respostas</th></tr></thead><tbody>'+model.groups.map(g=>'<tr><th scope="row">'+g.name+'</th>'+['likes','interactions','saved','replies'].map(k=>'<td class="pdf-num">'+(g.key==='instagram-stories'&&k==='saved'||g.key==='instagram-posts'&&k==='replies'?'n/d':reportNumber(reportMetric(g.rows,k)))+'</td>').join('')+'</tr>').join('')+'</tbody></table></section>':'')+(formats?'<section class="pdf-formats"><div class="pdf-section-heading"><h2>Distribuição por formato</h2></div>'+formats+'</section>':''):'<p class="pdf-empty">Não há dados disponíveis para este período.</p>')+reportNote(model)+'</article>';return '<div class="pdf-report" role="document" aria-label="Relatório institucional" data-report-network="'+state.network+'">'+pages+'</div>';}

// A mesma carga e os mesmos critérios nas redes, análise e relatórios.
function createSource(){
 let data=null,quarterSnapshots=[],instagramLoad=null,metaInventory=null;
 async function loadInstagram(){
  if(data['instagram-stories'])return;
  if(!instagramLoad){
   instagramLoad=loadDocuments(['instagram-posts','instagram-stories']).then(async documents=>{
    const bundle=FEATURES.applyTemporalCut(validateBundle({...data,...documents},['instagram-posts','instagram-stories']));
    data=quarterSnapshots.reduce((out,snapshot)=>addMetricoolQuarter(out,{...snapshot,records:{...snapshot.records,facebook:[]}}),bundle);
    try{if(metaInventory)data=addMetaFeedFallback(data,metaInventory,'instagram-posts');}catch(error){console.warn(error);}
    if(typeof RGI_SUPABASE_URL!=='undefined'){
     try{
      const response=await fetch(RGI_SUPABASE_URL+'/rest/v1/metricas_stories_resumos?select=ano,trimestre,resumo,sincronizado_em&order=ano,trimestre',{headers:{apikey:RGI_SUPABASE_KEY},cache:'no-store',signal:AbortSignal.timeout(12000)});
      if(!response.ok)throw Error('Stories indisponíveis');
      const snapshots=await response.json();
      if(!Array.isArray(snapshots))throw Error('Resposta stories inválida');
      data=addStoryObservations(data,snapshots);
     }catch(error){console.warn(error);data={...data,manifest:{...data.manifest,storyLoadFailed:true}};}
    }

   }).finally(()=>{instagramLoad=null;});
  }
  await instagramLoad;
 }
 async function loadDocuments(names){
  const entries=await Promise.all(names.map(async name=>{
   const response=await fetch(historicalAsset('data/'+name+'.json'),{cache:'no-cache'});
   if(!response.ok)throw Error('Arquivo histórico indisponível: '+name);
   return [name,await response.json()];
  }));
  return Object.fromEntries(entries);
 }
 // Quarterly snapshots retain their established naming convention. The current civil
 // quarter determines which files are requested, without a hard-coded end year.
 const today=civilToday(),lastYear=Number(today.slice(0,4)),lastQuarter=Math.ceil(Number(today.slice(5,7))/3),snapshotNames=[];
 for(let y=2026;y<=lastYear;y++)for(let q=y===2026?4:1;q<=(y===lastYear?lastQuarter:4);q++)snapshotNames.push('metricool-publicacoes-'+y+'-q'+q);
 // E6: o catálogo (quando existe e é recente) informa quais arquivos opcionais existem; sem ele, tudo é pedido como antes.
 const catalogLoad=typeof CATALOGO==='undefined'?Promise.resolve(null):CATALOGO.carregar(historicalAsset('data/catalogo.json'));
 const optionalDocument=name=>catalogLoad.then(catalog=>typeof CATALOGO==='undefined'||CATALOGO.permitido(catalog,name+'.json',new Date())?loadDocuments([name]).then(d=>d[name]):null).catch(()=>null);
 const snapshotLoad=Promise.all(snapshotNames.map(optionalDocument));
 const supplementLoad=optionalDocument('facebook-views-supermetrics-2026-q4');
 const metaViewsLoad=fetch(historicalAsset('../../dados/posts.json'),{cache:'no-cache',signal:AbortSignal.timeout(12000)}).then(r=>{if(!r.ok)throw Error('Coleta de publicações Meta indisponível');return r.json();}).catch(()=>null);
 const facebookStoryLoad=typeof RGI_SUPABASE_URL==='undefined'?Promise.resolve([]):fetch(RGI_SUPABASE_URL+'/rest/v1/metricas_facebook_stories_resumos?select=ano,trimestre,resumo,sincronizado_em&order=ano,trimestre',{headers:{apikey:RGI_SUPABASE_KEY},cache:'no-store',signal:AbortSignal.timeout(12000)}).then(r=>{if(!r.ok)throw Error('Stories Facebook indisponíveis');return r.json();}).catch(()=>null);
 const base=Promise.all([loadDocuments(['manifest','summary','validation','facebook']),snapshotLoad,facebookStoryLoad,supplementLoad,metaViewsLoad]).then(([documents,snapshots,fbStories,supplement,metaViews])=>{
  data=FEATURES.applyTemporalCut(validateBundle(documents,['facebook']));
  for(const candidate of snapshots.filter(Boolean)){
   try{
    const emptyInstagram={records:[]};
    const {facebook,manifest}=addMetricoolQuarter({...data,'instagram-posts':emptyInstagram},candidate);
    data={...data,facebook,manifest};
    quarterSnapshots.push(candidate);
   }catch(error){console.warn(error);}
  }
  try{if(metaViews)data=addFacebookMetaViews(data,metaViews);}catch(error){console.warn(error);}
  try{if(supplement)data=addFacebookViewsSupplement(data,supplement);}catch(error){console.warn(error);}
  metaInventory=metaViews;
  try{if(metaInventory)data=addMetaFeedFallback(data,metaInventory,'facebook');}catch(error){console.warn(error);}
  try{if(!Array.isArray(fbStories))throw Error('Stories Facebook indisponíveis');data=addFacebookStoryObservations(data,fbStories);}catch(error){console.warn(error);data={...data,manifest:{...data.manifest,facebookStoryLoadFailed:true}};}
  return data;
 });
 return {base,
  accounts:()=>Promise.all(snapshotNames.map(name=>optionalDocument(name.replace('publicacoes','account')))),
  async instagram(){await base;await loadInstagram();return data;}};
}
function mount(){
 const source=createSource();
 let data=null;let requestedReport=null,reportFromHome=false;const rankings={facebook:'views',instagram:'views'};const state={view:'overview',tab:'resumo',suspenso:null,homeCompare:'anterior',year:'2026',quarter:'3',month:null,periodType:'quarter',compare:'nenhuma',formatNote:'',network:'facebook',scope:'all',format:'all',rankFormat:'all',collab:false,compareGroup:'instagram-posts',metric:'views',rankMetric:'views',limit:5,search:''};
 const $=id=>document.getElementById(id);
 const combined=()=>state.network==='instagram'&&state.scope==='all'&&state.format==='all'&&!state.collab;
 const group=()=>state.network==='facebook'?'facebook':state.scope==='stories'?'instagram-stories':'instagram-posts';
 const scopeName=()=>state.network==='facebook'?'Facebook':combined()?'Instagram · Todas as postagens':state.scope==='stories'||state.format==='story'?'Instagram · Stories':'Instagram · Feed'+(state.format!=='all'?' · '+FORMAT[state.format]:'');
 const allRecords=(selection=state)=>{const source=selection.network==='facebook'?data.facebook.records:[...data['instagram-posts'].records,...data['instagram-stories'].records];return filterContent(selectRecords(source,selection),selection);};
 const records=()=>allRecords(state);
 const label=key=>key==='interactions'?'Interações':key==='count'?'Postagens':data.manifest.metric_labels[key]||key;
 const periodText=()=>`${state.quarter==='all'?'Todos os trimestres':state.quarter+'º trimestre'} · ${state.year==='all'?navigationPeriods(data.manifest).map(p=>p.slice(0,4)).filter((y,i,a)=>i===0||i===a.length-1).join('–'):state.year}`;
 function options(keys,selected){return keys.map(k=>'<option value="'+k+'"'+(k===selected?' selected':'')+'>'+esc(label(k))+'</option>').join('');}
 function metricKeys(){const source=allRecords({...state,year:'all',quarter:'all',month:null});return ['count','views','likes','reactions','interactions','saved','shares','comments','replies','navigation','profile_visits'].filter(k=>k==='count'||source.some(r=>valid(metricValue(r,k))));}
 function rankKeys(){return ['views','likes','reactions','interactions','saved'].filter(k=>metricKeys().includes(k));}
 function interactionRule(){return state.network==='facebook'?'Interações = reações + comentários + compartilhamentos. Contagem absoluta, não uma taxa.':combined()?'Feed: curtidas + comentários + compartilhamentos + salvamentos. Stories: curtidas + respostas. Contagens separadas, não taxas.':state.scope==='stories'?'Interações = curtidas + respostas. Contagem absoluta, não uma taxa.':'Interações = curtidas + comentários + compartilhamentos + salvamentos. Contagem absoluta, não uma taxa.';}
 function contentControls(){return '';}
 // E4: páginas das redes em abas (Resumo, Formatos, Publicações em destaque, Stories, Audiência). Nenhum cálculo novo: cada aba reaproveita os blocos existentes.
 const ABAS=[['resumo','Resumo'],['formatos','Formatos'],['destaques','Publicações em destaque'],['stories','Stories'],['audiencia','Audiência']];
 const abaValida=a=>ABAS.some(([k])=>k===a);
 function abasHTML(){
  return '<div class="rede-abas ui-abas" role="tablist" aria-label="Seções de '+(state.network==='facebook'?'Facebook':'Instagram')+'">'+ABAS.map(([k,nome])=>'<button type="button" role="tab" class="rede-aba ui-aba'+(state.tab===k?' on':'')+'" id="aba-'+k+'" data-aba="'+k+'" aria-selected="'+(state.tab===k)+'" aria-controls="rede-painel" tabindex="'+(state.tab===k?'0':'-1')+'">'+nome+'</button>').join('')+'</div>';
 }
 function formatosHTML(){
  const lista=resumoPorFormato(records());
  const cel=r=>fmt(r.value)+(r.partial&&r.value!==null?' <small>(parcial '+r.known+'/'+r.total+')</small>':'');
  const tabela=lista.length?'<section class="panel"><div class="panel-head"><div><h2>Desempenho por formato</h2><p class="sub">'+esc(scopeName())+' · cada linha considera só o seu formato; os formatos não são somados entre si</p></div></div><div class="table-scroll" role="region" aria-label="Desempenho por formato" tabindex="0"><table><thead><tr><th>Formato</th><th class="num">Publicações</th><th class="num">Visualizações</th><th class="num">Interações</th></tr></thead><tbody>'+lista.map(l=>'<tr><td>'+esc(l.label)+'</td><td class="num">'+fmt(l.count)+'</td><td class="num">'+cel(l.views)+'</td><td class="num">'+cel(l.interactions)+'</td></tr>').join('')+'</tbody></table></div></section>':'<section class="panel"><p class="method-note">Sem publicações neste recorte. n/d indica informação indisponível, não zero.</p></section>';
  return '<div class="section-top"><h2>Formatos</h2></div>'+chartFormats()+tabela;
 }
 // A audiência carrega separada das publicações: demora ou falha dela só afeta esta aba e nunca vira zero.
 function statusAudiencia(){
  const el=$('audiencia-status');if(!el||!globalThis.AUDIENCIA)return;
  const rede=state.network;
  globalThis.AUDIENCIA.carregar(new URL('historico/data/metricool-audience.json',location.href)).then(s=>{
   const atual=$('audiencia-status');if(!atual||state.network!==rede||state.tab!=='audiencia')return;
   if(s&&globalThis.AUDIENCIA.rede(s,rede))atual.textContent='';
   else atual.textContent='Dados de audiência indisponíveis no momento. As demais abas não são afetadas e nenhum valor é substituído por zero.';
  });
 }
 function redePagina(){
  const aba=abaValida(state.tab)?state.tab:'resumo';
  let corpo;
  if(aba==='formatos')corpo=formatosHTML();
  else if(aba==='destaques')corpo=avisoSuspensao()+rankingHTML();
  else if(aba==='stories'){const s=state.network==='instagram'?storyTable():facebookStoryTable();corpo=avisoSuspensao()+(s||'<section class="panel"><p class="method-note">Sem stories registrados neste recorte. n/d indica informação indisponível, não zero.</p></section>');}
  else if(aba==='audiencia')corpo='<div class="section-top"><h2>Audiência</h2></div><p class="method-note">Retrato datado do perfil do público: não acompanha o período selecionado.</p><p class="method-note" id="audiencia-status" role="status">Carregando audiência…</p>';
  else corpo='<div class="section-top"><h2>Panorama do per\u00edodo</h2></div>'+cards()+(combined()?'<p class="method-note">'+FEED_SHARES_NOTE+'</p>':'')+chartEvolution()+comparacaoHTML()+comparisonHTML();
  return abasHTML()+'<div id="rede-painel" class="rede-painel" role="tabpanel" aria-labelledby="aba-'+aba+'" tabindex="-1">'+corpo+(aba==='audiencia'?'':methodology())+'</div>';
 }
 const previewAnalyses=new Map();let strategicReportReady=Promise.resolve();
 const reportKey=selection=>JSON.stringify(FEATURES.config(selection));
 const monthName=month=>new Intl.DateTimeFormat('pt-BR',{month:'long',timeZone:'UTC'}).format(new Date(Date.UTC(2000,month-1,1)));
 function updateFilters(){
  const years=[...new Set(navigationPeriods(data.manifest).map(p=>p.slice(0,4)))].sort().reverse();
  const selection=requestedReport??state;
  const year=String(selection.year);
  const type=requestedReport?(selection.periodType??(selection.month?'month':'quarter')):state.periodType;
  const annual=type==='year',annualPage=annual&&!requestedReport,quarter=annualPage?0:Number(selection.quarter);
  document.body.dataset.network=state.network;
  document.body.dataset.view=state.view;document.body.dataset.aba=requestedReport?'':state.tab;
  const home=state.view==='geral';
  $('tabs').innerHTML=networkTabsHTML(home?null:state.network);
  if(home)$('tab-facebook')?.setAttribute('tabindex','0');
  document.querySelectorAll('#app-nav a[data-destino="visao-geral"]').forEach(a=>home?a.setAttribute('aria-current','page'):a.removeAttribute('aria-current'));
  $('year-select').innerHTML=years.map(y=>'<option value="'+y+'"'+(year===y?' selected':'')+'>'+y+'</option>').join('');
  $('period-type').value=type;
  $('period-select').innerHTML=annualPage?'<option value="" selected>Ano inteiro</option>':periodOptions(data.manifest,year).map(q=>'<option value="'+q+'"'+(quarter===q?' selected':'')+'>'+q+'º trimestre'+(periodState({year,quarter:q},data.manifest).status==='current'?' · Em andamento':'')+'</option>').join('');
  const months=annualPage?[]:Array.from({length:3},(_,i)=>(quarter-1)*3+i+1);
  if($('month-select'))$('month-select').innerHTML=(type==='month'?'':'<option value="">Trimestre inteiro</option>')+months.map(m=>'<option value="'+m+'"'+(m===selection.month?' selected':'')+'>'+monthName(m)+'</option>').join('');
  const config={...selection,quarter:annual&&!Number.isInteger(Number(selection.quarter))?1:selection.quarter,periodType:type};
  $('period-select').parentElement?.toggleAttribute('hidden',annual);
  $('month-select')?.parentElement?.toggleAttribute('hidden',type!=='month');
  const status=FEATURES.periodState(config,data.manifest,civilToday());
  if(requestedReport||selection.month||annualPage)status.hasSourcePeriod=(requestedReport?FEATURES.prepareRows(data,config):records()).length>0;
  const source=annualPage?null:quarterSource(config,data.manifest);
  if(source)status.lastCollectionAt=source.collectedOn;
  const alternate=annualPage?null:data.manifest.metaFeedQuarters?.[Number(config.year)+' Q'+Number(config.quarter)+' '+config.network];
  if(alternate)status.lastCollectionAt=alternate.fileUpdatedOn;
  $('period-status').hidden=home;
  $('period-status').innerHTML=home?'':annual&&requestedReport?'<div><strong class="period-badge">Relatório anual</strong><span>Planilha histórica consolidada</span></div>':periodStatusHTML(status)+(coverageNote(config,data.manifest)?'<p>'+esc(coverageNote(config,data.manifest))+'</p>':'');
  if(!requestedReport)updateFilterBar(status);
 }
 // Rótulos curtos da comparação, adaptados ao tipo de período (evita corte do texto no seletor). Valores das opções inalterados.
 function rotularComparacao(){
  const sel=$('compare-select');if(!sel)return;
  const tipo=state.periodType==='year'?'ano':state.periodType==='month'?'mes':'trimestre';
  for(const o of sel.options){o.textContent=PERIODOS.rotuloComparacao(o.value,tipo);o.hidden=tipo==='ano'&&o.value==='ano-anterior'&&sel.value!=='ano-anterior';}
 }
 function updateFilterBar(status){
  rotularComparacao();
  if(state.view==='geral')$('filter-bar').dataset.vista='geral';else delete $('filter-bar').dataset.vista;
  if(state.view==='geral'){
   $('format-select').parentElement.setAttribute('hidden','');
   $('compare-select').value=state.homeCompare;
   // O período e suas datas aparecem uma única vez, no resumo da Visão geral (sem repetição aqui).
   $('filters-selection').innerHTML='Redes: Facebook e Instagram, lidas separadamente.';
   return;
  }
  const base=allRecords({...state,format:'all',scope:'all',collab:false}),present=new Set(base.map(r=>r.format));
  const formats=Object.keys(FORMAT).filter(k=>k!=='unknown'&&present.has(k));
  if(state.format!=='all'&&!formats.includes(state.format)){state.formatNote='Não há publicações de '+FORMAT[state.format]+' neste recorte; o filtro de formato foi desmarcado.';setFormat('all');}
  $('format-select').innerHTML='<option value="all">Todos os formatos</option>'+formats.map(k=>'<option value="'+k+'"'+(state.format===k?' selected':'')+'>'+FORMAT[k]+'</option>').join('');
  $('format-select').parentElement.toggleAttribute('hidden',!formats.length);
  $('compare-select').value=state.compare;
  const p=periodoAtual(),limits=PERIODOS.limites(p),today=civilToday(),elapsed=PERIODOS.decorrido(p,today),seen=PERIODOS.observado(records().map(r=>r.date));
  const parts=['<strong>Período selecionado:</strong> '+esc(PERIODOS.rotulo(p))+' ('+dateBR(limits.inicio)+' a '+dateBR(limits.fim)+')','Rede: '+(state.network==='facebook'?'Facebook':'Instagram')];
  if(state.format!=='all')parts.push('Formato: '+esc(FORMAT[state.format]));
  if(state.compare!=='nenhuma')parts.push('Comparação: '+esc(PERIODOS.NOMES_MODO[state.compare]));
  if(status.lastCollectionAt)parts.push('Última coleta: '+dateBR(status.lastCollectionAt));
  let extra='';
  if(seen)extra+='<span class="filter-note">Publicações observadas de '+dateBR(seen.inicio)+' a '+dateBR(seen.fim)+'.'+(PERIODOS.situacao(p,today)==='andamento'?' Tempo transcorrido: '+elapsed.diasDecorridos+' de '+elapsed.diasTotais+' dias do período (calendário; não indica cobertura dos valores nem completude do inventário).':'')+'</span>';
  if(state.periodType==='year')extra+='<span class="filter-note">No tipo anual, as seções por trimestre (Análise estratégica e Evolução da conta) ficam ocultas; o Público e horários é um retrato independente do período.</span>';
  if(state.formatNote)extra+='<span class="filter-note">'+esc(state.formatNote)+'</span>';
  $('filters-selection').innerHTML=parts.join(' · ')+extra;
 }
 const periodoAtual=()=>state.periodType==='year'?PERIODOS.criar('ano',state.year):state.periodType==='month'&&state.month?PERIODOS.criar('mes',state.year,state.month):PERIODOS.criar('trimestre',state.year,state.quarter);
 const periodRecords=(p,extra={})=>allRecords({...state,year:String(p.ano),quarter:p.tipo==='ano'?'all':String(p.trimestre),month:p.tipo==='mes'?p.mes:null,...extra});
 const quartersOf=p=>p.tipo==='ano'?[1,2,3,4]:[p.trimestre];
 function periodAvailability(p){const qs=quartersOf(p),inBase=qs.filter(q=>data.manifest.periods.includes(p.ano+' Q'+q));return {presente:inBase.length>0&&periodRecords(p).length>0,completo:inBase.length===qs.length};}
 function sourceFlags(p){const parts=quartersOf(p).map(q=>{const key=p.ano+' Q'+q,ctx={year:p.ano,quarter:q};return {base:(quarterSource(ctx,data.manifest)?'metricool':'planilha')+'|'+(data.manifest.metaFeedQuarters?.[key+' '+state.network]?'meta-alt':''),stories:(storySource(ctx,data.manifest)?'stories-obs':'')+'|'+(facebookStorySource(ctx,data.manifest)?'fb-stories':'')};});return {base:[...new Set(parts.map(x=>x.base))].sort().join(';'),stories:[...new Set(parts.map(x=>x.stories))].sort().join(';')};}
 function sourceLabel(p){const names=quartersOf(p).map(q=>{const key=p.ano+' Q'+q,source=quarterSource({year:p.ano,quarter:q},data.manifest);if(data.manifest.metaFeedQuarters?.[key+' '+state.network])return 'inventário alternativo Meta Graph API';if(source)return 'Metricool'+(source.collectedOn?' (coleta de '+dateBR(source.collectedOn)+')':'');return data.manifest.periods.includes(key)?'planilha histórica consolidada':'sem fonte carregada';});return [...new Set(names)].join(' + ');}
 function comparisonSets(){
  if(state.network==='instagram'){
   if(combined())return [{name:'Feed',filter:r=>r.group!=='instagram-stories'},{name:'Stories',filter:r=>r.group==='instagram-stories',stories:true}];
   return [{name:scopeName(),filter:()=>true,stories:state.scope==='stories'||state.format==='story'}];
  }
  return [{name:'Facebook',filter:()=>true,fb:true}];
 }
 function comparisonLines(set,cur,base,flagsCur,flagsBase){
  const curRows=cur.filter(set.filter),baseRows=base?base.filter(set.filter):[];
  return metricKeys().map(key=>{
   const pick=rows=>set.fb&&key!=='count'?rows.filter(r=>r.format!=='story'):rows;
   const sum=rows=>{const list=pick(rows);return key==='count'&&!list.length?{value:null,known:0,total:0,partial:true}:metricSum(list,key);};
   const a=sum(curRows),b=base?sum(baseRows):null;
   if(!a.total&&(!b||!b.total))return null;
   if(key!=='count'&&a.known===0&&(!b||b.known===0))return null;
   const usesStories=set.stories||(set.fb&&key==='count');
   const sourceChange=base?(flagsCur.base!==flagsBase.base||(usesStories&&flagsCur.stories!==flagsBase.stories)):false;
   return {key,a,b,change:b?PERIODOS.variacao(a,b,{mudancaFonte:sourceChange}):null};
  }).filter(Boolean);
 }
 function changeCells(change){
  if(!change)return {diff:'—',pct:'—'};
  const {estado,abs,pct,motivo}=change;
  if(estado==='ok')return {diff:PERIODOS.formatarAbs(abs),pct:PERIODOS.formatarPct(pct)};
  if(estado==='sem-variacao')return {diff:'0',pct:'Sem variação'};
  if(estado==='base-zero')return {diff:PERIODOS.formatarAbs(abs),pct:'n/d · base igual a zero'};
  if(estado==='nao-interpretavel')return {diff:PERIODOS.formatarAbs(abs),pct:'n/d · valor negativo'};
  return {diff:'n/d',pct:'n/d · '+({nd:'dado indisponível',parcial:'cobertura incompleta',fonte:'fonte diferente'}[estado]||motivo)};
 }
 function periodSummary(p,rows,title){
  const l=PERIODOS.limites(p),obs=PERIODOS.observado(rows.map(r=>r.date)),el=PERIODOS.decorrido(p,civilToday()),sit=PERIODOS.situacao(p,civilToday());
  return '<div><dt>'+esc(title)+'</dt><dd><strong>'+esc(PERIODOS.rotulo(p))+'</strong><br>Calendário: '+dateBR(l.inicio)+' a '+dateBR(l.fim)+' ('+el.diasTotais+' dias)<br>Observado: '+(obs?dateBR(obs.inicio)+' a '+dateBR(obs.fim):'sem publicações')+(sit==='andamento'?'<br>Tempo transcorrido: '+el.diasDecorridos+' de '+el.diasTotais+' dias (calendário; não é cobertura de dados)':sit==='completo'?'<br>Período encerrado':'')+'<br>Fonte: '+esc(sourceLabel(p))+'<br>Inventário: completude não verificada'+'</dd></div>';
 }
 function comparacaoHTML(){
  if(state.compare==='nenhuma'||requestedReport)return '';
  const atual=periodoAtual(),res=PERIODOS.resolverComparacao(atual,state.compare,{hoje:civilToday(),dados:periodAvailability});
  const curRows=periodRecords(atual),baseRows=res.ok?periodRecords(res.base):null;
  const flagsCur=sourceFlags(atual),flagsBase=res.ok?sourceFlags(res.base):null;
  const head='<section class="panel period-comparison" id="period-comparison" aria-labelledby="cmp-title"><div class="panel-head"><div><h2 id="cmp-title">Comparação de períodos</h2><p class="sub">'+esc(PERIODOS.NOMES_MODO[state.compare])+' · '+esc(scopeName())+'</p></div></div>';
  const periods='<dl class="cmp-periods">'+periodSummary(atual,curRows,'Período selecionado')+(res.ok?periodSummary(res.base,baseRows,'Período de comparação'):'<div><dt>Período de comparação</dt><dd>'+(res.base&&PERIODOS.valido(res.base)?'<strong>'+esc(PERIODOS.rotulo(res.base))+'</strong><br>':'')+'Indisponível</dd></div>')+'</dl>';
  const blocked=res.ok?'':'<div class="cmp-blocked" role="note"><strong>Comparação indisponível</strong>'+esc(res.motivo)+(res.codigo==='atual-em-andamento'?' Enquanto o período não termina, acompanhe os valores parciais abaixo; a variação só é calculada entre períodos completos.':'')+'</div>';
  const sets=comparisonSets().map(set=>{
   const lines=comparisonLines(set,curRows,baseRows,flagsCur,flagsBase);
   if(!lines.length)return '<p class="inline-note">'+esc(set.name)+': sem indicadores disponíveis neste recorte.</p>';
   const cover=r=>r?(r.total?fmt(r.known)+' de '+fmt(r.total)+' registros com valor informado':'sem registros'):'—';
   return '<div class="table-scroll" role="region" aria-label="Comparação · '+esc(set.name)+'" tabindex="0"><table><caption>'+esc(set.name)+'</caption><thead><tr><th scope="col">Indicador</th><th scope="col" class="num">'+esc(PERIODOS.rotuloCurto(atual))+'<span class="cmp-sub">selecionado</span></th>'+(res.ok?'<th scope="col" class="num">'+esc(PERIODOS.rotuloCurto(res.base))+'<span class="cmp-sub">comparação</span></th><th scope="col" class="num">Diferença</th><th scope="col" class="num">Variação %</th>':'')+'<th scope="col">Cobertura dos valores</th></tr></thead><tbody>'+lines.map(l=>{const c=changeCells(l.change);return '<tr><th scope="row">'+esc(label(l.key))+'</th><td class="num">'+fmt(l.a.value)+'</td>'+(res.ok?'<td class="num">'+fmt(l.b.value)+'</td><td class="num">'+esc(c.diff)+'</td><td class="num">'+esc(c.pct)+'</td>':'')+'<td>'+cover(l.a)+(res.ok?'<span class="cmp-sub">comparação: '+cover(l.b)+'</span>':'')+'</td></tr>';}).join('')+'</tbody></table></div>';
  }).join('');
  const notes='<ul class="cmp-notes"><li>Variação % = (atual − anterior) ÷ anterior × 100, apenas com base positiva e todos os valores informados nos dois períodos. Fora disso, aparece n/d ou somente a diferença absoluta.</li><li>Cobertura dos valores = registros disponíveis com valor informado (N de M). Não comprova que todas as publicações do período foram coletadas: a completude do inventário não é verificada. Tempo transcorrido, cobertura dos valores, completude do inventário e disponibilidade da fonte são informações distintas.</li><li>Escopo: contagens por publicação. Seguidores, alcance único e totais somados entre redes não entram nesta comparação.</li><li>A comparação não classifica aumento ou queda como melhora ou piora.</li>'+(res.ok||res.codigo!=='atual-em-andamento'?'':'<li>Recortes equivalentes de períodos parciais dependem de metodologia ainda não aprovada e, por isso, não são calculados.</li>')+'</ul>';
  return head+periods+blocked+sets+notes+'</section>';
 }
 function currentFilters(){return {ano:Number(state.year),tipo:state.periodType==='year'?'ano':state.periodType==='month'?'mes':'trimestre',tri:state.quarter==='all'?undefined:Number(state.quarter),mes:state.month?Number(state.month):undefined,rede:state.network,formato:state.suspenso?state.suspenso.antes.format:state.format,comparar:state.compare};}
 // E3: a Visão geral usa ?vista=visao-geral e guarda a própria comparação (padrão: período imediatamente anterior); 'nenhuma' é gravada explicitamente.
 function homeQuery(){const base=PERIODOS.serializarURL({...currentFilters(),rede:undefined,formato:undefined,comparar:undefined}).replace(/^\?/,'');return '?vista=visao-geral'+(base?'&'+base:'')+(state.homeCompare!=='anterior'?'&comparar='+state.homeCompare:'');}
 function syncURL(){
  if(requestedReport)return;
  const base=state.view==='geral'?homeQuery():PERIODOS.serializarURL(currentFilters()),query=state.view==='geral'||state.tab==='resumo'?base:base+(base.includes('?')?'&':'?')+'aba='+state.tab;
  try{if(typeof history!=='undefined'&&/^https?:|^file:/.test(location.protocol))history.replaceState(history.state,'',location.pathname+query+(location.hash==='#audience'?'':location.hash));}catch(error){}
  try{sessionStorage.setItem('metricas:filtros',PERIODOS.serializarURL({...currentFilters(),rede:undefined}));sessionStorage.setItem('metricas:rede',state.network);}catch(error){}
 }
 function initialFilters(){
  const fromURL=PERIODOS.lerURL(location.search);let stored={};
  if(Object.keys(fromURL).every(k=>k==='rede')){try{stored=PERIODOS.lerURL(sessionStorage.getItem('metricas:filtros')||'');delete stored.rede;if(!fromURL.rede&&!Object.keys(fromURL).length){const last=sessionStorage.getItem('metricas:rede');if(last==='facebook'||last==='instagram')stored.rede=last;}}catch(error){}}
  return {...stored,...fromURL};
 }
 function applyFilters(f){
  const years=[...new Set(navigationPeriods(data.manifest).map(p=>Number(p.slice(0,4))))];
  if(f.ano!==undefined&&years.includes(f.ano)){
   const year=String(f.ano),type=({ano:'year',mes:'month'}[f.tipo])||'quarter';
   if(type==='year')Object.assign(state,{year,periodType:'year',quarter:'all',month:null});
   else{
    const quarters=periodOptions(data.manifest,year),fromMonth=f.mes?Math.ceil(f.mes/3):null,q=quarters.includes(f.tri)?f.tri:quarters.includes(fromMonth)?fromMonth:quarters[0];
    if(q)Object.assign(state,{year,periodType:type,quarter:String(q),month:type==='month'?(f.mes&&Math.ceil(f.mes/3)===q?f.mes:(q-1)*3+1):null});
   }
  }
  if(f.comparar)state.compare=f.comparar;
 }
 function setFormat(value){state.format=value;state.scope=state.network==='instagram'?(value==='all'?'all':value==='story'?'stories':'feed'):'all';}
 function resetFilters(){
  // "Limpar filtros" descarta também o filtro suspenso por uma aba (Reel em Stories etc.): ele não pode reaparecer ao sair da aba.
  state.suspenso=null;
  Object.assign(state,initialPeriod(),{periodType:'quarter',month:null,format:'all',compare:'nenhuma',homeCompare:'anterior',search:'',formatNote:'',collab:false});
  setFormat('all');
  render();
 }
 function changePreviewPeriod(selection){
  const config=FEATURES.config(selection);
  previewAnalyses.set(reportKey(requestedReport),requestedReport.analysis);
  requestedReport={...config,analysis:previewAnalyses.get(reportKey(config))??FEATURES.suggestedAnalysis(data,config,{metricSum})};
  render();
 }

 function stat(title,result,caption,color,art){return '<article class="stat-card '+color+'"><div class="stat-top"><span class="stat-title">'+esc(title)+'</span><span class="stat-icon">'+icon(art)+'</span></div><div class="stat-value">'+fmt(result.value)+'</div><div class="stat-caption">'+esc(caption)+(result.partial&&result.value!==null?' · parcial '+result.known+'/'+result.total:'')+'</div></article>';}
 function cards(compact=false){const has=periodState(state,data.manifest).hasSourcePeriod,rows=records(),known=(list,m)=>has&&list.length?metricSum(list,m):{value:null};if(state.network==='facebook'&&facebookStorySource(state,data.manifest)){
 const feed=rows.filter(r=>r.format!=='story'),stories=rows.filter(r=>r.format==='story');
 return '<div class="cards cards-combined">'+[['Postagens',known(rows,'count'),'Feed, reels e stories observados','grid'],['No feed',known(feed,'count'),'Publicações e reels','camera'],['Nos stories',known(stories,'count'),'Registros Metricool · cobertura parcial','reel'],['Visualizações · feed',known(feed,'views'),'Acumuladas por publicação','views'],['Reações · feed',known(feed,'reactions'),'','heart'],['Compartilhamentos · feed',known(feed,'shares'),'','saved']].map(([title,result,caption,art])=>stat(title,result,caption,'green',art)).join('')+'</div>';
 }if(combined()){const feed=rows.filter(r=>r.group==='instagram-posts'),stories=rows.filter(r=>r.group==='instagram-stories');if(compact){const caption='Feed: '+fmt(has&&feed.length?feed.length:null)+' · Stories: '+fmt(has&&stories.length?stories.length:null);return '<div class="cards cards-compact">'+[['Postagens',known(rows,'count'),caption,'grid'],['Visualizações · feed',known(feed,'views'),'Acumuladas por publicação','views'],['Visualizações · stories',known(stories,'views'),'Acumuladas por story','views'],[FEED_SHARES,known(feed,'shares'),'Acumulados por publicação','saved']].map(([title,result,caption,art])=>stat(title,result,caption,'green',art)).join('')+'</div>';}return '<div class="cards cards-combined">'+[['Postagens',known(rows,'count'),'Feed + stories · IDs únicos','grid'],['No feed',known(feed,'count'),'Imagens, vídeos, carrosséis e reels','camera'],['Nos stories',known(stories,'count'),'Conteúdos identificados','reel'],['Visualizações · feed',known(feed,'views'),'Acumuladas por publicação','views'],['Visualizações · stories',known(stories,'views'),'Acumuladas por story','views'],[FEED_SHARES,known(feed,'shares'),'Acumulados por publicação','saved']].map(([title,result,caption,art])=>stat(title,result,caption,'green',art)).join('')+'</div>';}const story=state.network==='instagram'&&state.scope==='stories';return '<div class="cards">'+[['Postagens','count','IDs únicos','grid'],['Visualizações','views','Acumuladas por publicação','views'],[state.network==='facebook'?'Reações':'Curtidas',state.network==='facebook'?'reactions':'likes','','heart'],[story?'Respostas':state.network==='facebook'?'Compartilhamentos':'Salvamentos',story?'replies':state.network==='facebook'?'shares':'saved','','saved']].map(([title,m,caption,art])=>stat(title,known(rows,m),caption,'green',art)).join('')+'</div>';}
 function lineChart(){const daily=Boolean(state.month),annual=state.periodType==='year',rows=records(),sets=state.network==='facebook'&&facebookStorySource(state,data.manifest)?(state.metric==='count'?[{name:'Feed e reels',rows:rows.filter(r=>r.format!=='story'),color:'var(--accent)'},{name:'Stories',rows:rows.filter(r=>r.format==='story'),color:'var(--tone-2)'}]:[{name:'Feed e reels',rows:rows.filter(r=>r.format!=='story'),color:'var(--accent)'}]):combined()&&state.metric!=='count'?[{name:'Feed',rows:rows.filter(r=>r.group==='instagram-posts'),color:'var(--accent)'},{name:'Stories',rows:rows.filter(r=>r.group==='instagram-stories'),color:'var(--tone-2)'}]:[{name:combined()?'Feed + stories':scopeName(),rows,color:'var(--accent)'}];const series=sets.map(set=>({...set,points:annual?yearMonthly(set.rows,state.metric,state.year):reportPoints(set.rows,state.metric,{...state,periodType:daily?'month':'quarter'})})),W=window.innerWidth<650?360:760,H=240,L=65,R=24,T=23,B=42,pw=W-L-R,ph=H-T-B,peak=Math.max(0,...series.flatMap(set=>set.points.map(p=>p.value??0))),axis=niceAxis(peak),y=v=>T+ph-v/axis.max*ph;if(!series.some(s=>s.points.some(p=>valid(p.value))))return '<div class="empty"><strong>Dados indisponíveis neste período</strong></div>';let grid='',bars='',ticks='';for(let i=0;i<=4;i++){const yy=y(i*axis.step);grid+='<line x1="'+L+'" x2="'+(W-R)+'" y1="'+yy+'" y2="'+yy+'" stroke="#dce1e5"/><text x="'+(L-10)+'" y="'+(yy+4)+'" text-anchor="end" font-size="12" fill="#59666d">'+short(i*axis.step)+'</text>';}const length=series[0].points.length;for(let i=0;i<length;i++){const cx=L+pw*(i+.5)/length;if(!daily||i===0||i===length-1||((i+1)%5===0&&length-i>3))ticks+='<text x="'+cx+'" y="'+(H-13)+'" text-anchor="middle" font-size="12" fill="#59666d">'+(daily?i+1:MONTHS[annual?i:(Number(state.quarter)-1)*3+i]+'/'+state.year.slice(2))+'</text>';series.forEach((s,j)=>{const p=s.points[i],bw=Math.min(72,pw/length/(series.length+1)),x=cx+(j-(series.length-1)/2)*bw-bw*.43;if(valid(p.value)){const tip=(daily?dateBR(p.date):MONTHS[Number(p.month.slice(5))-1])+' · '+s.name+' · '+fmt(p.value)+' '+label(state.metric)+(p.partial?' · parcial '+p.known+'/'+p.total:'');bars+='<rect class="chart-point" x="'+x+'" y="'+(p.value===0?y(0)-2:y(p.value))+'" width="'+bw*.86+'" height="'+(p.value===0?2:y(0)-y(p.value))+'" rx="3" fill="'+s.color+'" tabindex="0" aria-label="'+esc(tip)+'" data-chart-label="'+esc(tip)+'"><title>'+esc(tip)+'</title></rect>';}else if(!daily)bars+='<text x="'+(x+bw*.43)+'" y="'+(y(0)-8)+'" text-anchor="middle" font-size="11" fill="#67747a">n/d</text>';});}return '<div class="chart-wrap"><svg class="line-chart monthly-bars" viewBox="0 0 '+W+' '+H+'" role="img" aria-label="'+esc(label(state.metric)+(daily?' por dia':' por mês')+' de publicação; eixo iniciado em zero')+'">'+grid+bars+ticks+'</svg></div><div class="series-legend">'+series.map(s=>'<span><i style="background:'+s.color+'"></i>'+s.name+'</span>').join('')+'</div><p class="chart-readout" id="chart-readout" aria-live="polite">Explore as barras com o cursor ou a tecla Tab.</p><p class="chart-method">'+(state.metric==='count'?(daily?'Quantidade publicada em cada dia.':'Quantidade publicada em cada mês.'):'Valores acumulados dos conteúdos agrupados pela data de publicação.')+'</p>';}
 function donut(){const rows=distribution(records()),total=rows.reduce((s,r)=>s+r.count,0);if(!total)return '<div class="empty">Sem formatos registrados neste período.</div>';let offset=0;const circumference=2*Math.PI*58;const circles=rows.map((r,i)=>{const len=r.count/total*circumference;const c='<circle cx="80" cy="80" r="58" fill="none" stroke="'+['var(--accent)','var(--tone-2)','var(--tone-3)','#a5adb7','#667085'][i%5]+'" stroke-width="21" stroke-dasharray="'+len+' '+circumference+'" stroke-dashoffset="'+(-offset)+'"><title>'+esc(FORMAT[r.format])+': '+r.count+'</title></circle>';offset+=len;return c;}).join('');return '<div class="donut-area"><svg viewBox="0 0 160 160" role="img" aria-label="Distribuição dos formatos entre '+fmt(total)+' registros">'+circles+'</svg><div class="donut-label"><b>'+fmt(total)+'</b><span>registros</span></div></div><div class="format-legend">'+rows.map((r,i)=>'<div class="format-row"><span><i class="dot" style="background:'+['var(--accent)','var(--tone-2)','var(--tone-3)','#a5adb7','#667085'][i%5]+'"></i>'+esc(FORMAT[r.format]||r.format)+'</span><b>'+fmt(r.count)+'<small>'+Math.round(r.count/total*100)+'%</small></b></div>').join('')+'</div>';}
 function chartEvolution(){return '<section class="panel"><div class="panel-head"><div><h2>'+(state.month?'Evolução diária':'Evolução mensal')+'</h2><p class="sub">'+esc(label(state.metric))+' · '+esc(scopeName())+'</p></div><label class="metric-control">Métrica<select class="inline-select" id="chart-metric" aria-label="Métrica do gráfico">'+options(metricKeys(),state.metric)+'</select></label></div>'+lineChart()+'</section>';}
 function chartFormats(){return '<section class="panel"><div class="panel-head"><h2>Formatos publicados</h2></div>'+donut()+'</section>';}
 function charts(){return '<div class="chart-grid">'+chartEvolution()+chartFormats()+'</div>';}
 function rankingHTML(report=false){const eligibleKeys=rankKeys();if(!eligibleKeys.includes(state.rankMetric))state.rankMetric=eligibleKeys[0]||'views';const metric=state.rankMetric,sets=[{name:state.network==='instagram'?'Feed':scopeName(),rows:records().filter(r=>r.group!=='instagram-stories'&&r.format!=='story'&&(state.rankFormat==='all'||r.format===state.rankFormat))}],limit=report?3:state.limit;return '<section class="panel ranking-panel'+(report?' executive-ranking':'')+'"><div class="panel-head ranking-head"><div><h2>'+(report?'Destaques':'Ranking de postagens')+'</h2><p class="active-ranking">Classificação: <b>'+esc(label(metric))+'</b></p></div>'+(!report?'<div class="ranking-actions"><label class="rank-control-label" for="rank-metric">Classificar por<select class="inline-select" id="rank-metric">'+options(eligibleKeys,metric)+'</select></label><label class="rank-control-label" for="rank-format">Formato<select class="inline-select" id="rank-format">'+['all',...new Set(records().filter(r=>r.group!=='instagram-stories'&&r.format!=='story').map(r=>r.format))].map(f=>'<option value="'+f+'"'+(f===state.rankFormat?' selected':'')+'>'+esc(f==='all'?'Todos os formatos':FORMAT[f])+'</option>').join('')+'</select></label><input class="search" id="rank-search" type="search" aria-label="Buscar publicação" placeholder="Buscar publicação" value="'+esc(state.search)+'"></div>':'')+'</div>'+(metric==='interactions'?'<p class="interaction-rule">'+esc(interactionRule())+'</p>':'')+sets.map(set=>{const ranked=ranking(set.rows,metric,limit,report?'':state.search);return '<div class="ranking-set"><h3>'+esc(set.name)+'</h3>'+(ranked.rows.length?'<div class="table-scroll" role="region" aria-label="Ranking de '+esc(set.name)+'" tabindex="0"><table><thead><tr><th style="width:6%">#</th><th style="width:56%">Publicação</th><th style="width:17%">Data</th><th class="num" style="width:21%">'+esc(label(metric))+'</th></tr></thead><tbody>'+ranked.rows.map((r,i)=>{const url=safeURL(r.url);return '<tr><td class="rank-num">'+(i+1)+'</td><td>'+(url?'<a class="post-title" href="'+esc(url)+'" target="_blank" rel="noopener noreferrer">'+esc(r.title.trim()||'Publicação sem título')+'</a>':'<span class="post-title">'+esc(r.title.trim()||'Publicação sem título')+'</span>')+'<div class="post-meta">'+esc(FORMAT[r.format]||r.format)+(isCollab(r)?' · Collab':'')+'</div>'+(!report?individualMetricsHTML(r):'')+'</td><td>'+dateBR(r.date)+'</td><td class="num">'+fmt(metricValue(r,metric))+'</td></tr>';}).join('')+'</tbody></table></div>':'<p class="empty">n/d — Nenhuma postagem com esta métrica disponível.</p>')+(!report&&ranked.total?'<p class="rank-coverage">'+ranked.eligible+'/'+ranked.total+' postagens com '+esc(label(metric).toLowerCase())+' · '+ranked.rows.length+' exibidas</p>':'')+'</div>';}).join('')+(!report?'<div class="table-bottom"><button class="text-button" data-action="limit">'+(state.limit===5?'Mostrar até 10':'Mostrar até 5')+' por grupo</button></div>':'')+'</section>';}
 function facebookStoryTable(){
  const rows=records().filter(r=>r.format==='story').sort((a,b)=>b.date.localeCompare(a.date)||b.id.localeCompare(a.id));
  if(!rows.length)return '';
  return '<section class="panel"><div class="panel-head"><div><h2>Stories do período</h2><p class="sub">'+fmt(rows.length)+' registros · Metricool · métricas de desempenho indisponíveis</p></div></div><div class="table-scroll" style="max-height:370px;overflow:auto" role="region" aria-label="Stories do Facebook" tabindex="0"><table><thead><tr><th>Data</th><th>Horário informado</th><th>Formato</th></tr></thead><tbody>'+rows.map(r=>'<tr><td>'+dateBR(r.date)+'</td><td>'+esc(r.published_at?.slice(11,19)||'n/d')+'</td><td>'+esc(r.source_format)+'</td></tr>').join('')+'</tbody></table></div></section>';
 }
 function storyTable(){
  const rows=records().filter(r=>r.group==='instagram-stories').sort((a,b)=>b.date.localeCompare(a.date)||b.id.localeCompare(a.id));
  if(!rows.length)return '';
  const fields=[['views','Visualizações'],['reach','Alcance'],['replies','Respostas']];
  return '<section class="panel"><div class="panel-head"><div><h2>Stories do período</h2><p class="sub">'+fmt(rows.length)+' registros · alcance por story; a soma não é público único (a mesma pessoa pode ser contada mais de uma vez)</p></div></div><div class="table-scroll" style="max-height:370px;overflow:auto" role="region" aria-label="Métricas dos stories" tabindex="0"><table><thead><tr><th>Data</th>'+fields.map(([,label])=>'<th class="num">'+label+'</th>').join('')+'<th>Fonte</th></tr></thead><tbody>'+rows.map(r=>'<tr><td>'+dateBR(r.date)+'</td>'+fields.map(([k])=>'<td class="num">'+fmt(metricValue(r,k))+'</td>').join('')+'<td>'+esc(r.provenance?.source==='metricool_stories'?'Metricool':r.provenance?.source==='meta_stories'?'Meta'+(r.provenance.metricool?' + Metricool':''):'Histórico')+'</td></tr>').join('')+'</tbody></table></div></section>';
 }
 function methodology(){return '<p class="method-note">Alcance, visualizações e impressões são métricas distintas. Alguns indicadores podem não estar disponíveis em todos os períodos. '+REACH_NOTE+'</p>';}
 function summaryRows(){const selected=records(),groups=state.network==='facebook'?['facebook']:combined()?['instagram-posts','instagram-stories']:[group()];return groups.map(k=>{const rows=selected.filter(r=>r.group===k),metrics={},coverage={};for(const metric of ['count','views','likes','reactions']){coverage[metric]=reportMetric(rows,metric);metrics[metric]=coverage[metric].value;}metrics.reach=null;return {period:state.year+' Q'+state.quarter,year:Number(state.year),quarter:Number(state.quarter),group:k,metrics,coverage};});}
 function comparisonHTML(){if(state.periodType==='year'||state.quarter==='all')return '';const years=[...new Set(navigationPeriods(data.manifest).map(p=>Number(p.slice(0,4))))].filter(y=>y<=Math.max(2026,Number(state.year))).sort((a,b)=>a-b).slice(-3),hasPeriod=y=>data.manifest.periods.includes(y+' Q'+state.quarter),sets=combined()&&state.metric!=='count'?[{name:'Feed',scope:'feed'},{name:'Stories',scope:'stories'}]:[{name:scopeName(),scope:state.scope}];return '<section class="panel historical-comparison"><div class="panel-head"><div><h2>Comparativo histórico</h2><p class="sub">'+(state.month?monthName(state.month):state.quarter+'º trimestre')+' · '+esc(label(state.metric))+'</p></div></div>'+sets.map(set=>{const values=years.map(year=>{const list=allRecords({...state,year:String(year),scope:set.scope});return {year,inventoryPartial:!(data.manifest.historicalPeriods??data.manifest.periods).includes(year+' Q'+state.quarter),...(hasPeriod(year)&&list.length?metricSum(list,state.metric):{value:null,total:list.length,partial:true})};}),peak=Math.max(...values.map(v=>v.value??0),1);return '<div class="comparison-set"><h3>'+esc(set.name)+'</h3><div class="comparison">'+values.map(row=>'<article class="year-column '+(String(row.year)===state.year?'focus':'')+'"><h3>'+row.year+'</h3><strong>'+fmt(row.value)+'</strong>'+(row.partial&&row.value!==null?'<p>Parcial · '+row.known+'/'+row.total+' com valor</p>':'')+(row.inventoryPartial&&row.value!==null?'<p>Inventário parcial</p>':'')+(row.value!==null?'<div class="year-bar"><span style="width:'+row.value/peak*100+'%"></span></div>':'<p>Indisponível</p>')+'</article>').join('')+'</div></div>';}).join('')+'<p class="inline-note">Variação percentual n/d: a cobertura entre anos não está comprovada.</p></section>';}
 function render(){if(!data)return;ajustarFiltrosDaAba();const keys=metricKeys();if(!keys.includes(state.metric))state.metric=combined()?'count':keys[0]||'views';if(!rankKeys().includes(state.rankMetric))state.rankMetric=rankKeys()[0]||'views';updateFilters();syncURL();if(state.view==='geral'&&!requestedReport){$('page-title').textContent='Visão geral';renderHome();return;}$('page-title').textContent=requestedReport?'Relat\u00f3rio':state.network==='facebook'?'Facebook':'Instagram';$('content').innerHTML=requestedReport?FEATURES.reportBundle(data,requestedReport,{reportDocument,metricSum},rankings):redePagina();strategicReportReady=requestedReport&&globalThis.StrategicMetrics?globalThis.StrategicMetrics.appendReport(FEATURES.config(requestedReport),FEATURES.annualQuarters(data.manifest,requestedReport.year),$('content')).catch(error=>{console.warn('Anexo complementar indisponível',error);}):Promise.resolve();if(!requestedReport&&state.view==='overview'&&state.tab==='audiencia')statusAudiencia();
for(const [id,field] of [['chart-metric','metric'],['rank-metric','rankMetric'],['rank-search','search'],['rank-format','rankFormat']]){const el=$(id);if(el)el.addEventListener('change',()=>{state[field]=el.value;if(field==='rankMetric')rankings[state.network]=el.value;render();$(id)?.focus();});}document.querySelectorAll('[data-chart-label]').forEach(point=>{const show=()=>{const read=$('chart-readout');if(read)read.textContent=point.dataset.chartLabel;};point.addEventListener('pointerenter',show);point.addEventListener('focus',show);});}

 function downloadFile(content,type,name){const blob=new Blob([content],{type}),url=URL.createObjectURL(blob),a=document.createElement('a');a.href=url;a.download=name;document.body.appendChild(a);a.click();a.remove();setTimeout(()=>URL.revokeObjectURL(url),1000);}
 function openDialog(prefix,exporting){if(!data)return;const preview=requestedReport,fromStories=!requestedReport&&state.view!=='geral'&&state.tab==='stories',contentDefault=fromStories?'story':state.format,selection0=preview??state,selection=selection0.quarter==='all'?{...selection0,quarter:periodOptions(data.manifest,String(selection0.year))[0]||1}:selection0,defaultNetwork=preview?.network??(state.view==='geral'?'both':state.network),dialog=$(prefix+'-dialog'),today=civilToday(),selectedCurrent=String(selection.year)===today.slice(0,4)&&Number(selection.quarter)===Math.ceil(Number(today.slice(5,7))/3),month=selection.month??(selectedCurrent?Number(today.slice(5,7)):Number(selection.quarter)*3),years=[...new Set([...data.manifest.periods.map(p=>p.slice(0,4)),today.slice(0,4)])].sort().reverse(),months=['Janeiro','Fevereiro','Março','Abril','Maio','Junho','Julho','Agosto','Setembro','Outubro','Novembro','Dezembro'],field=(key,title,options,wide=false)=>'<label'+(wide?' class="wide"':'')+' for="'+prefix+'-'+key+'">'+title+'<select id="'+prefix+'-'+key+'">'+options+'</select></label>',option=(value,text,selected)=>'<option value="'+value+'"'+(selected?' selected':'')+'>'+esc(text)+'</option>';
 dialog.innerHTML='<form id="'+prefix+'-form"><div class="dialog-head"><h2 id="'+prefix+'-dialog-title">'+(exporting?'Exportar dados':'Gerar relatório')+'</h2><button class="dialog-close" type="button" aria-label="Fechar configuração">×</button></div>'+(exporting?'':'<p class="dialog-report-help">Escolha o período e as redes que deseja incluir no PDF.</p>'+(state.format!=='all'?'<p class="dialog-report-help" id="report-format-note" role="note">Filtro de formato selecionado no painel ('+esc(FORMAT[state.format]||state.format)+'): o PDF abrange todos os formatos da rede. A aplicação do formato ao PDF será tratada na etapa de relatórios.</p>':''))+(exporting&&fromStories?'<p class="dialog-report-help" id="export-stories-note" role="note">Aberto a partir da aba Stories: o formato <strong>Story</strong> já vem selecionado. Você pode escolher outros formatos ou todos antes de exportar.</p>':'')+'<p class="dialog-report-help dialog-escopo" id="'+prefix+'-escopo" role="status" aria-live="polite"></p><div class="dialog-fields">'+field('network','Redes',option('both','Facebook e Instagram',defaultNetwork==='both')+option('facebook','Somente Facebook',defaultNetwork==='facebook')+option('instagram','Somente Instagram',defaultNetwork==='instagram'),true)+field('period','Período',option('quarter','Trimestral',!selection.month&&selection0.periodType!=='year')+option('month','Mensal',Boolean(selection.month))+option('year','Anual',selection0.periodType==='year'))+field('year','Ano',years.map(y=>option(y,y,y===String(selection.year))).join(''))+field('quarter','Trimestre',[4,3,2,1].map(q=>option(q,q+'º trimestre',q===Number(selection.quarter))).join(''))+field('month','Mês',months.map((m,i)=>option(i+1,m,i+1===month)).join(''))+(exporting?field('content','Formato da publicação',option('all','Todos os formatos',contentDefault==='all')+Object.keys(FORMAT).filter(k=>k!=='unknown').map(k=>option(k,FORMAT[k],contentDefault===k)).join('')):'')+(exporting?field('format','Formato do arquivo',option('xlsx','Excel (.xlsx)',true)+option('csv','CSV (.csv)',false),true):'')+'</div>'+(exporting?'':'<section class="dialog-analysis"><label for="report-analysis">Análise dos resultados</label><p id="report-analysis-help">Sugestão descritiva. Edite livremente ou deixe vazio para omitir do PDF.</p><textarea id="report-analysis" rows="7" aria-describedby="report-analysis-help"></textarea></section>')+'<p class="dialog-status" id="'+prefix+'-status" role="status" aria-live="polite"></p><div class="dialog-actions"><button class="button dialog-cancel" type="button">Cancelar</button><button class="button primary" type="submit" id="'+prefix+'-submit">'+(exporting?'Exportar':'Gerar PDF')+'</button></div></form>';
 let analysisSelection=null,analysisSuggestion='';
 const form=$(prefix+'-form'),value=k=>$(prefix+'-'+k).value,read=()=>FEATURES.config({network:value('network'),periodType:value('period'),year:value('year'),quarter:value('quarter'),month:value('month')}),prepared=c=>{const rows=FEATURES.prepareRows(data,c),content=exporting?value('content'):'all';return content==='all'?rows:rows.filter(r=>r.format===content);},update=()=>{const monthly=value('period')==='month';$(prefix+'-month').parentElement.hidden=!monthly;$(prefix+'-quarter').parentElement.hidden=value('period')!=='quarter';const c=read(),rows=prepared(c),r=FEATURES.range(c),status=$(prefix+'-status');status.dataset.empty=String(!rows.length);{const rede={both:'Facebook e Instagram',facebook:'somente Facebook',instagram:'somente Instagram'}[c.network];$(prefix+'-escopo').textContent=(exporting?'Será exportado: ':'Será gerado o PDF com: ')+rede+' · '+FEATURES.periodText(c)+(exporting?' · '+(value('content')==='all'?'todos os formatos':FORMAT[value('content')])+' · arquivo '+String(value('format')).toUpperCase():'')+(state.view==='geral'?'. Aberto a partir da Visão geral (duas redes); altere os campos abaixo se desejar.':'.');}status.textContent=rows.length?fmt(rows.length)+' postagens selecionadas · '+dateBR(r.start)+' a '+dateBR(r.end):'Não há dados históricos disponíveis para este período.';if(rows.length&&c.periodType==='year')status.textContent+=' · Trimestres da planilha: '+FEATURES.annualQuarters(data.manifest,c.year).join(', ')+'.';$(prefix+'-submit').disabled=!rows.length;if(!exporting){const key=JSON.stringify(c),textarea=$('report-analysis');if(key!==analysisSelection){const edited=analysisSelection!==null&&textarea.value!==analysisSuggestion;if(!edited||window.confirm('Substituir sua análise editada pela sugestão do novo período e das redes selecionadas?')){analysisSuggestion=FEATURES.suggestedAnalysis(data,c,{metricSum});textarea.value=analysisSuggestion;}else{status.textContent+=' Análise editada mantida; revise sua correspondência com a seleção atual.';}analysisSelection=key;}}};
 form.querySelector('.dialog-close').addEventListener('click',()=>dialog.close());form.querySelector('.dialog-cancel').addEventListener('click',()=>dialog.close());form.querySelectorAll('select').forEach(el=>el.addEventListener('change',update));dialog.addEventListener('close',()=>$(exporting?'btnExport':'btnReport').focus(),{once:true});
 form.addEventListener('submit',async event=>{event.preventDefault();const c=read(),rows=prepared(c);if(!rows.length){update();return;}$(prefix+'-submit').disabled=true;$(prefix+'-status').textContent=exporting?'Preparando o arquivo…':'Preparando o relatório…';await new Promise(resolve=>setTimeout(resolve,0));try{if(exporting){const selected=rows.map(row=>({...row,metrics:{...row.metrics,interactions:metricValue(row,'interactions')}})),format=value('format'),r=FEATURES.range(c),filename='unifesspa-'+c.network+'-'+c.year+'-'+(c.periodType==='month'?String(c.month).padStart(2,'0'):c.periodType==='year'?'anual':c.quarter+'tri')+(value('content')!=='all'?'-'+value('content'):'')+'.'+format;if(format==='xlsx')downloadFile(EXPORTS.xlsx(selected,{'Período':FEATURES.periodText(c),'Início':r.start,'Fim':r.end,'Rede':c.network==='both'?'Facebook e Instagram':c.network==='facebook'?'Facebook':'Instagram',...(value('content')!=='all'?{'Formato da publicação':FORMAT[value('content')]}:{}),'Registros exportados':selected.length,'Fonte':coverageNote(c,data.manifest)||data.manifest.source.file}), 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',filename);else downloadFile(EXPORTS.csv(selected),'text/csv;charset=utf-8',filename);dialog.close();}else{if(!requestedReport)previewAnalyses.clear();else previewAnalyses.set(reportKey(requestedReport),requestedReport.analysis);requestedReport={...c,analysis:$('report-analysis').value};reportFromHome=state.view==='geral';state.view='reports';render();dialog.close();await strategicReportReady;if(document.fonts?.ready)await document.fonts.ready;await Promise.all([...document.querySelectorAll('.pdf-report img')].map(img=>img.decode?img.decode():Promise.resolve()));document.body.dataset.reportReady='true';window.print();}}catch(_){$(prefix+'-status').textContent='Não foi possível gerar o arquivo. Tente novamente.';$(prefix+'-submit').disabled=false;}});
 update();if(preview&&!exporting)$('report-analysis').value=preview.analysis;dialog.showModal();
 }

 let resizeTimer;window.addEventListener('resize',()=>{clearTimeout(resizeTimer);resizeTimer=setTimeout(render,150);});

 // ---------- E3: Visão geral ----------
 // Página inicial padrão (sem parâmetros). O cálculo é feito por VISAO_GERAL (módulo puro) com as mesmas funções das páginas das redes.
 let homeToken=0,accountLoad=null,statusLoad=null,homeWidth=0;
 function loadAccounts(){
  if(!accountLoad){
   const get=url=>fetch(url,{cache:'no-cache'}).then(r=>r.ok?r.json():null).catch(()=>null);
   accountLoad=Promise.all([get(historicalAsset('data/account-recovery-2024-2026.json')),get('dados/contas.json'),source.accounts()]).then(([recovery,direct,ongoing])=>({recovery,direct,ongoing:ongoing.filter(Boolean)}));
  }
  return accountLoad;
 }
 // Seguidores = último valor observado dentro do período (com data de referência). Sem observação no período: n/d (nunca o valor atual).
 function homeFollowers(p){
  return loadAccounts().then(({recovery,direct,ongoing})=>{
   const merged={source:'Metricool',schema_version:1,records:{facebook:[],instagram:[]}};
   for(const d of ongoing)if(d?.source==='Metricool'&&d.schema_version===1)for(const n of ['facebook','instagram'])if(Array.isArray(d.records?.[n]))merged.records[n].push(...d.records[n]);
   const lim=PERIODOS.limites(p),out={};
   for(const net of ['facebook','instagram']){
    try{const s=globalThis.AccountMetrics.summarise(recovery,direct,net,{start:lim.inicio,end:lim.fim},merged),pick=s.history.days?s.history:s.direct.days?s.direct:null;out[net]=pick&&valid(pick.value)?{value:pick.value,last:pick.last,first:pick.first,days:pick.days,source:pick.source}:null;}catch(error){out[net]=null;}
   }
   return out;
  });
 }
 // Faixa de status: reaproveita a classificação do E6 (status.js). Falha ao carregar não impede a página.
 function homeStatus(){
  if(!statusLoad)statusLoad=(typeof STATUS==='undefined'?Promise.resolve(null):fetch('historico/interface/status-config.json',{cache:'no-cache'}).then(r=>r.ok?r.json():null).then(async cfg=>{
   if(!cfg)return null;
   const catalogo=typeof CATALOGO!=='undefined'?await CATALOGO.carregar(cfg.catalogo.arquivo):null;
   if(!catalogo)return null;
   const todas=STATUS.classificarTodas(cfg,catalogo,new Date()),r=STATUS.resumir(todas.operacionais,todas.monitoramento);
   const pior=itens=>!itens.length?'indisponivel':itens.some(i=>i.cor==='vermelho')?'falha':itens.some(i=>i.cor!=='verde')?'atencao':'ok';
   return {estado:r.falha?'falha':(r.atencao||r.semInformacao||r.alertaGeral)?'atencao':'ok',atualizadas:r.atualizada,atencao:r.atencao,falha:r.falha,semInformacao:r.semInformacao,total:r.total,alertaGeral:r.alertaGeral,geradoEm:STATUS.catalogoTexto(catalogo).texto,
    porRede:Object.fromEntries(['facebook','instagram'].map(n=>[n,{estado:pior(todas.operacionais.filter(i=>(i.redes||[]).includes(n)))}]))};
  }).catch(()=>null));
  return statusLoad;
 }
 const homeSignature=(rede,p)=>[...new Set(quartersOf(p).map(q=>{const key=p.ano+' Q'+q,ctx={year:p.ano,quarter:q};return (quarterSource(ctx,data.manifest)?'metricool':'planilha')+'|'+(data.manifest.metaFeedQuarters?.[key+' '+rede]?'meta-alt':'')+'|'+(rede==='instagram'?(storySource(ctx,data.manifest)?'stories-obs':''):(facebookStorySource(ctx,data.manifest)?'fb-stories':''));}))].sort().join(';');
 const homeDeps={selectRecords,filterContent,metricSum,metricValue,ranking,periodState,esc,safeURL,nomeModo:m=>PERIODOS.NOMES_MODO[m],rotuloComparacao:PERIODOS.rotuloComparacao};
 // Largura útil (em px) de cada gráfico: os textos do SVG são desenhados em escala 1:1 (sem encolher em telas menores).
 function larguraGrafico(){
  const w=($('content')&&$('content').clientWidth)||1000,duas=globalThis.innerWidth>1100;  // mesmo ponto de quebra do CSS (duas redes lado a lado)
  return Math.max(280,Math.min(760,Math.round((duas?(w-18)/2:w)-38)));
 }
 async function renderHome(){
  const token=++homeToken,target=$('content');
  if(!target.querySelector('.vg'))target.innerHTML='<div class="loading">Preparando a visão geral…</div>';
  let instagramOk=true;
  try{await loadInstagram();}catch(error){instagramOk=false;console.warn(error);}
  const p=periodoAtual();
  const [seguidores,status]=await Promise.all([homeFollowers(p).catch(()=>({})),homeStatus().catch(()=>null)]);
  if(token!==homeToken||state.view!=='geral')return;
  const estado={ano:Number(state.year),tipo:state.periodType==='year'?'ano':state.periodType==='month'?'mes':'trimestre',tri:state.quarter==='all'?undefined:Number(state.quarter),mes:state.month?Number(state.month):undefined,comparar:state.homeCompare};
  const model=VG.montarModelo({manifest:data.manifest,facebook:data.facebook?.records??null,instagramPosts:instagramOk?data['instagram-posts']?.records??null:null,instagramStories:instagramOk?data['instagram-stories']?.records??null:null,seguidores,status,assinaturaFonte:homeSignature,storiesIndisponiveis:{facebook:Boolean(data.manifest.facebookStoryLoadFailed),instagram:Boolean(data.manifest.storyLoadFailed)||!instagramOk}},estado,civilToday(),homeDeps);
  homeWidth=larguraGrafico();
  target.innerHTML=VG.html(model,{...homeDeps,larguraGrafico:homeWidth});
  document.body.dataset.vistaPronta='visao-geral';
 }
 function selectHome(){
  requestedReport=null;state.view='geral';state.formatNote='';
  render();
  if($('app-nav')?.hidden&&globalThis.NAVEGACAO)NAVEGACAO.focarTitulo(document);
 }
 document.getElementById('app-nav')?.addEventListener('click',event=>{
  const link=event.target.closest('a[data-destino="visao-geral"]');
  if(link&&data){event.preventDefault();selectHome();return;}
 });
 $('content').addEventListener('click',event=>{const como=event.target.closest('[data-abrir-como-ler]');if(como){event.preventDefault();const d=document.getElementById('vg-como-ler');if(d){d.open=true;d.scrollIntoView({block:'start'});d.querySelector('summary').focus({preventScroll:true});}return;}
  const go=event.target.closest('[data-ir-rede]');if(go&&data){event.preventDefault();selectNetwork(go.dataset.irRede);}});
 async function loadInstagram(){data=await source.instagram();}
 async function loadForAction(action){
  const status=$('data-load-status');
  const loading=!data['instagram-stories'];
  if(loading)status.textContent='Carregando dados do Instagram…';
  try{
   await loadInstagram();
  }catch(error){
   status.textContent='Não foi possível carregar os dados do Instagram. Tente novamente.';
   return;
  }
  status.textContent='';
  action();
 }
 let latestNetworkRequest=0;
 function selectNetwork(network,after){
  const request=++latestNetworkRequest;
  const activate=()=>{
   if(request!==latestNetworkRequest)return;
   restaurarFiltros();
   rankings[state.network]=state.rankMetric;
   requestedReport=null;
   const previousFormat=state.format;
   Object.assign(state,{view:'overview',network,rankMetric:rankings[network],rankFormat:'all',
    scope:'all',format:'all',collab:false,metric:network==='instagram'||facebookStorySource(state,data.manifest)?'count':'views',search:'',limit:5});
   state.formatNote='';
   if(previousFormat!=='all'){if(allRecords({...state,format:'all',scope:'all',collab:false}).some(r=>r.format===previousFormat)){setFormat(previousFormat);}else state.formatNote='Não há publicações de '+FORMAT[previousFormat]+' no '+(network==='instagram'?'Instagram':'Facebook')+' neste recorte; o filtro de formato foi desmarcado.';}
   if(after)after();
   render();
   if($('app-nav')?.hidden&&globalThis.NAVEGACAO)NAVEGACAO.focarTitulo(document);else $('tab-'+network).focus();
  };
  if(network==='instagram')loadForAction(activate);
  else activate();
 }
 $('tabs').addEventListener('click',event=>{
  const tab=event.target.closest('[data-p]');
  if(tab)selectNetwork(tab.dataset.p);
 });
 $('tabs').addEventListener('keydown',event=>{
  const network={Home:'facebook',End:'instagram',ArrowRight:state.network==='facebook'?'instagram':'facebook',
   ArrowLeft:state.network==='facebook'?'instagram':'facebook',ArrowDown:state.network==='facebook'?'instagram':'facebook',ArrowUp:state.network==='facebook'?'instagram':'facebook'}[event.key];
  if(network){event.preventDefault();selectNetwork(network);}
 });
 // E4: abas das redes (clique e teclado). Trocar de aba preserva rede, período, formato e comparação (filtros da E2).
 // Filtros incompatíveis com a aba (ex.: formato Reel em Stories) são suspensos ao entrar e restaurados ao sair; o usuário é avisado.
 const filtroAtual=()=>({format:state.format,scope:state.scope,collab:state.collab});
 const mesmoFiltro=(a,b)=>a.format===b.format&&a.scope===b.scope&&a.collab===b.collab;
 function incompativel(aba){
  if(aba==='stories')return (state.format!=='all'&&state.format!=='story')||state.collab;
  if(aba==='destaques')return state.format==='story'||state.scope==='stories';
  return false;
 }
 function restaurarFiltros(){
  const s=state.suspenso;state.suspenso=null;
  if(s&&mesmoFiltro(s.aplicado,filtroAtual()))Object.assign(state,s.antes);   // se o usuário mudou o filtro no meio, a escolha dele vale
 }
 function ajustarFiltrosDaAba(){
  if(state.view==='geral'||requestedReport)return;
  restaurarFiltros();
  const aba=abaValida(state.tab)?state.tab:'resumo';
  if(!incompativel(aba))return;
  const antes=filtroAtual();setFormat('all');state.collab=false;
  state.suspenso={antes,aplicado:filtroAtual(),aba};
 }
 function avisoSuspensao(){
  const s=state.suspenso;if(!s)return '';
  const itens=[];
  if(s.antes.format!=='all')itens.push('formato '+esc(FORMAT[s.antes.format]||s.antes.format));
  if(s.antes.collab)itens.push('somente colaborações');
  const porque=s.aba==='stories'?'Stories não têm esse recorte':'Stories não entram no ranking de publicações';
  return '<div class="method-note filtro-suspenso" role="status"><strong>Filtro suspenso nesta aba:</strong> '+itens.join(' e ')+'. '+porque+'. O filtro volta ao sair desta aba.</div>';
 }
 function selectTab(tab,focus){
  if(!abaValida(tab)||state.view==='geral'||requestedReport)return;
  state.tab=tab;render();
  if(focus)$('aba-'+tab)?.focus();
 }
 $('content').addEventListener('click',event=>{const b=event.target.closest('[data-aba]');if(b)selectTab(b.dataset.aba,true);});
 $('content').addEventListener('keydown',event=>{
  const b=event.target.closest('[data-aba]');if(!b)return;
  const ids=ABAS.map(([k])=>k),i=ids.indexOf(b.dataset.aba);
  const next={ArrowRight:ids[(i+1)%ids.length],ArrowLeft:ids[(i+ids.length-1)%ids.length],Home:ids[0],End:ids[ids.length-1]}[event.key];
  if(next){event.preventDefault();selectTab(next,true);}
 });

 function changeFilters(year,quarter,month){
  if(requestedReport){
   changePreviewPeriod({...requestedReport,year,quarter,month,periodType:month?'month':'quarter'});
   return;
  }
  if(state.periodType==='month'&&!month)month=(Number(quarter)-1)*3+1;
  Object.assign(state,{year,quarter:String(quarter),month,periodType:state.periodType==='year'?'quarter':state.periodType,search:'',formatNote:''});
  render();
 }
 $('year-select').addEventListener('change',()=>{
  const year=$('year-select').value,selection=requestedReport??state;
  if(requestedReport?.periodType==='year'){changePreviewPeriod({...requestedReport,year});return;}
  if(!requestedReport&&state.periodType==='year'){Object.assign(state,{year,quarter:'all',month:null,search:'',formatNote:''});render();return;}
  const quarters=periodOptions(data.manifest,year),previous=Number(selection.quarter);
  const quarter=quarters.includes(previous)?previous:quarters[0];
  changeFilters(year,quarter,quarter===previous?selection.month:null);
 });
 $('period-select').addEventListener('change',()=>{
  changeFilters($('year-select').value,Number($('period-select').value),null);
 });
 $('month-select')?.addEventListener('change',()=>{
  changeFilters($('year-select').value,Number($('period-select').value),Number($('month-select').value)||null);
 });
 $('period-type').addEventListener('change',()=>{
  if(requestedReport)return;
  const type=$('period-type').value;
  state.formatNote='';
  if(type==='year')Object.assign(state,{periodType:'year',quarter:'all',month:null,search:''});
  else{
   const quarters=periodOptions(data.manifest,state.year),previous=Number(state.quarter),quarter=quarters.includes(previous)?previous:quarters[0];
   Object.assign(state,{periodType:type,quarter:String(quarter),month:type==='month'?(state.month&&Math.ceil(Number(state.month)/3)===quarter?state.month:(quarter-1)*3+1):null,search:''});
  }
  render();
 });
 $('compare-select').addEventListener('change',()=>{if(state.view==='geral')state.homeCompare=$('compare-select').value;else state.compare=$('compare-select').value;state.formatNote='';render();});
 $('format-select').addEventListener('change',()=>{
  setFormat($('format-select').value);state.formatNote='';
  state.rankMetric='views';state.search='';
  render();
 });
 $('filters-reset').addEventListener('click',resetFilters);
 const setCollapsed=collapsed=>{$('filter-bar').dataset.collapsed=String(collapsed);$('filters-toggle').setAttribute('aria-expanded',String(!collapsed));};
 try{if(sessionStorage.getItem('metricas:filtros-recolhido')==='1')setCollapsed(true);}catch(error){}
 $('filters-toggle').addEventListener('click',()=>{const collapsed=$('filter-bar').dataset.collapsed!=='true';setCollapsed(collapsed);try{sessionStorage.setItem('metricas:filtros-recolhido',collapsed?'1':'0');}catch(error){}});
 $('btnReport').addEventListener('click',()=>{if(data)loadForAction(()=>openDialog('report',false));});
 $('btnExport').addEventListener('click',()=>{if(data)loadForAction(()=>openDialog('export',true));});
 $('content').addEventListener('click',event=>{const mode=event.target.closest('[data-mode]');if(mode){state.scope=mode.dataset.mode;state.rankMetric='views';render();return;}const action=event.target.closest('[data-action]')?.dataset.action;if(action==='back'){requestedReport=null;state.view=reportFromHome?'geral':'overview';render();$('btnReport').focus();return;}if(action==='limit'){state.limit=state.limit===5?10:5;render();}if(action==='print')strategicReportReady.then(()=>window.print());if(action==='csv'){const blob=new Blob([summaryCSV(summaryRows(),data.manifest.source)],{type:'text/csv;charset=utf-8'}),url=URL.createObjectURL(blob),a=document.createElement('a');a.href=url;a.download='unifesspa-historico-'+state.year+'-'+state.quarter+'.csv';a.click();setTimeout(()=>URL.revokeObjectURL(url),1000);}});
 source.base.then(bundle=>{
  data=bundle;
  Object.assign(state,initialPeriod());
  const wanted=typeof location!=='undefined'?initialFilters():{};
  applyFilters(wanted);
  if(facebookStorySource(state,data.manifest))state.metric='count';
  // E3 (D1): sem parâmetros (ou com ?vista=visao-geral) a página inicial é a Visão geral, mesmo que uma rede tenha sido lembrada na sessão.
  // Os atalhos de análise e relatórios são redirecionados por navegacao.js.
  const query=new URLSearchParams(location.search),home=query.get('vista')==='visao-geral'||(![...query.keys()].length&&location.hash!=='#strategic-analysis'&&location.hash!=='#audience');
  {const aba=query.get('aba')||(location.hash==='#audience'?'audiencia':'');if(abaValida(aba))state.tab=aba;}
  if(home){const c=PERIODOS.lerURL(location.search).comparar;Object.assign(state,{view:'geral',homeCompare:c||'anterior'});}
  if(!home&&wanted.rede!=='instagram'&&wanted.formato)setFormat(wanted.formato);
  render();
  if(!home&&wanted.rede==='instagram')selectNetwork('instagram',()=>{if(wanted.formato)setFormat(wanted.formato);});
 }).catch(error=>{$('content').innerHTML='<div class="panel empty"><strong>Não foi possível carregar a base histórica</strong>'+esc(error.message)+'. Sirva esta pasta por HTTP, conforme o README.</div>';});
}
return {createSource,FORMAT,formatLabel,contarRotulos,resumoPorFormato,GROUPS,addMetricoolQuarter,addMetaFeedFallback,addFacebookMetaViews,addFacebookViewsSupplement,addStoryObservations,addFacebookStoryObservations,coverageNote,valid,fmt,esc,safeURL,selectRecords,metricSum,ranking,monthly,distribution,commonQuarters,comparison,summaryCSV,validationNotes,validationBadge,validateBundle,civilToday,navigationPeriods,periodState,yearSelection,networkTabsHTML,periodStatusHTML,initialPeriod,periodOptions,uniqueRecords,isCollab,filterContent,metricValue,quarterMonthly,niceAxis,percentChange,individualMetricsHTML,reportMetric,reportModel,reportLabel,reportBars,reportMonthly,reportHighlights,reportDocument,historicalAsset,reportPoints,reportAxisLabel,mount};
});

