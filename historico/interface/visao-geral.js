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
/* Rótulos institucionais dos formatos (os valores originais permanecem nos arquivos de dados). */
const FORMATOS={image:'Imagem',carousel:'Carrossel',reel:'Reel',video:'Vídeo',album:'Álbum',link:'Link',text:'Texto',story:'Story'};
const FORMATOS_BRUTOS={FEED_CAROUSEL_ALBUM:'Carrossel',CAROUSEL_ALBUM:'Carrossel',FEED_IMAGE:'Imagem',IMAGE:'Imagem',PHOTO:'Foto',ALBUM:'Álbum',VIDEO:'Vídeo',FEED_VIDEO:'Vídeo',REEL:'Reel',REELS:'Reel',LINK:'Link',STATUS:'Texto',TEXT:'Texto',STORY:'Story',STORIES:'Story'};
function rotuloFormato(rede,formato,bruto){
 const f=String(formato||'').toLowerCase();
 if(rede==='facebook'&&f==='image')return 'Foto';
 if(FORMATOS[f])return FORMATOS[f];
 const b=String(bruto||'').trim(),k=b.toUpperCase().replace(/[\s-]+/g,'_');
 if(FORMATOS_BRUTOS[k])return FORMATOS_BRUTOS[k];
 return '';
}
/* Destaques só são indicados quando ao menos metade das publicações do feed tem o valor da métrica (e há pelo menos 3). */
const COBERTURA_MIN_DESTAQUE=0.5,MIN_PUBLICACOES_DESTAQUE=3;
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
 return meses.map(m=>{const k=p.ano+'-'+dois(m);return {chave:k,rotulo:MESES_CURTOS[m-1]+'/'+String(p.ano).slice(2),eixo:p.tipo==='ano'?MESES_CURTOS[m-1]:MESES_CURTOS[m-1]+'/'+String(p.ano).slice(2),prefixo:k,futuro:k+'-01'>hoje};});
}
function serie(rows,metrica,p,hoje,temFonte,deps){
 return baldes(p,hoje).map(b=>{
  const sel=temFonte?rows.filter(r=>r.date.slice(0,b.prefixo.length)===b.prefixo):[];
  const res=sel.length?deps.metricSum(sel,metrica):NAO_DISPONIVEL;
  return {chave:b.chave,rotulo:b.rotulo,eixo:b.eixo||b.rotulo,futuro:b.futuro,valor:res.value,conhecidos:res.known,total:res.total,parcial:Boolean(res.partial&&res.value!==null)};
 });
}

function variacaoTexto(v){
 if(!v)return null;
 if(v.estado==='ok')return {estado:'ok',texto:PERIODOS.formatarPct(v.pct)+' ('+PERIODOS.formatarAbs(v.abs)+')',pct:v.pct,abs:v.abs};
 if(v.estado==='sem-variacao')return {estado:'sem-variacao',texto:'Sem variação (0%)',pct:0,abs:0};
 return {estado:v.estado,texto:'Sem variação percentual',motivo:v.motivo||'',pct:null,abs:v.abs??null};
}

function destaque(rows,metrica,deps,rede){
 const r=deps.ranking(rows,metrica,1);
 const top=r.rows[0];
 if(!top)return {vazio:true,elegiveis:0,total:r.total||rows.length};
 const formato=rotuloFormato(rede,top.format,top.source_format);
 const insuficiente=r.total>0&&(r.eligible<MIN_PUBLICACOES_DESTAQUE&&r.total>=MIN_PUBLICACOES_DESTAQUE||r.eligible/r.total<COBERTURA_MIN_DESTAQUE);
 const titulo=trunca(top.title,110);
 return {titulo:titulo||((formato||'Publicação')+' de '+dataBR(top.date)+' (legenda indisponível)'),semTitulo:!titulo,data:top.date,formato,valor:deps.metricValue(top,metrica),url:deps.safeURL?(deps.safeURL(top.url)?top.url:''):'',elegiveis:r.eligible,total:r.total,insuficiente};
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
    nota:'Feed e reels · IDs únicos'},
   {id:'visualizacoes',titulo:'Visualizações',valor:vis.value,cobertura:cob(vis),variacao:comparar('views',vis),nota:'Acumuladas por publicação do feed'},
   {id:'interacoes',titulo:'Interações',valor:inter.value,cobertura:cob(inter),variacao:comparar('interactions',inter),
    nota:R.id==='facebook'?'Reações + comentários + compartilhamentos':'Curtidas + comentários + compartilhamentos + salvamentos'}
  ];
  const st=linhas?linhas.stories:[];
  const sPub=conhecido(st,'count',tem,deps),sVis=conhecido(st,'views',tem,deps);
  const falhaStories=Boolean(ent.storiesIndisponiveis&&ent.storiesIndisponiveis[R.id]);
  const mostrarStories=R.id==='instagram'||st.length>0||falhaStories;
  const stories=mostrarStories?{
   titulo:'Stories',
   detalhe:R.id==='instagram'?'Separados do feed; fonte e cobertura próprias.':'Observados pelo Metricool; separados do feed, sem visualizações disponíveis.',
   indisponivel:falhaStories&&!st.length,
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
   destaques:{views:tem&&feed.length?destaque(feed,'views',deps,R.id):null,interacoes:tem&&feed.length?destaque(feed,'interactions',deps,R.id):null,melhorMes,somenteFeed:true},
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
function compactar(v){return v>=1e6?(v/1e6).toLocaleString('pt-BR',{maximumFractionDigits:1})+' mi':v>=1000?(v/1000).toLocaleString('pt-BR',{maximumFractionDigits:1})+' mil':nf(v);}
const MOTIVOS_CURTOS={'atual-em-andamento':'período em andamento','atual-futuro':'o período ainda não começou','atual-sem-dados':'sem dados no período','atual-incompleto':'período sem todos os trimestres','base-antes-do-recorte':'a base seria anterior a 2025 (fora do recorte)','base-sem-dados':'sem dados no período de comparação','base-incompleta':'período de comparação incompleto','fonte-indisponivel':'fonte de dados indisponível','atual-invalido':'período inválido'};

/* Gráfico de barras em escala 1:1: `largura` é a largura real (px) disponível, de modo que os textos não encolham. */
function graficoSVG(pontos,cor,titulo,esc,largura){
 const W=Math.max(280,Math.min(760,Math.round(Number(largura)||500))),H=214,L=50,R=10,T=24,B=30,pw=W-L-R,ph=H-T-B;
 const pico=Math.max(0,...pontos.map(x=>valido(x.valor)?x.valor:0));
 const passo=(()=>{if(pico<=0)return 1;const raw=pico/3,pot=10**Math.floor(Math.log10(raw));return Math.max(1,[1,2,5,10].map(m=>m*pot).find(m=>m>=raw));})();
 const topo=passo*3,y=v=>T+ph-v/topo*ph,n=pontos.length,bw=Math.max(3,Math.min(40,pw/n*.62));
 const rotuloLargo=pontos.some(x=>String(x.eixo||x.rotulo).length>3);
 const cadaRotulo=n<=12?(rotuloLargo&&pw/n<46?2:1):5;
 let grade='',barras='',rotulos='';
 for(let i=0;i<=3;i++){const yy=y(i*passo);grade+='<line x1="'+L+'" x2="'+(W-R)+'" y1="'+yy.toFixed(1)+'" y2="'+yy.toFixed(1)+'" stroke="#d3d9dd"/><text x="'+(L-6)+'" y="'+(yy+4).toFixed(1)+'" text-anchor="end" font-size="12" fill="#3f4b52">'+compactar(i*passo)+'</text>';}
 let temParcial=false,temNd=false,temFuturo=false;
 pontos.forEach((pt,i)=>{
  const cx=L+pw*(i+.5)/n,x=cx-bw/2;
  const mostrar=n<=12?(i%cadaRotulo===0||i===n-1&&cadaRotulo===1):(i===0||i===n-1||(i+1)%cadaRotulo===0);
  if(mostrar)rotulos+='<text x="'+cx.toFixed(1)+'" y="'+(H-9)+'" text-anchor="middle" font-size="12" fill="#3f4b52">'+esc(pt.eixo||pt.rotulo)+'</text>';
  if(valido(pt.valor)){
   if(pt.parcial)temParcial=true;
   const h=pt.valor===0?2:Math.max(2,y(0)-y(pt.valor));
   barras+='<rect x="'+x.toFixed(1)+'" y="'+(y(0)-h).toFixed(1)+'" width="'+bw.toFixed(1)+'" height="'+h.toFixed(1)+'" rx="2" fill="'+cor+'"'+(pt.parcial?' fill-opacity=".55" stroke="'+cor+'" stroke-dasharray="3 2"':'')+'/>';
   if(n<=12&&pw/n>=34)barras+='<text x="'+cx.toFixed(1)+'" y="'+(y(0)-h-5).toFixed(1)+'" text-anchor="middle" font-size="11" font-weight="600" fill="#1f2a30">'+compactar(pt.valor)+'</text>';
  }else{
   if(pt.futuro)temFuturo=true;else temNd=true;
   if(n<=12)barras+='<text x="'+cx.toFixed(1)+'" y="'+(y(0)-6).toFixed(1)+'" text-anchor="middle" font-size="11" fill="#4f5b62">'+(pt.futuro?'—':'n/d')+'</text>';
  }
 });
 const resumo=titulo+': '+pontos.filter(x=>valido(x.valor)).length+' de '+n+(n<=12?' meses':' dias')+' com valor informado; eixo iniciado em zero.';
 const legenda=[];
 if(temNd)legenda.push('<span><b>n/d</b> sem registros na base (não é zero)</span>');
 if(temFuturo)legenda.push('<span><b>—</b> período futuro</span>');
 if(temParcial)legenda.push('<span><b>barra tracejada</b> dado parcial</span>');
 return '<svg class="vg-chart" width="'+W+'" height="'+H+'" viewBox="0 0 '+W+' '+H+'" role="img" aria-label="'+esc(resumo)+'">'+grade+barras+rotulos+'</svg>'+(legenda.length?'<p class="vg-legenda">'+legenda.join('')+'</p>':'');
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
function blocoStories(st,esc){
 if(!st)return '';
 const parc=(v,c)=>c.parcial&&v!==null?' <span class="vg-partial">parcial '+nf(c.conhecidos)+'/'+nf(c.total)+'</span>':'';
 if(st.indisponivel)return '<div class="vg-stories" data-bloco="stories"><h4>'+esc(st.titulo)+'</h4><p class="vg-nd">Fonte de stories indisponível no momento (n/d, não é zero).</p></div>';
 return '<div class="vg-stories" data-bloco="stories"><h4>'+esc(st.titulo)+'</h4><dl><div><dt>Stories publicados</dt><dd>'+nf(st.publicacoes)+parc(st.publicacoes,st.publicacoesCobertura)+'</dd></div><div><dt>Visualizações dos stories</dt><dd>'+nf(st.visualizacoes)+parc(st.visualizacoes,st.visualizacoesCobertura)+'</dd></div></dl><p class="vg-stories-nota">'+esc(st.detalhe)+'</p></div>';
}
function itemDestaque(rotulo,d,unid,esc){
 const k='<span class="vg-dest-k">'+esc(rotulo)+'</span>';
 if(!d||d.vazio)return '<li>'+k+'<span class="vg-dest-t vg-nd">n/d: nenhuma publicação com valor informado neste período.</span></li>';
 const base='Base: '+nf(d.elegiveis)+' de '+nf(d.total)+' publicações com valor';
 if(d.insuficiente)return '<li>'+k+'<span class="vg-dest-t vg-nd">Cobertura insuficiente para indicar um destaque ('+esc(base.replace('Base: ',''))+').</span></li>';
 const link=d.url?'<a href="'+esc(d.url)+'" rel="noopener noreferrer" target="_blank">'+esc(d.titulo)+'<span class="sr-only"> (abre a publicação original em nova aba)</span></a>':esc(d.titulo);
 return '<li>'+k+'<span class="vg-dest-t">'+link+'</span><span class="vg-dest-m">'+dataBR(d.data)+(d.formato?' · '+esc(d.formato):'')+' · <strong>'+nf(d.valor)+' '+unid+'</strong></span><span class="vg-dest-base'+(d.elegiveis<d.total?' vg-partial':'')+'">'+esc(base)+(d.elegiveis<d.total?' (cobertura parcial)':'')+'</span></li>';
}
function blocoRede(r,m,esc,larg){
 const comparar=m.comparar!=='nenhuma'&&r.comparacao.ok;
 const coletaTxt={ok:'Coleta atualizada',atencao:'Coleta com atenção',falha:'Falha na coleta',indisponivel:'Status da coleta indisponível'}[r.coleta.estado]||'Status da coleta indisponível';
 const g1=r.series.publicacoes,g2=r.series.visualizacoes,dia=g1.length>12,un=dia?'dia':'mês';
 const dest=r.destaques;
 const mm=dest.melhorMes?'<li><span class="vg-dest-k">Mês com mais visualizações</span><span class="vg-dest-t">'+esc(dest.melhorMes.rotulo)+'</span><span class="vg-dest-m"><strong>'+nf(dest.melhorMes.valor)+' visualizações</strong>'+(dest.melhorMes.parcial?' · mês com dados parciais':'')+'</span></li>':'';
 const fig=(g,rot,tit)=>'<figure class="vg-fig"><figcaption>'+rot+' por '+un+'</figcaption>'+graficoSVG(g,r.cor,r.nome+' · '+tit+' por '+un,esc,larg)+tabelaSerie(g,r.nome+' · '+tit+' por '+un,esc)+'</figure>';
 return '<section class="vg-rede" data-rede="'+r.id+'" aria-labelledby="vg-h-'+r.id+'" style="--vg-cor:'+r.cor+'">'+
  '<header class="vg-rede-head"><h3 id="vg-h-'+r.id+'">'+IC[r.id]+'<span>'+esc(r.nome)+'</span></h3><p class="vg-coleta" data-coleta="'+esc(r.coleta.estado)+'">'+esc(coletaTxt)+'</p></header>'+
  (r.aviso?'<p class="vg-aviso" role="note">'+esc(r.aviso)+'</p>':'')+
  '<div class="vg-cards">'+r.indicadores.map(i=>cartaoIndicador(i,esc,comparar)).join('')+'</div>'+blocoStories(r.stories,esc)+
  '<div class="vg-graficos">'+fig(g1,'Publicações','publicações')+fig(g2,'Visualizações','visualizações')+'</div>'+
  '<div class="vg-destaques"><h4>Destaques do período</h4><p class="vg-dest-escopo">Considera somente publicações do feed (feed e reels); stories não entram.</p><ul>'+itemDestaque('Mais visualizações',dest.views,'visualizações',esc)+itemDestaque('Mais interações',dest.interacoes,'interações',esc)+mm+'</ul></div>'+
  '<p class="vg-link-rede"><a href="index.html?rede='+r.id+'" data-ir-rede="'+r.id+'">Ver detalhes do '+esc(r.nome)+'</a></p>'+
 '</section>';
}
function faixaStatus(s,esc){
 if(!s||s.estado==='indisponivel')return '<aside class="vg-status" data-estado="indisponivel" aria-label="Situação das coletas"><p><strong>Coletas:</strong> situação indisponível no momento. <a href="status.html">Status das coletas</a></p></aside>';
 const partes=[nf(s.atualizadas)+' de '+nf(s.total)+' fontes atualizadas'];
 if(s.atencao)partes.push(nf(s.atencao)+' com atenção');
 if(s.falha)partes.push(nf(s.falha)+' com falha');
 if(s.semInformacao)partes.push(nf(s.semInformacao)+' sem informação');
 if(s.alertaGeral)partes.push('monitoramento do catálogo requer atenção');
 return '<aside class="vg-status" data-estado="'+esc(s.estado)+'" aria-label="Situação das coletas"><p><strong>Coletas:</strong> '+esc(partes.join(' · '))+'.'+(s.geradoEm?' <span class="vg-status-quando">'+esc(s.geradoEm)+'</span>':'')+' <a href="status.html">Status das coletas</a></p></aside>';
}
function comoLer(esc){
 const sec=(t,txt)=>'<section><h3>'+t+'</h3><p>'+txt+'</p></section>';
 return '<details class="vg-como" id="vg-como-ler"><summary>Como ler esta página</summary><div class="vg-como-corpo">'+
  '<p>'+esc(TEXTO_COMO_LER)+'</p>'+
  sec('Origem dos dados','Publicações, visualizações e interações vêm das fontes históricas e das coletas do painel (Metricool e Meta Graph API), identificadas por ID único e agrupadas pela data de publicação. Seguidores vêm do histórico de observações da conta. Os valores são os mesmos exibidos na página de cada rede para o mesmo período.')+
  sec('Diferenças entre as redes','Facebook e Instagram nunca são somados: visualizações, interações e seguidores têm naturezas e regras de coleta distintas. Interações = reações + comentários + compartilhamentos (Facebook) ou curtidas + comentários + compartilhamentos + salvamentos (Instagram); são contagens absolutas, não taxas. Alcance não é somável entre publicações nem entre redes e não é exibido aqui.')+
  sec('Cobertura dos valores','Quando algum componente não é informado para uma publicação, ela fica fora da soma e a cobertura (N de M) é indicada como “parcial”. Cobertura dos valores, tempo decorrido do período, completude do inventário (não verificada) e atualização da coleta (Status das coletas) são informações diferentes e não se confundem.')+
  sec('Seguidores','É o último valor observado dentro do período, com a data de referência. Sem observação no período, aparece n/d: o número atual nunca preenche períodos antigos. Seguidores são um estoque da conta, não uma soma de pessoas únicas.')+
  sec('Stories','Aparecem em linha separada, com fonte e cobertura próprias, e não são somados ao feed nem entram nos destaques. As fontes de Meta e Metricool não são somadas para o mesmo story.')+
  sec('Períodos parciais','Períodos em andamento são identificados como parciais e não recebem variação percentual. O tempo transcorrido é o do calendário e não indica a cobertura dos valores nem a completude das publicações.')+
  sec('n/d','n/d indica informação indisponível ou sem registros na base; zero é um valor informado pela fonte. Meses sem registros aparecem como n/d nos gráficos e nunca são ligados nem preenchidos.')+
  sec('Critérios de comparação','A comparação padrão é com o período imediatamente anterior equivalente, somente quando os dois estão encerrados e comparáveis; você pode escolher outra comparação ou nenhuma. As variações descrevem diferença numérica e não classificam o resultado como melhora ou piora. Seguidores são exibidos sem variação.')+
  sec('Destaques','São calculados só sobre o feed, pelo maior valor de visualizações ou de interações entre as publicações com valor informado. Quando menos da metade das publicações tem o valor, o destaque não é indicado.')+
  sec('Limitações e recorte','Nenhum critério de maturação dos dados (por exemplo, 30 dias) está aplicado; ele está desativado e documentado para calibração futura. Somente dados a partir de 01/01/2025 são considerados.')+
 '</div></details>';
}
function html(m,deps){
 const esc=deps.esc;
 if(m.invalido)return '<div class="vg" data-vista="visao-geral"><p class="vg-aviso" role="note">'+esc(m.motivo)+'</p></div>';
 const p=m.periodo;
 const situ=p.futuro?'Período futuro':p.emAndamento?'Em andamento · dados parciais':'Período encerrado';
 const periodo='<p class="vg-periodo" data-situacao="'+p.situacao+'"><strong>'+esc(p.rotulo)+'</strong> <span class="vg-datas">'+dataBR(p.inicio)+' a '+dataBR(p.fim)+'</span> <span class="vg-badge" data-situacao="'+p.situacao+'">'+esc(situ)+'</span>'+(p.emAndamento?' <span class="vg-sub">Tempo transcorrido: '+p.diasDecorridos+' de '+p.diasTotais+' dias</span>':'')+' <a class="vg-como-link" href="#vg-como-ler" data-abrir-como-ler>Como ler esta página</a></p>';
 const nomeModo=deps.rotuloComparacao?deps.rotuloComparacao(m.comparar,p.tipo):(deps.nomeModo?deps.nomeModo(m.comparar):m.comparar);
 const motivo=m.comparacaoGlobal?(MOTIVOS_CURTOS[m.comparacaoGlobal.codigo]||m.comparacaoGlobal.motivo):'sem período de comparação válido';
 const cmp=m.comparar==='nenhuma'?'<p class="vg-cmp" data-comparacao="nenhuma">Comparação: nenhuma selecionada.</p>'
  :m.redes.some(r=>r.comparacao.ok)?'<p class="vg-cmp" data-comparacao="ok">Comparação: <strong>'+esc(nomeModo)+'</strong> · base: '+esc(m.redes.find(r=>r.comparacao.ok).comparacao.base)+'. Diferença numérica; não indica melhora ou piora.</p>'
  :'<p class="vg-cmp vg-cmp-bloqueada" data-comparacao="bloqueada" role="note" title="'+esc(m.comparacaoGlobal?m.comparacaoGlobal.motivo:'')+'"><strong>Comparação indisponível:</strong> '+esc(motivo)+'.</p>';
 const larg=deps.larguraGrafico||500;
 return '<div class="vg" data-vista="visao-geral" data-periodo="'+esc(p.rotuloCurto)+'" data-comparar="'+esc(m.comparar)+'">'+
  '<section class="vg-resumo" aria-label="Resumo do período">'+periodo+'<div class="vg-resumo-linha">'+cmp+faixaStatus(m.status,esc)+'</div></section>'+
  '<div class="vg-redes">'+m.redes.map(r=>blocoRede(r,m,esc,larg)).join('')+'</div>'+
  comoLer(esc)+'</div>';
}

return {MATURACAO_DIAS,COBERTURA_MIN_DESTAQUE,REDES,TEXTO_COMO_LER,FORMATOS,rotuloFormato,montarModelo,html,graficoSVG,baldes,serie,periodoDe,estadoApp,dataBR};
});