(function(root){
'use strict';
const names={facebook:'Facebook',instagram:'Instagram'},formats={image:'Imagem',carousel:'Carrossel',reel:'Reel',video:'Vídeo',album:'Álbum',link:'Link',text:'Texto',story:'Story',unknown:'Não informado'};
const sources={historico:'Planilha consolidada',metricool:'Metricool · feed e reels',meta_posts:'Meta · feed e reels observados',meta_stories:'Meta · stories observados',metricool_stories:'Metricool · stories complementares',metricool_facebook_stories:'Metricool · stories do Facebook'};
const fmt=n=>n.toLocaleString('pt-BR'),esc=v=>String(v??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const date=v=>v?new Intl.DateTimeFormat('pt-BR',{timeZone:'America/Sao_Paulo',dateStyle:'short'}).format(new Date(v.length===10?v+'T12:00:00-03:00':v)):'n/d';
function validate(item){
 const s=item.resumo;if(!s||s.schema_version!==1||s.ano!==item.ano||!Array.isArray(s.registros)||!Array.isArray(s.cobertura))throw Error('Resumo incompatível');
 const seen=new Set();for(const r of s.registros){const key=[r.trimestre,r.rede,r.formato,r.fonte].join('|');if(seen.has(key)||![1,2,3,4].includes(r.trimestre)||!Object.hasOwn(names,r.rede)||!Object.hasOwn(formats,r.formato)||!Object.hasOwn(sources,r.fonte)||!Number.isSafeInteger(r.quantidade)||r.quantidade<=0)throw Error('Registro incompatível');seen.add(key);}
 return s;
}
function aggregate(rows){
 const grouped=new Map();for(const r of rows){const k=r.rede+'|'+r.formato;let a=grouped.get(k)||{rede:r.rede,formato:r.formato,q:[null,null,null,null],total:0};const i=r.trimestre-1;a.q[i]=(a.q[i]??0)+r.quantidade;a.total+=r.quantidade;grouped.set(k,a);}
 return [...grouped.values()].sort((a,b)=>a.rede.localeCompare(b.rede)||a.formato.localeCompare(b.formato));
}
function fields(s){
 const byNetwork=Object.keys(names).map(n=>{const rows=s.registros.filter(r=>r.rede===n);return names[n]+': '+(rows.length?fmt(rows.reduce((a,r)=>a+r.quantidade,0))+' registros observados':'n/d (sem registros disponíveis)');}).join('; ');
 return [
 ['G7','Resultado anual','', 'Aguardando validação da ficha do IN.PDI.82 e dos demais canais.'],
 ['H7','Meta 2026','','Preencher somente se houver meta formal validada.'],
 ['K7','Situação sugerida','Em apuração',''],
 ['L7','Fonte e data-base','Painel de métricas da ASCOM; planilha histórica consolidada e coletas Metricool/Meta, exercício '+s.ano+'. https://unifesspa-ascom.github.io/metricas/rgi.html',''],
 ['M7','Recorte aplicado','Redes sociais institucionais (Facebook e Instagram), ano '+s.ano+'. '+byNetwork+'.',''],
 ['O7','Descrição e método de coleta',s.metodologia+' Os registros são discriminados por canal, formato e trimestre.','']
 ];
}
function csvCell(v){let x=String(v??'');if(/^[=+@-]/.test(x))x="'"+x;return '"'+x.replaceAll('"','""')+'"';}
function csv(s){return '\ufeff'+[['Ano','Trimestre','Rede','Formato','Fonte','Registros observados'],...s.registros.map(r=>[s.ano,r.trimestre,names[r.rede],formats[r.formato],sources[r.fonte],r.quantidade])].map(r=>r.map(csvCell).join(';')).join('\r\n');}
if(typeof module==='object'&&module.exports){module.exports={validate,aggregate,fields,csv};return;}
const $=id=>document.getElementById(id);let data=[],current=null;
function render(){
 const item=data.find(x=>x.ano===Number($('rgi-year').value));if(!item)return;current=validate(item);
 const s=current,rows=aggregate(s.registros),sum=network=>s.registros.filter(r=>!network||r.rede===network).reduce((a,r)=>a+r.quantidade,0);
 const recorded=network=>s.registros.some(r=>r.rede===network);
 const total=s.registros.length?fmt(sum()):'n/d';
 const cell=n=>n===null?'—':fmt(n);
 const section=(heading,body)=>'<section class="rgi-section"><h3>'+heading+'</h3>'+body+'</section>';
 $('rgi-status').innerHTML='<strong>Base Supabase conectada</strong> · Sincronizada em '+esc(date(item.sincronizado_em))+' · Exercício '+s.ano+' · Resultado institucional em apuração.';
 $('rgi-output').innerHTML='<div class="rgi-summary">'+[
 ['Total de registros observados',total,'Não equivale ao resultado do IN.PDI.82'],
 ['Instagram',recorded('instagram')?fmt(sum('instagram')):'n/d','Todos os formatos disponíveis'],
 ['Facebook',recorded('facebook')?fmt(sum('facebook')):'n/d','Todos os formatos disponíveis']
 ].map(([l,v,d])=>'<article class="rgi-kpi"><h3>'+l+'</h3><strong>'+v+'</strong><p>'+d+'</p></article>').join('')+'</div>'+
 section('Publicações por rede e formato','<p>Contagem de registros localizados no exercício. O traço indica ausência de registros na base, não necessariamente ausência de publicações.</p><div class="rgi-table-wrap" tabindex="0" role="region" aria-label="Tabela de publicações por rede e formato, role para ver todas as colunas"><table class="rgi-table"><thead><tr><th>Rede</th><th>Formato</th><th class="number">1º tri.</th><th class="number">2º tri.</th><th class="number">3º tri.</th><th class="number">4º tri.</th><th class="number">Total</th></tr></thead><tbody>'+rows.map(r=>'<tr><th scope="row">'+names[r.rede]+'</th><td>'+formats[r.formato]+'</td>'+r.q.map(x=>'<td class="number">'+cell(x)+'</td>').join('')+'<td class="number"><b>'+fmt(r.total)+'</b></td></tr>').join('')+'</tbody></table></div>')+
 section('Cobertura das fontes','<p>O relatório distingue o histórico consolidado e as coletas suplementares. Inventário alternativo e stories observados não comprovam cobertura completa.</p><div class="rgi-table-wrap" tabindex="0" role="region" aria-label="Tabela de cobertura das fontes, role para ver todas as colunas"><table class="rgi-table"><thead><tr><th>Trimestre</th><th>Fonte</th><th>Situação</th><th>Data-base / cobertura</th><th class="number">Registros</th></tr></thead><tbody>'+s.cobertura.map(c=>{
 const total=s.registros.filter(r=>r.trimestre===c.trimestre&&r.fonte===c.fonte).reduce((a,r)=>a+r.quantidade,0);
 const desc=c.fonte==='historico'?'Trimestre consolidado (formatos informados)':c.fonte==='metricool'?'Consulta '+date(c.coleta)+' · até '+date(c.fim):'Registros de '+date(c.primeiro_registro)+' a '+date(c.ultimo_registro)+' · coleta '+date(c.coleta);
 return '<tr><th scope="row">'+esc(c.trimestre)+'º</th><td>'+esc(sources[c.fonte]||c.fonte)+'</td><td><span class="rgi-badge '+(c.situacao==='consolidado'?'good':'')+'">'+esc(c.situacao==='consolidado'?'Consolidado':c.situacao==='observado'?'Observado':'Parcial')+'</span></td><td>'+esc(desc)+'</td><td class="number">'+(total?fmt(total):'—')+'</td></tr>';
 }).join('')+'</tbody></table></div><p class="rgi-footnote">Stories do Facebook são registros observados, sem ID original nem garantia de cobertura de republicações. Não preencher lacunas com zero. Outros canais (site institucional, imprensa, materiais e demais ações) devem ser avaliados conforme a ficha oficial.</p>')+
 section('Campos para a planilha RGI','<p>ASCOM-I02 · Aba Indicadores, linha 7 do modelo 2026. Para outros anos, conferir o modelo vigente. Copie os campos disponíveis; a ASCOM deve validar o resultado e a meta.</p><div class="rgi-table-wrap" tabindex="0" role="region" aria-label="Tabela de campos para a planilha RGI, role para ver todas as colunas"><table class="rgi-table"><thead><tr><th>Campo</th><th>Valor / texto sugerido</th></tr></thead><tbody>'+fields(s).map(([id,label,value,note],i)=>'<tr><th scope="row">'+esc(id+' · '+label)+'</th><td><div class="rgi-copy-cell"><span>'+esc(value||note)+'</span>'+(value?'<button data-copy="'+i+'" class="button rgi-copy">Copiar</button>':'')+'</div></td></tr>').join('')+'</tbody></table></div><p id="rgi-copy-status" role="status"></p>')+
 section('Metodologia e limites','<p>'+esc(s.metodologia)+'</p><p>Publicações distintas em duas redes são inserções por canal, não duas ações necessariamente independentes. O indicador institucional não é certificado pela soma desses registros. A aba não apura alcance de campanhas nem o índice de publicação positiva na mídia.</p>');
}
async function load(){
 try{
 const url=RGI_SUPABASE_URL+'/rest/v1/metricas_rgi_resumos?select=ano,resumo,sincronizado_em&ano=gte.2025&order=ano.desc';
 const r=await fetch(url,{headers:{apikey:RGI_SUPABASE_KEY},cache:'no-store'});
 if(!r.ok)throw Error('Não foi possível consultar o banco');
 const all=await r.json();if(!Array.isArray(all))throw Error('Nenhum exercício sincronizado');
 // Recorte institucional: exercícios a partir de 2025 (sem limite superior); exercícios anteriores permanecem no banco, mas não são exibidos.
 const result=all.filter(x=>Number(x.ano)>=2025);if(!result.length)throw Error('Nenhum exercício sincronizado');
 result.forEach(validate);data=result;
 $('rgi-year').innerHTML=data.map(x=>'<option value="'+x.ano+'">'+x.ano+'</option>').join('');
 const currentYear=Number(new Intl.DateTimeFormat('en',{year:'numeric',timeZone:'America/Sao_Paulo'}).format(new Date()));
 if(data.some(x=>x.ano===currentYear))$('rgi-year').value=String(currentYear);
 $('rgi-year').disabled=false;$('rgi-export').disabled=false;$('rgi-print').disabled=false;render();
 }catch(_){$('rgi-status').classList.add('error');$('rgi-status').textContent='Dados do RGI indisponíveis no momento. As redes sociais continuam disponíveis no painel.';}
}
$('rgi-year').addEventListener('change',render);
$('rgi-export').addEventListener('click',()=>{if(!current)return;const blob=new Blob([csv(current)],{type:'text/csv;charset=utf-8'}),url=URL.createObjectURL(blob),a=document.createElement('a');a.href=url;a.download='RGI-ASCOM-I02-'+current.ano+'.csv';a.click();setTimeout(()=>URL.revokeObjectURL(url),1000);});
$('rgi-print').addEventListener('click',()=>window.print());
$('rgi-output').addEventListener('click',async e=>{const btn=e.target.closest('[data-copy]');if(!btn||!current)return;try{await navigator.clipboard.writeText(fields(current)[Number(btn.dataset.copy)][2]);$('rgi-copy-status').textContent='Campo copiado.';}catch(_){$('rgi-copy-status').textContent='Não foi possível copiar automaticamente. Selecione o texto e copie.';}});
load();
})(typeof globalThis!=='undefined'?globalThis:this);

