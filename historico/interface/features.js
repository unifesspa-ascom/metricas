(function(root,factory){const api=factory();if(typeof module==='object'&&module.exports)module.exports=api;else root.HistoricalFeatures=api;})(globalThis,function(){
'use strict';
// Recorte institucional: o painel considera apenas dados a partir de 1º/jan/2025. Sem limite superior:
// exercícios futuros entram automaticamente. Os arquivos anteriores permanecem no repositório, intactos.
const MIN_YEAR=2025,MIN_DATE=MIN_YEAR+'-01-01';
const inScope=period=>Number(String(period).slice(0,4))>=MIN_YEAR;
function applyTemporalCut(bundle){
 const out={...bundle};
 for(const group of ['facebook','instagram-posts','instagram-stories'])if(Array.isArray(bundle[group]?.records))out[group]={...bundle[group],records:bundle[group].records.filter(r=>Number(r.year)>=MIN_YEAR&&String(r.date)>=MIN_DATE)};
 if(bundle.summary&&Array.isArray(bundle.summary.periods))out.summary={...bundle.summary,periods:bundle.summary.periods.filter(p=>inScope(p.period??p.year))};
 if(bundle.validation&&Array.isArray(bundle.validation.checks))out.validation={...bundle.validation,checks:bundle.validation.checks.filter(c=>inScope(c.period))};
 if(bundle.manifest){
  const m={...bundle.manifest};
  if(Array.isArray(m.periods))m.periods=m.periods.filter(inScope);
  if(Array.isArray(m.historicalPeriods))m.historicalPeriods=m.historicalPeriods.filter(inScope);
  if(m.record_counts)m.record_counts=Object.fromEntries(Object.entries(m.record_counts).map(([g,n])=>[g,Array.isArray(out[g]?.records)?out[g].records.length:n]));
  if(out.validation&&Array.isArray(out.validation.checks)){const c=out.validation.checks;m.validation={...m.validation,checks:c.length,matched:c.filter(x=>x.status==='match').length,divergences:c.filter(x=>x.status==='divergence').length,unavailable:c.filter(x=>x.status==='unavailable').length};}
  out.manifest=m;
 }
 return out;
}
function integer(value,min,max,name){const n=typeof value==='number'?value:/^\d+$/.test(value||'')?Number(value):NaN;if(!Number.isInteger(n)||n<min||n>max)throw Error('Seleção inválida: '+name);return n;}
function config(input){const year=integer(input.year,MIN_YEAR,2100,'ano'),periodType=input.periodType||'quarter';if(!['month','quarter','year'].includes(periodType))throw Error('Período inválido.');const network=input.network||'both';if(!['both','facebook','instagram'].includes(network))throw Error('Rede inválida.');const month=periodType==='month'?integer(input.month,1,12,'mês'):null,quarter=periodType==='year'?null:periodType==='month'?Math.ceil(month/3):integer(input.quarter,1,4,'trimestre');return {year,periodType,month,quarter,network};}
function range(input){const c=config(input),startMonth=c.periodType==='year'?1:c.periodType==='month'?c.month:(c.quarter-1)*3+1,endMonth=c.periodType==='year'?12:c.periodType==='month'?c.month:c.quarter*3;return {start:c.year+'-'+String(startMonth).padStart(2,'0')+'-01',end:new Date(Date.UTC(c.year,endMonth,0)).toISOString().slice(0,10)};}
function select(rows,input){const c=config(input),r=range(c),seen=new Set();return rows.filter(row=>{if(!row||typeof row.id!=='string'||!/^\d{4}-\d{2}-\d{2}$/.test(row.date||''))return false;const d=new Date(row.date+'T00:00:00Z');if(!Number.isFinite(+d)||d.toISOString().slice(0,10)!==row.date||row.date<r.start||row.date>r.end||c.network!=='both'&&row.network!==c.network)return false;const key=row.network+':'+row.id;if(seen.has(key))return false;seen.add(key);return true;});}
function timeline(rows,metric,state,sum){const r=range({...state,network:state.network==='all'?'both':state.network}),days=Number(r.end.slice(8));return Array.from({length:days},(_,i)=>{const date=r.start.slice(0,8)+String(i+1).padStart(2,'0'),selected=rows.filter(row=>row.date===date);return {date,month:date.slice(0,7),label:String(i+1),...(selected.length?sum(selected,metric):{value:null,known:0,total:0,partial:true}),count:selected.length};});}
function periodState(state,manifest,today){const r=range({...state,network:state.network==='all'?'both':state.network});return {...r,today,status:today<r.start?'future':today>r.end?'historical':'current',hasSourcePeriod:state.periodType==='year'?annualQuarters(manifest,state.year).length>0:manifest.periods.includes(String(state.year)+' Q'+Math.ceil(Number(r.start.slice(5,7))/3)),lastCollectionAt:null};}
function periodText(input){const c=config(input),months=['janeiro','fevereiro','março','abril','maio','junho','julho','agosto','setembro','outubro','novembro','dezembro'];return c.periodType==='year'?'Relatório anual de '+c.year:c.periodType==='month'?months[c.month-1]+' de '+c.year:c.quarter+'º trimestre de '+c.year;}
function annualQuarters(manifest,year){
 return (manifest.historicalPeriods??manifest.periods).filter(period=>period.startsWith(year+' Q')).map(period=>Number(period.at(-1))).sort((a,b)=>a-b);
}
function prepareRows(data,input){
 const rows=select([...data.facebook.records,...data['instagram-posts'].records,...data['instagram-stories'].records],input);
 if(input.periodType!=='year')return rows;
 const quarters=annualQuarters(data.manifest,input.year);
 return rows.filter(row=>quarters.includes(Math.ceil(Number(row.date.slice(5,7))/3)));
}
function suggestedAnalysis(data,input,api){const c=config(input),rows=prepareRows(data,c),networks=c.network==='both'?['facebook','instagram']:[c.network],number=n=>n.toLocaleString('pt-BR');return networks.map(network=>{const list=rows.filter(r=>r.network===network),name=network==='facebook'?'Facebook':'Instagram';if(!list.length)return name+': não há registros disponíveis para '+periodText(c)+'.';const groups=network==='facebook'?(list.some(r=>r.format==='story')?[{name:'feed e reels',rows:list.filter(r=>r.format!=='story')},{name:'stories',rows:list.filter(r=>r.format==='story')}]:[{name:'publicações',rows:list}]):[{name:'feed',rows:list.filter(r=>r.group==='instagram-posts')},{name:'stories',rows:list.filter(r=>r.group==='instagram-stories')}];let text=name+' — '+periodText(c)+': '+number(list.length)+' postagens registradas.';if(network==='instagram'||groups.length===2)text+=' Feed: '+(groups[0].rows.length?number(groups[0].rows.length):'n/d')+'; stories: '+(groups[1].rows.length?number(groups[1].rows.length):'n/d')+'.';for(const group of groups){if(!group.rows.length)continue;const result=api.metricSum(group.rows,'views');text+=' Visualizações acumuladas de '+group.name+': '+(result.value===null?'n/d':number(result.value))+(result.value!==null&&result.partial?' (soma parcial; '+result.known+'/'+result.total+' registros com valor)':'')+'.';}return text;}).join('\n\n');}
function analysisHTML(text){if(typeof text!=='string'||!text.trim())return '';const escaped=text.replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;').replace(/"/g,'&quot;');return '<section class="pdf-analysis" aria-labelledby="pdf-analysis-title"><h2 id="pdf-analysis-title">Análise dos resultados</h2><div class="pdf-analysis-text">'+escaped+'</div></section>';}
function reportBundle(data,input,api,rankings={}){const c=config(input),rows=prepareRows(data,c),networks=c.network==='both'?['facebook','instagram']:[c.network];return '<div class="report-actions"><button class="button" data-action="back">Voltar ao painel</button> <button class="button primary" data-action="print"'+(rows.length?'':' disabled')+'>Salvar PDF / Imprimir</button></div><div class="pdf-bundle">'+networks.map((network,index)=>{const state={...c,year:String(c.year),quarter:String(c.quarter),network,scope:'all',format:'all',collab:false,metric:network==='facebook'?'views':'count',rankMetric:rankings[network]||'views'},html=api.reportDocument(rows.filter(r=>r.network===network),state,data.manifest,{continuation:index>0});return html.slice(html.indexOf('<div class="pdf-report"'));}).join('')+analysisHTML(input.analysis)+'</div>';}
return {MIN_YEAR,inScope,applyTemporalCut,annualQuarters,suggestedAnalysis,analysisHTML,config,range,select,timeline,periodState,periodText,prepareRows,reportBundle};
});

