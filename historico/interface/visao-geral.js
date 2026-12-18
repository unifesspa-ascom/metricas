(function(root,factory){const api=factory(typeof require==='function'?require('./periodos.js'):root.PERIODOS);if(typeof module==='object'&&module.exports)module.exports=api;else root.VISAO_GERAL=api;})(typeof globalThis!=='undefined'?globalThis:this,function(PERIODOS){
'use strict';
/* E3 — Visão geral. Módulo PURO (sem DOM, sem rede, sem relógio): recebe dados já carregados, o estado dos
 * filtros (E2) e a data civil de "hoje", e devolve um modelo de leitura + HTML. Os cálculos de contagem usam
 * EXATAMENTE as funções da página de cada rede (selectRecords, filterContent, metricSum, metricValue), recebidas
 * em `deps`, para que cada indicador tenha paridade numérica com a página da rede para o mesmo período e escopo.
 * Regras: n/d ≠ zero; redes e métricas de naturezas diferentes nunca são somadas; nenhuma conclusão automática
 * de crescimento/queda; recorte institucional (≥ 2025) herdado de PERIODOS. */

/* Critério provisório de maturação (ex.: 30 dias) DESATIVADO por decisão institucional (D3). Mantido apenas
 * como parâmetro documentado para calibração futura; enquanto for null, nenhum dado é tratado como "imaturo". */
const MATURACAO_DIAS=null;

const REDES=[
 {id:'facebook',nome:'Facebook',cor:'#4975bd'},
 {id:'instagram',nome:'Instagram',cor:'#126c4b'}
];
const MESES_CURTOS=['jan','fev','mar','abr','mai','jun','jul','ago','set','out','nov','dez'];
const TEXTO_COMO_LER='Os indicadores apresentam os resultados de cada rede social no período selecionado. Os dados podem ter diferentes datas de atualização. Valores indisponíveis são identificados por n/d.';
const NAO_DISPONIVEL={value:null,known:0,total:0,partial:true};

const dataBR=v=>/^\d{4}-\d{2}-\d{2}/.test(v||'')?v.slice(0,10).split('-').reverse().join('/'):'n/d';
const valido=v=>Number.isSafeInteger(v)&&v>=0;
const dois=n=>String(n).padStart(2,'0');
const trunca=(s,n)=>{s=String(s||'').replace(/\s+/g,' ').trim();return s.length>n?s.slice(0,n-1).trimEnd()+'…':s;};

function periodoDe(estado){
 const tipo=estado.tipo==='ano'?'ano':estado.tipo==='mes'?'mes':'trimestre';
 return PERIODOS.criar(tipo,estado.ano,tipo==='mes'?estado.mes:estado.tri);
}
function trimestresDe(p){return p.tipo==='ano'?[1,2,3,4]:[p.trimestre];}
function filtroPeriodo(p,rede){
 return {year:String(p.ano),quarter:p.tipo==='ano'?'all':String(p.trimestre),month:p.tipo==='mes'?p.mes:null,network:rede};
}
/* Mesmo estado que a página da rede monta para periodState (ano inteiro ou trimestre; mês usa o trimestre). */
function estadoApp(p){return {year:String(p.ano),quarter:p.tipo==='ano'?'all':String(p.trimestre),periodType:p.tipo==='ano'?'year':'quarter'};}

/* Linhas do período e escopo "feed" de cada rede, com os mesmos filtros da página da rede. */
function linhasDaRede(rede,fonte,p,deps){
 if(!fonte)return null;
 const brutas=rede==='facebook'?fonte.facebook:[...(fonte.instagramPosts||[]),...(fonte.instagramStories||[])];
 const rows=deps.filterContent(deps.selectRecords(brutas,filtroPeriodo(p,rede)),{scope:'all',format:'all',collab:false});
 return rede==='facebook'
  ?{todas:rows,feed:rows.filter(r=>r.format!=='story'),stories:rows.filter(r=>r.format==='story')}
  :{todas:rows,feed:rows.filter(r=>r.group==='instagram-posts'),stories:rows.filter(r=>r.group==='instagram-stories')};
}
function fonteDisponivel(rede,ent){
 if(rede==='facebook')return Array.isArray(ent.facebook);
 return Array.isArray(ent.instagramPosts)&&Array.isArray(ent.instagramStories);
}
function conhecido(lista,metrica,temFonte,deps){return temFonte&&lista.length?deps.metricSum(lista,metrica):NAO_DISPONIVEL;}

/* Intervalos e rótulos dos pontos dos gráficos: meses (ano/trimestre) ou dias (mês). */
function baldes(p,hoje){
 if(p.tipo==='mes'){
  const total=PERIODOS.totalDias(p);
  return Array.from({length:total},(_,i)=>{const d=p.ano+'-'+dois(p.mes)+'-'+dois(i+1);return {chave:d,rotulo:String(i+1),prefixo:d,futuro:d>hoje};});
 }
 const meses=p.tipo==='ano'?Array.from({length:12},(_,i)=>i+1):[0,1,2].map(i=>(p.trimestre-1)*3+i+1);
 return meses.map(m=>{const k=p.ano+'-'+dois(m);return {chave:k,rotulo:MESES_CURTOS[m-1]+'/'+String(p.ano).slice(2),prefixo:k,futuro:k+'-01'>hoje};});
}
function serie(rows,metrica,p,hoje,temFonte,deps){
 return baldes(p,hoje).map(b=>{
  const sel=temFonte?rows.filter(r=>r.date.slice(0,b.prefixo.length)===b.prefixo):[];
  const res=sel.length?deps.metricSum(sel,metrica):NAO_DISPONIVEL;
  return {chave:b.chave,rotulo:b.rotulo,futuro:b.futuro,valor:res.value,conhecidos:res.known,total:res.total,parcial:Boolean(res.partial&&res.value!==null)};
 });
}

function variacaoTexto(v){
 if(!v)return null;
 if(v.estado==='ok')return {estado:'ok',texto:PERIODOS.formatarPct(v.pct)+' ('+PERIODOS.formatarAbs(v.abs)+')',pct:v.pct,abs:v.abs};
 if(v.estado==='sem-variacao')return {estado:'sem-variacao',texto:'Sem variação (0%)',pct:0,abs:0};
 return {estado:v.estado,texto:'Sem variação percentual',motivo:v.motivo||'',pct:null,abs:v.abs??null};
}

function destaque(rows,metrica,deps){
 const r=deps.ranking(rows,metrica,1);
 const top=r.rows[0];
 if(!top)return null;
 return {titulo:trunca(top.title,110)||'(sem título informado)',data:top.date,formato:top.source_format||top.format||'',valor:deps.metricValue(top,metrica),url:deps.safeURL?(deps.safeURL(top.url)?top.url:''):'',elegiveis:r.eligible,total:r.total};
}

function statusDaRede(status,rede){
 if(!status||status.estado==='indisponivel')return {estado:'indisponivel'};
 return (status.porRede&&status.porRede[rede])||{estado:'indisponivel'};
}

/* ent:{ manifest, facebook:[linhas]|null, instagramPosts:[…]|null, instagramStories:[…]|null,
 *       seguidores:{facebook:{value,last,first,days,source}|null, instagram:…}, status:{estado,…,porRede}|null,
 *       assinaturaFonte?:(rede,periodo)=>string }
 * estado:{ano,tipo:'ano'|'trimestre'|'mes',tri,mes,comparar}   hoje:'AAAA-MM-DD'   deps: funções da página da rede. */
function montarModelo(ent,estado,hoje,deps){
 const p=periodoDe(estado);
 if(!PERIODOS.valido(p))return {invalido:true,motivo:'Período fora do recorte institucional (a partir de 2025) ou inválido.',redes:[],comoLer:TEXTO_COMO_LER};
 const lim=PERIODOS.limites(p),situacao=PERIODOS.situacao(p,hoje),dec=PERIODOS.decorrido(p,hoje);
 const periodo={tipo:p.tipo,rotulo:PERIODOS.rotulo(p),rotuloCurto:PERIODOS.rotuloCurto(p),inicio:lim.inicio,fim:lim.fim,situacao,
  emAndamento:situacao==='andamento',futuro:situacao==='futuro',diasDecorridos:dec.diasDecorridos,diasTotais:dec.diasTotais,
  maturacao:{ativa:MATURACAO_DIAS!==null,dias:MATURACAO_DIAS}};
 const manifest=ent.manifest||{periods:[]};
 const temPeriodo=pp=>deps.periodState(estadoApp(pp),manifest,new Date(civilMeioDia(hoje))).hasSourcePeriod;
 const modo=estado.comparar||'nenhuma';
 const redes=REDES.map(R=>{
  const fonteOk=fonteDisponivel(R.id,ent);
  const linhas=linhasDaRede(R.id,fonteOk?ent:null,p,deps);
  const tem=fonteOk&&temPeriodo(p);
  const cob=r=>({conhecidos:r.known,total:r.total,parcial:Boolean(r.partial&&r.value!==null)});
  const feed=linhas?linhas.feed:[];
  const pub=conhecido(feed,'count',tem,deps),vis=conhecido(feed,'views',tem,deps),inter=conhecido(feed,'interactions',tem,deps);
  const seg=ent.seguidores&&ent.seguidores[R.id]?ent.seguidores[R.id]:null;
  const segOk=seg&&valido(seg.value)&&seg.days>0;
  // Comparação (D4): só entre períodos completos e comparáveis; recusa explícita do usuário é respeitada.
  const disp=pp=>{const qs=trimestresDe(pp),base=qs.filter(q=>manifest.periods.includes(pp.ano+' Q'+q));const rows=linhasDaRede(R.id,fonteOk?ent:null,pp,deps);return {presente:fonteOk&&base.length>0&&Boolean(rows&&rows.todas.length),completo:base.length===qs.length};};
  const res=fonteOk?PERIODOS.resolverComparacao(p,modo,{hoje,dados:disp}):{ok:false,codigo:'fonte-indisponivel',motivo:'Fonte de dados indisponível no momento.',base:null};
  let baseLinhas=null,baseTem=false,mudou=false;
  if(res.ok){
   baseLinhas=linhasDaRede(R.id,ent,res.base,deps);baseTem=temPeriodo(res.base);
   mudou=Boolean(ent.assinaturaFonte)&&ent.assinaturaFonte(R.id,p)!==ent.assinaturaFonte(R.id,res.base);
  }
  const comparar=(chave,atual)=>{
   if(!res.ok)return null;
   const lista=baseLinhas?baseLinhas.feed:[];
   const antes=conhecido(lista,chave,baseTem,deps);
   return variacaoTexto(PERIODOS.variacao(atual,antes,{mudancaFonte:mudou}));
  };
  const indicadores=[
   {id:'seguidores',titulo:'Seguidores',valor:segOk?seg.value:null,cobertura:null,
    referencia:segOk?{data:seg.last,fonte:seg.source||'',inicio:seg.first||null,observacoes:seg.days}:null,
    variacao:null,
    nota:segOk?'Último valor observado no período, em '+dataBR(seg.last)+(seg.source?' · '+seg.source:''):'Sem observação de seguidores neste período'},
   {id:'publicacoes',titulo:'Publicações',valor:pub.value,cobertura:cob(pub),variacao:comparar('count',pub),
    nota:R.id==='instagram'?'Feed e reels · IDs únicos':'Feed e reels · IDs únicos'},
   {id:'visualizacoes',titulo:'Visualizações',valor:vis.value,cobertura:cob(vis),variacao:comparar('views',vis),nota:'Acumuladas por publicação do feed'},
   {id:'interacoes',titulo:'Interações',valor:inter.value,cobertura:cob(inter),variacao:comparar('interactions',inter),
    nota:R.id==='facebook'?'Reações + comentários + compartilhamentos':'Curtidas + comentários + compartilhamentos + salvamentos'}
  ];
  const st=linhas?linhas.stories:[];
  const sPub=conhecido(st,'count',tem,deps),sVis=conhecido(st,'views',tem,deps);
  const mostrarStories=R.id==='instagram'||st.length>0;
  const stories=mostrarStories?{
   titulo:R.id==='instagram'?'Stories (separados do feed)':'Stories observados (separados do feed; cobertura parcial)',
   publicacoes:sPub.value,publicacoesCobertura:cob(sPub),visualizacoes:sVis.value,visualizacoesCobertura:cob(sVis)}:null;
  const sPublic=serie(feed,'count',p,hoje,tem,deps),sViews=serie(feed,'views',p,hoje,tem,deps);
  const conhecidosViews=sViews.filter(x=>valido(x.valor));
  const melhorMes=p.tipo!=='mes'&&conhecidosViews.length>1?conhecidosViews.reduce((a,b)=>b.valor>a.valor?b:a):null;
  return {id:R.id,nome:R.nome,cor:R.cor,
   situacao:!fonteOk?'indisponivel':!tem?'sem-periodo':!linhas.todas.length?'sem-dados':'ok',
   aviso:!fonteOk?'Os dados desta rede não puderam ser carregados agora. Os valores aparecem como n/d.':!tem?'Não há fonte carregada para este período. Valores n/d.':!linhas.todas.length?'Nenhuma publicação registrada na base para este período. Valores n/d, não zero.':'',
   indicadores,stories,
   comparacao:{ok:res.ok,codigo:res.codigo,motivo:res.motivo||'',base:res.ok?PERIODOS.rotulo(res.base):(res.base&&PERIODOS.valido(res.base)?PERIODOS.rotulo(res.base):null),mudancaFonte:mudou},
   series:{publicacoes:sPublic,visualizacoes:sViews},
   destaques:{views:tem&&feed.length?destaque(feed,'views',deps):null,interacoes:tem&&feed.length?destaque(feed,'interactions',deps):null,melhorMes},
   coleta:statusDaRede(ent.status,R.id)};
 });
 const global=redes.every(r=>!r.comparacao.ok)?redes.find(r=>r.comparacao.motivo)?.comparacao||null:null;
 return {periodo,comparar:modo,comparacaoGlobal:modo==='nenhuma'?{ok:false,codigo:'sem-comparacao',motivo:'Sem comparação selecionada.'}:global,redes,status:ent.status||null,comoLer:TEXTO_COMO_LER,hoje};
}
function civilMeioDia(hoje){return hoje+'T12:00:00-03:00';}

/* ---------------- HTML ---------------- */
const IC={
 facebook:'<svg aria-hidden="true" focusable="false" viewBox="0 0 24 24"><path d="M14 22v-9h3l.5-4H14V7c0-1 .5-1.5 1.5-1.5H18V2h-3c-3 0-5 2-5 5v2H7v4h3v9z"/></svg>',
 instagram:'<svg aria-hidden="true" focusable="false" viewBox="0 0 24 24"><rect x="2" y="2" width="20" height="20" rx="5"/><circle cx="12" cy="12" r="4"/><path d="M17.5 6.5h.01"/></svg>'
};
function nf(v){return valido(v)?v.toLocaleString('pt-BR'):'n/d';}
function compactar(v){return v>=1e6?(v/1e6).toLocaleString('pt-BR',{maximumFractionDigits:1})+' mi':v>=1000?(v/1000).toLocaleString('pt-BR',{maximumFractionDigits:0})+' mil':nf(v);}

function graficoSVG(pontos,cor,titulo,esc,unidade){
 const W=360,H=170,L=44,R=10,T=14,B=26,pw=W-L-R,ph=H-T-B;
 const pico=Math.max(0,...pontos.map(x=>valido(x.valor)?x.valor:0));
 const passo=(()=>{if(pico<=0)return 1;const raw=pico/3,pot=10**Math.floor(Math.log10(raw));return Math.max(1,[1,2,5,10].map(m=>m*pot).find(m=>m>=raw));})();
 const topo=passo*3,y=v=>T+ph-v/topo*ph,n=pontos.length,bw=Math.max(2,Math.min(34,pw/n*.62));
 let grade='',barras='',rotulos='';
 for(let i=0;i<=3;i++){const yy=y(i*passo);grade+='<line x1="'+L+'" x2="'+(W-R)+'" y1="'+yy.toFixed(1)+'" y2="'+yy.toFixed(1)+'" stroke="#dce1e5"/><text x="'+(L-6)+'" y="'+(yy+4).toFixed(1)+'" text-anchor="end" font-size="10" fill="#59666d">'+compactar(i*passo)+'</text>';}
 const mostrar=i=>n<=12||i===0||i===n-1||(i+1)%5===0;
 pontos.forEach((pt,i)=>{
  const cx=L+pw*(i+.5)/n,x=cx-bw/2;
  if(mostrar(i))rotulos+='<text x="'+cx.toFixed(1)+'" y="'+(H-8)+'" text-anchor="middle" font-size="10" fill="#59666d">'+esc(pt.rotulo)+'</text>';
  if(valido(pt.valor)){
   const h=pt.valor===0?2:Math.max(2,y(0)-y(pt.valor));
   barras+='<rect x="'+x.toFixed(1)+'" y="'+(y(0)-h).toFixed(1)+'" width="'+bw.toFixed(1)+'" height="'+h.toFixed(1)+'" rx="2" fill="'+cor+'"'+(pt.parcial?' fill-opacity=".6"':'')+'/>';
  }else if(n<=12){
   barras+='<text x="'+cx.toFixed(1)+'" y="'+(y(0)-6).toFixed(1)+'" text-anchor="middle" font-size="9" fill="#67747a">'+(pt.futuro?'—':'n/d')+'</text>';
  }
 });
 const resumo=titulo+': '+pontos.filter(x=>valido(x.valor)).length+' de '+n+(n===12||n===3?' meses':' dias')+' com valor informado; eixo iniciado em zero.';
 return '<svg class="vg-chart" viewBox="0 0 '+W+' '+H+'" role="img" aria-label="'+esc(resumo)+'">'+grade+barras+rotulos+'</svg>';
}
function tabelaSerie(pontos,titulo,esc){
 return '<details class="vg-data"><summary>Ver dados do gráfico</summary><div class="vg-table-wrap" tabindex="0" role="region" aria-label="Dados: '+esc(titulo)+'"><table><caption class="sr-only">'+esc(titulo)+'</caption><thead><tr><th scope="col">'+(pontos.length>12?'Dia':'Mês')+'</th><th scope="col" class="num">Valor</th><th scope="col">Cobertura</th></tr></thead><tbody>'+
  pontos.map(x=>'<tr><th scope="row">'+esc(x.rotulo)+'</th><td class="num">'+nf(x.valor)+'</td><td>'+(valido(x.valor)?(x.parcial?'parcial '+x.conhecidos+'/'+x.total:'completa'):(x.futuro?'período futuro':'sem dados'))+'</td></tr>').join('')+'</tbody></table></div></details>';
}
function cartaoIndicador(ind,esc,comparar){
 const cob=ind.cobertura&&ind.valor!==null&&ind.cobertura.parcial?'<span class="vg-partial"> · parcial '+nf(ind.cobertura.conhecidos)+'/'+nf(ind.cobertura.total)+'</span>':'';
 let variacao='';
 if(comparar){
  if(ind.id==='seguidores')variacao='';
  else if(ind.variacao&&ind.variacao.estado==='ok')variacao='<p class="vg-var">Variação: <strong>'+esc(ind.variacao.texto)+'</strong></p>';
  else if(ind.variacao)variacao='<p class="vg-var vg-var-nd">'+esc(ind.variacao.texto)+(ind.variacao.motivo?' · '+esc(ind.variacao.motivo):'')+'</p>';
  else variacao='<p class="vg-var vg-var-nd">Sem variação percentual</p>';
 }
 return '<article class="vg-card" data-indicador="'+ind.id+'"><h4 class="vg-card-title">'+esc(ind.titulo)+'</h4><p class="vg-value" data-valor="'+(ind.valor===null?'':ind.valor)+'">'+nf(ind.valor)+'</p><p class="vg-note">'+esc(ind.nota)+cob+'</p>'+variacao+'</article>';
}
function blocoRede(r,m,esc){
 const comparar=m.comparar!=='nenhuma'&&r.comparacao.ok;
 const coletaTxt={ok:'Coleta atualizada',atencao:'Coleta com atenção',falha:'Falha na coleta',indisponivel:'Status da coleta indisponível'}[r.coleta.estado]||'Status da coleta indisponível';
 const stories=r.stories?'<div class="vg-stories" data-bloco="stories"><h4>'+esc(r.stories.titulo)+'</h4><dl><div><dt>Stories publicados</dt><dd>'+nf(r.stories.publicacoes)+(r.stories.publicacoesCobertura.parcial&&r.stories.publicacoes!==null?' <span class="vg-partial">parcial '+nf(r.stories.publicacoesCobertura.conhecidos)+'/'+nf(r.stories.publicacoesCobertura.total)+'</span>':'')+'</dd></div><div><dt>Visualizações dos stories</dt><dd>'+nf(r.stories.visualizacoes)+(r.stories.visualizacoesCobertura.parcial&&r.stories.visualizacoes!==null?' <span class="vg-partial">parcial '+nf(r.stories.visualizacoesCobertura.conhecidos)+'/'+nf(r.stories.visualizacoesCobertura.total)+'</span>':'')+'</dd></div></dl></div>':'';
 const g1=r.series.publicacoes,g2=r.series.visualizacoes;
 const dest=r.destaques;
 const item=(rotulo,d,unid)=>d?'<li><span class="vg-dest-k">'+esc(rotulo)+'</span><span class="vg-dest-t">'+(d.url?'<a href="'+esc(d.url)+'" rel="noopener noreferrer" target="_blank">'+esc(d.titulo)+'</a>':esc(d.titulo))+'</span><span class="vg-dest-m">'+dataBR(d.data)+(d.formato?' · '+esc(d.formato):'')+' · <strong>'+nf(d.valor)+' '+unid+'</strong></span></li>':'<li><span class="vg-dest-k">'+esc(rotulo)+'</span><span class="vg-dest-t">n/d · sem publicações com valor informado</span></li>';
 const mm=dest.melhorMes?'<li><span class="vg-dest-k">Mês com mais visualizações</span><span class="vg-dest-t">'+esc(dest.melhorMes.rotulo)+'</span><span class="vg-dest-m"><strong>'+nf(dest.melhorMes.valor)+' visualizações</strong>'+(dest.melhorMes.parcial?' · parcial':'')+'</span></li>':'';
 return '<section class="vg-rede" data-rede="'+r.id+'" aria-labelledby="vg-h-'+r.id+'" style="--vg-cor:'+r.cor+'">'+
  '<header class="vg-rede-head"><h3 id="vg-h-'+r.id+'">'+IC[r.id]+'<span>'+esc(r.nome)+'</span></h3><p class="vg-coleta" data-coleta="'+esc(r.coleta.estado)+'">'+esc(coletaTxt)+'</p></header>'+
  (r.aviso?'<p class="vg-aviso" role="note">'+esc(r.aviso)+'</p>':'')+
  '<div class="vg-cards">'+r.indicadores.map(i=>cartaoIndicador(i,esc,comparar)).join('')+'</div>'+stories+
  '<div class="vg-graficos"><figure class="vg-fig"><figcaption>Publicações por '+(g1.length>12?'dia':'mês')+'</figcaption>'+graficoSVG(g1,r.cor,r.nome+' · publicações por '+(g1.length>12?'dia':'mês'),esc)+tabelaSerie(g1,r.nome+' · publicações por '+(g1.length>12?'dia':'mês'),esc)+'</figure>'+
  '<figure class="vg-fig"><figcaption>Visualizações por '+(g2.length>12?'dia':'mês')+'</figcaption>'+graficoSVG(g2,r.cor,r.nome+' · visualizações por '+(g2.length>12?'dia':'mês'),esc)+tabelaSerie(g2,r.nome+' · visualizações por '+(g2.length>12?'dia':'mês'),esc)+'</figure></div>'+
  '<div class="vg-destaques"><h4>Destaques do período</h4><ul>'+item('Mais visualizações',dest.views,'visualizações')+item('Mais interações',dest.interacoes,'interações')+mm+'</ul></div>'+
  '<p class="vg-link-rede"><a href="index.html?rede='+r.id+'" data-ir-rede="'+r.id+'">Ver detalhes do '+esc(r.nome)+'</a></p>'+
 '</section>';
}
function faixaStatus(s,esc){
 if(!s||s.estado==='indisponivel')return '<aside class="vg-status" data-estado="indisponivel" aria-label="Situação das coletas"><p><strong>Situação das coletas:</strong> indisponível no momento. <a href="status.html">Abrir Status das coletas</a></p></aside>';
 const partes=[nf(s.atualizadas)+' de '+nf(s.total)+' fontes atualizadas'];
 if(s.atencao)partes.push(nf(s.atencao)+' com atenção');
 if(s.falha)partes.push(nf(s.falha)+' com falha');
 if(s.semInformacao)partes.push(nf(s.semInformacao)+' sem informação');
 if(s.alertaGeral)partes.push('monitoramento do catálogo requer atenção');
 return '<aside class="vg-status" data-estado="'+esc(s.estado)+'" aria-label="Situação das coletas"><p><strong>Situação das coletas:</strong> '+esc(partes.join(' · '))+'.'+(s.geradoEm?' '+esc(s.geradoEm):'')+' <a href="status.html">Abrir Status das coletas</a></p></aside>';
}
function metodologia(m,esc){
 return '<details class="vg-metodologia" id="vg-metodologia"><summary>Metodologia detalhada</summary><div>'+
 '<ul>'+
 '<li><strong>Redes separadas.</strong> Facebook e Instagram nunca são somados. Visualizações, interações e seguidores de redes diferentes têm naturezas e regras de coleta distintas.</li>'+
 '<li><strong>Publicações, Visualizações e Interações</strong> são contagens por publicação do feed (Facebook: feed e reels; Instagram: posts e reels), identificadas por ID único e agrupadas pela data de publicação. Os valores são os mesmos exibidos na página de cada rede para o mesmo período.</li>'+
 '<li><strong>Interações</strong> = reações + comentários + compartilhamentos (Facebook) ou curtidas + comentários + compartilhamentos + salvamentos (Instagram). São contagens absolutas, não taxas. Se algum componente não for informado para uma publicação, ela fica fora da soma e a cobertura (N de M) é indicada.</li>'+
 '<li><strong>Seguidores</strong> é o último valor observado dentro do período selecionado, com a data de referência. Se não houve observação no período, aparece n/d: o número atual nunca é usado para preencher períodos antigos. Seguidores são um estoque da conta, não uma soma de pessoas únicas.</li>'+
 '<li><strong>Stories</strong> aparecem em linha separada, com a fonte e a cobertura próprias. Não são somados ao feed.</li>'+
 '<li><strong>Alcance</strong> não é somável entre publicações nem entre redes e, por isso, não é exibido aqui.</li>'+
 '<li><strong>n/d não é zero.</strong> n/d indica informação indisponível; zero é um valor informado pela fonte.</li>'+
 '<li><strong>Quatro informações diferentes.</strong> Tempo decorrido do período (calendário), cobertura dos valores (N de M publicações com valor), completude do inventário (não verificada) e atualização da coleta (Status das coletas) não se confundem.</li>'+
 '<li><strong>Períodos em andamento</strong> são identificados como parciais e não recebem variação percentual. A comparação padrão é com o período imediatamente anterior equivalente, apenas quando os dois estão encerrados e comparáveis; você pode escolher outra comparação ou nenhuma.</li>'+
 '<li><strong>Maturação dos dados:</strong> nenhum critério de maturação (por exemplo, 30 dias) está aplicado. Está desativado e documentado para calibração futura.</li>'+
 '<li><strong>Recorte institucional:</strong> somente dados a partir de 01/01/2025.</li>'+
 '<li>As variações descrevem diferença numérica entre períodos. Não classificam o resultado como melhora ou piora.</li>'+
 '</ul></div></details>';
}
function html(m,deps){
 const esc=deps.esc;
 if(m.invalido)return '<div class="vg" data-vista="visao-geral"><p class="vg-aviso" role="note">'+esc(m.motivo)+'</p></div>';
 const p=m.periodo;
 const situ=p.futuro?'Período futuro':p.emAndamento?'Em andamento · dados parciais':'Período encerrado';
 const cabecalho='<section class="vg-periodo" aria-label="Período" data-situacao="'+p.situacao+'"><p><strong>'+esc(p.rotulo)+'</strong> · '+dataBR(p.inicio)+' a '+dataBR(p.fim)+'</p><p class="vg-badge" data-situacao="'+p.situacao+'">'+esc(situ)+'</p>'+(p.emAndamento?'<p class="vg-sub">Tempo transcorrido: '+p.diasDecorridos+' de '+p.diasTotais+' dias do período (calendário; não indica a cobertura dos valores nem a completude das publicações).</p>':'')+'</section>';
 const cmp=m.comparar==='nenhuma'?'<p class="vg-cmp" data-comparacao="nenhuma">Comparação: nenhuma selecionada.</p>'
  :m.redes.some(r=>r.comparacao.ok)?'<p class="vg-cmp" data-comparacao="ok">Comparação: '+esc(deps.nomeModo?deps.nomeModo(m.comparar):m.comparar)+' · base: '+esc(m.redes.find(r=>r.comparacao.ok).comparacao.base)+'. As variações descrevem diferença numérica e não indicam melhora ou piora. Seguidores (estoque da conta) são exibidos sem variação.</p>'
  :'<p class="vg-cmp vg-cmp-bloqueada" data-comparacao="bloqueada" role="note"><strong>Comparação indisponível.</strong> '+esc(m.comparacaoGlobal?m.comparacaoGlobal.motivo:'Sem período de comparação válido.')+'</p>';
 return '<div class="vg" data-vista="visao-geral" data-periodo="'+esc(p.rotuloCurto)+'" data-comparar="'+esc(m.comparar)+'">'+
  '<div class="vg-como"><h2 class="vg-h2" id="vg-como-ler">Como ler</h2><p>'+esc(m.comoLer)+'</p>'+metodologia(m,esc)+'</div>'+
  cabecalho+cmp+faixaStatus(m.status,esc)+
  '<div class="vg-redes">'+m.redes.map(r=>blocoRede(r,m,esc)).join('')+'</div></div>';
}

return {MATURACAO_DIAS,REDES,TEXTO_COMO_LER,montarModelo,html,graficoSVG,baldes,serie,periodoDe,estadoApp,dataBR};
});
