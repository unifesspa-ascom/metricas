/* Account observations: never merge unlike counters or interpret missing as zero. */
(function(root){
'use strict';
const valid=v=>Number.isSafeInteger(v)&&v>=0;
const dates=(rs,key,range)=>rs.filter(r=>r.date>=range.start&&r.date<=range.end&&valid(r[key])).sort((a,b)=>a.date.localeCompare(b.date));
const day=(y,m,d)=>[y,String(m).padStart(2,'0'),String(d).padStart(2,'0')].join('-');
function range(year,quarter,month){
 const first=month||(quarter-1)*3+1,last=month||quarter*3;
 return {start:day(year,first,1),end:day(year,last,new Date(Date.UTC(year,last,0)).getUTCDate())};
}
function summarise(recovery,direct,net,period,ongoing){
 const data=id=>recovery?.datasets?.find(d=>d.id===id)?.records||[];
 const fb=net==='facebook',fields=fb?['FBEV17','FBEV47','FBEV48']:['IGEV01','IGEV43','IGEV44'];
 const map=new Map();
 for(const row of [...data(fb?'mc-facebook':'mc-instagram'),...(ongoing?.source==='Metricool'&&ongoing?.schema_version===1&&Array.isArray(ongoing?.records?.[net])?ongoing.records[net]:[])]){
  if(!/^\d{4}-\d{2}-\d{2}$/.test(row.date))continue;
  const r=map.get(row.date)||{date:row.date};
  for(const k of fields)if(valid(row[k]))r[k]=row[k];
  map.set(row.date,r);
 }
 const mc=[...map.values()],sm=fb?dates(data('sm-fb-followers'),'page_followers',period):[];
 const history=sm.length?sm:dates(mc,fields[0],period),key=sm.length?'page_followers':fields[0];
 const snapshot=dates((direct?.observations||[]).map(o=>({date:o.date,value:o.networks?.[net]?.followers_count})), 'value',period);
 const describe=(rows,k,source)=>({value:rows.at(-1)?.[k]??null,first:rows[0]?.date,last:rows.at(-1)?.date,days:rows.length,delta:rows.length>1?rows.at(-1)[k]-rows[0][k]:null,source});
 const aggregate=(rows,k)=>({value:rows.length?rows.reduce((sum,r)=>sum+r[k],0):null,days:rows.length});
 const gains=dates(mc,fields[1],period),losses=dates(mc,fields[2],period),both=gains.filter(r=>valid(r[fields[2]]));
 const account=fb?data('sm-fb-account'):data('sm-ig-account');
 const viewsKey=fb?'page_media_view':'profile_views';
 const visits=fb?aggregate(dates(account,'page_views_total',period),'page_views_total'):null;
 const reels=fb?[]:(recovery?.reels?.records||[]).filter(r=>r.date>=period.start&&r.date<=period.end);
 return {history:describe(history,key,sm.length?'Supermetrics':'Metricool'),direct:describe(snapshot,'value','Meta Graph API'),gains:aggregate(gains,fields[1]),losses:aggregate(losses,fields[2]),balance:{value:both.length?both.reduce((sum,r)=>sum+r[fields[1]]-r[fields[2]],0):null,days:both.length},views:aggregate(dates(account,viewsKey,period),viewsKey),visits,reels};
}
function collabRows(doc,period){
 if(doc?.schema_version!==1||doc.source!=='Metricool'||doc.connector!=='CL'||!Array.isArray(doc.records))return [];
 const ids=new Set(),links=new Set(),rows=[];
 for(const r of doc.records){
  const link=typeof r.url==='string'?r.url.match(/^https:\/\/www\.instagram\.com\/(?:p|reel)\/([A-Za-z0-9_-]+)\/?$/):null;
  if(!link||typeof r.id!=='string'||!/^\d+$/.test(r.id)||!/^\d{4}-\d{2}-\d{2}$/.test(r.date)||r.date<period.start||r.date>period.end||ids.has(r.id)||links.has(link[1]))continue;
  ids.add(r.id);links.add(link[1]);rows.push(r);
 }
 return rows.sort((a,b)=>b.date.localeCompare(a.date));
}
root.AccountMetrics={summarise,range,collabRows};
if(typeof module!=='undefined'&&module.exports){module.exports={summarise,range,collabRows};return;}
const fmt=v=>v===null?'n/d':new Intl.NumberFormat('pt-BR').format(v);
const date=v=>v?v.split('-').reverse().join('/'):'';
const el=(tag,cls,txt)=>{const n=document.createElement(tag);if(cls)n.className=cls;if(txt!==undefined)n.textContent=txt;return n;};
const fetchJSON=async path=>{try{const r=await fetch(path,{cache:'no-cache'});return r.ok?await r.json():null;}catch{return null;}};
function mount(){
 const target=document.getElementById('account-metrics'),content=document.getElementById('content');if(!target||!content)return;
 const base=Promise.all([fetchJSON('historico/data/account-recovery-2024-2026.json'),fetchJSON('dados/contas.json')]);
 const quarters=new Map();let token=0;
 async function render(){
  const run=++token,net=document.body.dataset.network,year=Number(document.getElementById('year-select')?.value),q=Number(document.getElementById('period-select')?.value),month=Number(document.getElementById('month-select')?.value)||null;
  if(document.body.dataset.view!=='overview'||!['facebook','instagram'].includes(net)||!year||year<2025||q<1||q>4){target.hidden=true;return;}
  const key=year+'-q'+q;if(!quarters.has(key))quarters.set(key,fetchJSON('historico/data/metricool-account-'+key+'.json'));
  const [[recovery,direct],ongoing,collabs]=await Promise.all([base,quarters.get(key),net==='instagram'?fetchJSON('historico/data/metricool-collabs-'+key+'.json'):null]);if(run!==token)return;
  const s=summarise(recovery,direct,net,range(year,q,month),ongoing);
  const head=el('div','section-top');head.append(el('h2','','Evolução da conta'));
  const cards=el('div','account-grid');
  const card=(label,value,note)=>{const a=el('article','stat-card');a.append(el('div','stat-title',label),el('div','stat-value',fmt(value)),el('div','stat-caption',note));cards.append(a);};
  const span=x=>x.days?x.source+' · '+date(x.last)+(x.delta!==null?' · variação '+(x.delta>0?'+':'')+fmt(x.delta)+' desde '+date(x.first):''):'Sem observações no período';
  card('Seguidores · histórico',s.history.value,span(s.history));
  card('Seguidores · Meta direta',s.direct.value,span(s.direct));
  for(const [label,x] of [['Seguidores ganhos',s.gains],['Seguidores perdidos',s.losses],['Saldo em dias comparáveis',s.balance]])card(label,x.value,'Metricool · '+x.days+' dias com valor');
  if(s.views.days)card('Visualizações da conta',s.views.value,'Supermetrics · soma diária · '+s.views.days+' dias observados');
  if(s.visits?.days)card('Visualizações da página',s.visits.value,'Supermetrics · soma diária · '+s.visits.days+' dias observados');
  const note=el('p','method-note','n/d = indisponível, não zero. Ganhos e perdas podem ter coberturas diferentes; o saldo considera apenas dias com ambos. Totais de seguidores são observações de fontes separadas, não somáveis. Métricas de conta não equivalem às métricas acumuladas por postagem.');
  target.replaceChildren(head,cards,note);
  if(s.reels.length){
   const details=el('details','account-reels');details.append(el('summary','', 'Reels: taxa de abandono e tempo médio assistido ('+s.reels.length+' com dados)'));
   const table=el('table','account-table'),thead=el('thead'),tr=el('tr');
   for(const name of ['Publicado em','ID Meta','Taxa de abandono','Tempo médio assistido'])tr.append(el('th','',name));thead.append(tr);table.append(thead);
   const tb=el('tbody');for(const r of s.reels){const row=el('tr');for(const v of [date(r.date),r.id,r.skip_rate==null?'n/d':fmt(r.skip_rate)+'%',r.average_watch_time_reported||'n/d'])row.append(el('td','',v));tb.append(row);}table.append(tb);
   const scroll=el('div','account-scroll');scroll.tabIndex=0;scroll.setAttribute('role','region');scroll.setAttribute('aria-label','Reels com métrica recuperada');scroll.append(table);details.append(el('p','method-note','Supermetrics · somente reels com métrica recuperada; tempo no formato retornado pela fonte. Não representa todos os reels.'),scroll);target.append(details);
  }
  if(net==='instagram'){
   const rows=collabRows(collabs,range(year,q,month));
   const section=el('section','account-collabs');section.append(el('h2','','Publicações colaborativas'));
   const info=el('p','method-note',rows.length?rows.length+' publicações observadas · Metricool · dados separados do feed e RGI. Contadores compartilhados; não somar aos posts próprios.':'Nenhum registro disponível para a seleção. Isso não comprova ausência de colaborações.');
   section.append(info);
   if(rows.length){
    const details=el('details','account-reels');details.append(el('summary','','Consultar publicações e métricas'));
    const table=el('table','account-table'),thead=el('thead'),tr=el('tr');
    for(const label of ['Data','Perfil','Tipo','Visualizações','Curtidas','Comentários','Reposts','Salvamentos','Compartilhamentos','Publicação'])tr.append(el('th','',label));thead.append(tr);table.append(thead);
    const body=el('tbody');for(const r of rows){
     const row=el('tr'),metrics=r.metrics||{};
     const kinds={POST_CAROUSEL:'Carrossel',POST_IMAGE:'Imagem',REEL:'Reel',POST_VIDEO:'Vídeo'};
     const values=[date(r.date),r.collaborator||'n/d',kinds[r.type]||r.type||'n/d',...['views','likes','comments','reposts','saved','shares'].map(k=>fmt(valid(metrics[k])?metrics[k]:null))];
     for(const value of values)row.append(el('td','',value));
     const td=el('td'),link=el('a','','Abrir');link.href=r.url;link.target='_blank';link.rel='noopener noreferrer';td.append(link);row.append(td);body.append(row);
    }
    table.append(body);const scroll=el('div','account-scroll');scroll.tabIndex=0;scroll.setAttribute('role','region');scroll.setAttribute('aria-label','Colaborações do período');scroll.append(table);details.append(scroll);section.append(details);
   }
   target.append(section);
  }
  target.hidden=false;
 }
 // Main dashboard replaces #content after every successful filter update.
 new MutationObserver(render).observe(content,{childList:true});
 render();
}
if(document.readyState==='loading')document.addEventListener('DOMContentLoaded',mount);else mount();
})(typeof globalThis!=='undefined'?globalThis:this);
