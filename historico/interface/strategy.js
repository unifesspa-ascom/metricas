/* Separate observed Metricool series from publication inventory and RGI. */
(function(root){
'use strict';
const num=v=>typeof v==='number'&&Number.isFinite(v)&&v>=0;
const integer=v=>Number.isSafeInteger(v)&&v>=0;
const safeDate=v=>typeof v==='string'&&/^\d{4}-\d{2}-\d{2}$/.test(v)&&Number.isFinite(Date.parse(v+'T00:00:00Z'))&&new Date(v+'T00:00:00Z').toISOString().slice(0,10)===v;
const f=(v,d=0)=>v===null||v===undefined?'n/d':new Intl.NumberFormat('pt-BR',{maximumFractionDigits:d}).format(v);
const range=(year,q,month)=>({start:year+'-'+String(month||(q-1)*3+1).padStart(2,'0')+'-01',end:new Date(Date.UTC(year,month||q*3,0)).toISOString().slice(0,10)});
const validDoc=d=>d?.schema_version===1&&d.source==='Metricool'&&d.records&&typeof d.records==='object';
function rows(docs,key,period){
 const out=new Map();for(const doc of docs){if(!validDoc(doc)||!Array.isArray(doc.records[key]))continue;
  for(const r of doc.records[key]){if(!safeDate(r.date)||r.date<period.start||r.date>period.end||!r.metrics||typeof r.metrics!=='object')continue;
   const k=r.id??r.date;if(typeof k!=='string')continue;const previous=out.get(k);
   if(previous&&previous.date!==r.date)continue;
   const metrics={...previous?.metrics};for(const [name,v] of Object.entries(r.metrics))if(num(v))metrics[name]=v;
   out.set(k,{...previous,...r,metrics});
  }
 }return [...out.values()].sort((a,b)=>a.date.localeCompare(b.date));
}
const agg=(rs,k)=>{const values=rs.map(r=>r.metrics[k]).filter(integer);return {value:values.length?values.reduce((a,b)=>a+b,0):null,known:values.length,total:rs.length};};
const count=(rs,k)=>rs.filter(r=>num(r.metrics[k])).length;
function summary(docs,network,period){
 const ig=network==='instagram',daily=rows(docs,ig?'igDaily':'fbDaily',period),posts=rows(docs,ig?'igPost':'fbPost',period),reels=ig?rows(docs,'igReels',period):[];
 const views=ig?'IGEV05':'FBEV49',reach=ig?'IGEV06':null;
 return {daily,posts,reels,views:agg(daily,views),reachDays:reach?count(daily,reach):0,pageViews:ig?null:agg(daily,'FBEV03'),follows:ig?agg(posts,'IGPO29'):null,skipCount:count(reels,'IGRE30'),watchCount:count(reels,'IGRE24'),reposts:agg(reels,'IGRE29'),linkClicks:ig?null:agg(posts,'FBPO09'),reactions:ig?[]:['FBPO26','FBPO27','FBPO28','FBPO29','FBPO30','FBPO31'].map(k=>agg(posts,k))};
}
function demographic(doc){
 if(!validDoc(doc)||!Array.isArray(doc.records))return null;
 const ages=new Map(),gender=new Map(),seen=new Set();let total=0;
 for(const r of doc.records){if(!/^\d{2}(?:-\d{2}|\+)$/.test(r.age)||!['F','M','U'].includes(r.gender)||!integer(r.count))return null;
  const key=r.age+':'+r.gender;if(seen.has(key))return null;seen.add(key);ages.set(r.age,(ages.get(r.age)||0)+r.count);gender.set(r.gender,(gender.get(r.gender)||0)+r.count);total+=r.count;
 }
 return total>0?{total,ages:[...ages].sort((a,b)=>a[0].localeCompare(b[0])),gender:[...gender],date:doc.collected_on}:null;
}
function collabCount(docs,period){
 let ids=new Set(),available=false;
 for(const d of docs){if(!validDoc(d)||d.connector!=='CL'||!Array.isArray(d.records))continue;available=true;
  for(const r of d.records)if(typeof r.id==='string'&&safeDate(r.date)&&r.date>=period.start&&r.date<=period.end)ids.add(r.id);
 }return available&&ids.size?ids.size:null;
}
if(typeof module!=='undefined'&&module.exports){module.exports={summary,demographic,range,collabCount};return;}
const el=(tag,cls,t)=>{const n=document.createElement(tag);if(cls)n.className=cls;if(t!==undefined)n.textContent=t;return n;};
const date=v=>safeDate(v)?v.split('-').reverse().join('/'):'n/d';
const cache=new Map();
// E6: só pede ao servidor o que consta do catálogo (sem 404 esperados); sem catálogo confiável, comportamento anterior.
const load=path=>{if(!cache.has(path))cache.set(path,(typeof CATALOGO==='undefined'?Promise.resolve(true):CATALOGO.carregar().then(c=>CATALOGO.permitido(c,path,new Date()))).then(ok=>ok?fetch(path,{cache:'no-cache'}).then(r=>r.ok?r.json():null):null).catch(()=>null));return cache.get(path);};
const quarterFile=(y,q)=>load('historico/data/metricool-strategy-'+y+'-q'+q+'.json');
const collabFile=(y,q)=>load('historico/data/metricool-collabs-'+y+'-q'+q+'.json');
const demoFile=(y,m)=>load('historico/data/metricool-demographics-'+y+'-'+String(m).padStart(2,'0')+'.json');
const labelNetwork=n=>n==='instagram'?'Instagram':'Facebook';
function table(headers,values){
 const wrap=el('div','strategy-scroll'),t=el('table','account-table'),tr=el('tr');for(const k of headers){let th=el('th','',k);th.scope='col';tr.append(th);}const head=el('thead');head.append(tr);t.append(head);
 const body=el('tbody');for(const vs of values){const row=el('tr');for(let v of vs){const td=el('td');if(v instanceof Node)td.append(v);else td.textContent=v;row.append(td);}body.append(row);}t.append(body);wrap.append(t);return wrap;
}
function publication(r){
 const url=typeof r.url==='string'?r.url:'';
 if(!/^https:\/\/(?:www\.)?(?:instagram\.com\/(?:p|reel|tv)\/[\w-]+\/?|facebook\.com\/[\w/.-]+)$/.test(url))return r.id;
 const link=el('a','','Abrir publicação');link.href=url;link.target='_blank';link.rel='noopener noreferrer';return link;
}
const detail=(title,body)=>{const d=el('details','strategy-detail');d.append(el('summary','',title),body);return d;};
function metricRows(s,n,collabs=null){
 const val=(label,a,unit)=>[label,f(a.value),a.known+' '+unit+' com valor'];
 let rows=[val('Visualizações do conteúdo da conta',s.views,'dias')];
 if(n==='instagram'){
  rows.push(['Alcance diário',s.reachDays?f(s.reachDays)+' dias':'n/d','Não somável entre dias'],val('Seguidores atribuídos a posts do feed',s.follows,'posts'),['Reels com taxa de abandono',s.skipCount?f(s.skipCount):'n/d','Observações por publicação'],val('Repostagens de reels',s.reposts,'reels'));
  if(collabs!==null)rows.push(['Publicações colaborativas observadas',f(collabs),'Inventário separado, não somado ao feed/RGI']);
 }else rows.push(val('Visualizações da página',s.pageViews,'dias'),val('Cliques em links de posts',s.linkClicks,'posts'));
 return rows;
}
function demographicPanel(doc){
 const d=demographic(doc);if(!d)return null;
 const panel=el('article','strategy-demography');panel.append(el('h3','','Idade e gênero dos seguidores'),el('p','method-note','Retrato Metricool · '+date(d.date)+' · '+f(d.total)+' na base demográfica (não é o total de seguidores).'));
 const groups=el('div','strategy-demography-grid');
 for(const [name,items] of [['Faixa etária',d.ages],['Gênero',d.gender.map(([g,v])=>[({F:'Feminino',M:'Masculino',U:'Não informado'})[g],v])]]){
  const group=el('div');group.append(el('h4','',name));
  for(const [key,value] of items){const line=el('div','strategy-bar-row'),label=el('span','',key),bar=el('span','strategy-bar'),fill=el('span','strategy-bar-fill');fill.style.width=(100*value/d.total).toFixed(2)+'%';bar.append(fill);bar.setAttribute('aria-hidden','true');line.append(label,bar,el('strong','',f(100*value/d.total,1)+'%'));group.append(line);}groups.append(group);
 }panel.append(groups);return panel;
}
function drawDaily(s,n,period){
 const k=n==='instagram'?'IGEV05':'FBEV49',r=s.daily.filter(x=>integer(x.metrics[k])),container=el('div','strategy-daily');
 if(!r.length)return null;const max=Math.max(1,...r.map(x=>x.metrics[k]));const grid=el('div','strategy-daily-bars');grid.setAttribute('aria-label','Visualizações diárias da conta; escala desde zero');
 const days=new Map(r.map(x=>[x.date,x.metrics[k]]));for(let t=Date.parse(period.start+'T00:00:00Z');t<=Date.parse(period.end+'T00:00:00Z');t+=86400000){const day=new Date(t).toISOString().slice(0,10),value=days.get(day);const bar=el('span',value===undefined?'strategy-day missing':'strategy-day');bar.style.height=(value===undefined?0:Math.max(1,value/max*100))+'%';bar.title=date(day)+' · '+f(value)+' visualizações';grid.append(bar);}
 container.append(el('h3','','Visualizações diárias da conta'),el('p','method-note','Escala a partir de zero · Máximo '+f(max)+' · Dias sem dados ficam vazios.'),grid,el('p','method-note',date(period.start)+' – '+date(period.end)),detail('Consultar série diária',table(n==='instagram'?['Data','Visualizações','Alcance diário']:['Data','Visualizações de conteúdo','Visualizações da página'],s.daily.map(row=>[date(row.date),f(row.metrics[k]),f(row.metrics[n==='instagram'?'IGEV06':'FBEV03'])]))));return container;
}
function mount(){
 const section=document.getElementById('strategic-analysis'),content=document.getElementById('content');if(!section||!content)return;
 let run=0;async function render(){const token=++run,n=document.body.dataset.network,y=Number(document.getElementById('year-select')?.value),q=Number(document.getElementById('period-select')?.value),m=Number(document.getElementById('month-select')?.value)||null;
  if(document.body.dataset.view!=='overview'||!['instagram','facebook'].includes(n)||!y||y<2025||q<1||q>4){section.hidden=true;return;}
  const p=range(y,q,m),months=m?[m]:[q*3,q*3-1,q*3-2],demographics=n==='instagram'?Promise.all(months.map(x=>demoFile(y,x))):Promise.resolve([]);
  const [doc,demos,collabs]=await Promise.all([quarterFile(y,q),demographics,n==='instagram'?collabFile(y,q):null]);if(token!==run)return;
  const s=summary([doc],n,p),cards=el('div','account-grid');for(const [label,value,note] of metricRows(s,n,collabCount([collabs],p))){const card=el('article','stat-card');card.append(el('div','stat-title',label),el('div','stat-value',value),el('div','stat-caption',note));cards.append(card);}
  section.replaceChildren(el('h2','','Análise estratégica'),el('p','method-note',doc?'Metricool · consulta '+date(doc.collected_on)+' · Dados observados, sujeitos a lacunas. Métricas de conta não são somadas às de postagens.':'Sem carga complementar disponível para este período; n/d não é zero.'),cards);
  const daily=drawDaily(s,n,p);if(daily)section.append(daily);
  if(n==='instagram'){
   const rank=s.posts.filter(x=>integer(x.metrics.IGPO29)).sort((a,b)=>b.metrics.IGPO29-a.metrics.IGPO29);
   if(rank.length)section.append(detail('Seguidores conquistados por publicação · '+rank.length+' posts observados',table(['Data','Seguidores','Publicação'],rank.map(r=>[date(r.date),f(r.metrics.IGPO29),publication(r)]))));
   if(s.reels.length)section.append(detail('Desempenho dos reels · '+s.reels.length+' registros',table(['Data','Tempo médio (valor da fonte)','Abandono (%)','Visualização >3s (%)','Reposts','Publicação'],s.reels.slice().reverse().map(r=>[date(r.date),f(r.metrics.IGRE24,3),f(r.metrics.IGRE30,2),f(r.metrics.IGRE28,2),f(r.metrics.IGRE29),publication(r)]))));
   const tags=validDoc(doc)&&Array.isArray(doc.records.hashtags)?doc.records.hashtags:[];if(!m&&tags.length){let sorted=tags.filter(r=>typeof r.tag==='string'&&num(r.metrics?.IGHT06)).sort((a,b)=>b.metrics.IGHT06-a.metrics.IGHT06);section.append(detail('Hashtags · '+sorted.length+' encontradas no trimestre',table(['Hashtag','Posts','Visualizações reportadas'],sorted.map(r=>[r.tag,f(r.metrics.IGHT03),f(r.metrics.IGHT06)]))),el('p','method-note','Hashtags: resultado associado a posts do feed, não demonstra impacto causal; valores não somáveis. O filtro mensal não usa a consulta trimestral.'));}
   const demographicView=demographicPanel(demos.find(d=>demographic(d)));if(demographicView)section.append(demographicView);
  }else if(s.posts.length){section.append(detail('Reações por tipo · publicações observadas',table(['Reação','Total','Cobertura'],['Curtir','Amei','Uau','Haha','Triste','Grr'].map((label,i)=>[label,f(s.reactions[i].value),s.reactions[i].known+'/'+s.reactions[i].total]))));}
  section.hidden=false;
 }
 new MutationObserver(render).observe(content,{childList:true});render();
}
async function appendReport(config,allowedQuarters,container){
 const bundle=container.querySelector('.pdf-bundle');if(!bundle)return;
 const qs=config.periodType==='year'?allowedQuarters:[config.quarter],p=config.periodType==='year'?{start:config.year+'-01-01',end:config.year+'-12-31'}:range(config.year,config.quarter,config.month);
 const [docs,collabs]=await Promise.all([Promise.all(qs.map(q=>quarterFile(config.year,q))),Promise.all(qs.map(q=>collabFile(config.year,q)))]);
 if(container.querySelector('.pdf-bundle')!==bundle)return;
 bundle.querySelector('.strategy-report')?.remove();
 if(!docs.some(validDoc)&&!collabs.some(validDoc))return;
 const annex=el('section','strategy-report');annex.append(el('h2','','Anexo · Métricas complementares'),el('p','method-note','Metricool · observações parciais no período selecionado, sem alterações no indicador RGI. Totais da conta, publicações e colaborações são séries distintas.'));
 for(const n of config.network==='both'?['facebook','instagram']:[config.network]){
  const s=summary(docs,n,p);annex.append(el('h3','',labelNetwork(n)),table(['Indicador','Valor observado','Cobertura / método'],metricRows(s,n,n==='instagram'?collabCount(collabs,p):null)));
 }
 bundle.append(annex);
}
root.StrategicMetrics={appendReport};
if(document.readyState==='loading')document.addEventListener('DOMContentLoaded',mount);else mount();
})(typeof globalThis!=='undefined'?globalThis:this);
