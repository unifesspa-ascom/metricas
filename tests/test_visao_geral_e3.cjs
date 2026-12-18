'use strict';
// E3.1 — modelo da Visão geral (módulo puro). Fixtures estáveis e sintéticas; relógio injetado (sem Date.now).
const test=require('node:test'),assert=require('node:assert/strict');
const app=require('../historico/interface/app.js'),VG=require('../historico/interface/visao-geral.js'),PERIODOS=require('../historico/interface/periodos.js');
const deps={selectRecords:app.selectRecords,filterContent:app.filterContent,metricSum:app.metricSum,metricValue:app.metricValue,ranking:app.ranking,periodState:app.periodState,esc:app.esc,safeURL:app.safeURL,nomeModo:m=>PERIODOS.NOMES_MODO[m]};

let seq=0;
function row(group,date,metrics,extra={}){
 const network=group==='facebook'?'facebook':'instagram',[y,m]=date.split('-').map(Number);
 return {id:'f'+(++seq),group,network,date,year:y,quarter:Math.ceil(m/3),format:extra.format||'image',source_format:extra.format||'Fotos',title:extra.title||('Publicação '+seq),url:extra.url||'',metrics,...extra.resto};
}
const fb=[
 row('facebook','2025-01-10',{reactions:10,comments:2,shares:1,views:100}),
 row('facebook','2025-01-20',{reactions:20,comments:3,shares:2,views:200}),
 row('facebook','2025-02-05',{reactions:5,comments:0,shares:0,views:0}),            // zero informado
 row('facebook','2025-03-09',{reactions:7,comments:1,shares:1,views:null}),         // views n/d
 row('facebook','2025-10-03',{reactions:1,comments:1,shares:1,views:50}),
 row('facebook','2026-07-08',{reactions:30,comments:3,shares:3,views:300}),
 row('facebook','2026-08-12',{reactions:40,comments:4,shares:4,views:400},{title:'<img src=x onerror=alert(1)> título',url:'https://www.facebook.com/unifesspaoficial/posts/abc'}),
 row('facebook','2026-08-15',{reactions:50,comments:5,shares:5,views:500},{format:'story'}),
 row('facebook','2026-10-05',{reactions:3,comments:1,shares:1,views:30}),
 row('facebook','2026-11-20',{reactions:4,comments:1,shares:1,views:60})
];
const igp=[
 row('instagram-posts','2025-01-15',{likes:10,comments:1,shares:1,saved:2,views:1000}),
 row('instagram-posts','2026-08-01',{likes:100,comments:10,shares:5,saved:5,views:5000}),
 row('instagram-posts','2026-08-20',{likes:200,comments:20,shares:10,saved:10,views:7000}),
 row('instagram-posts','2026-11-02',{likes:1,comments:0,shares:0,saved:0,views:10})
];
const igs=[
 row('instagram-stories','2026-08-03',{likes:5,replies:1,views:900}),
 row('instagram-stories','2026-11-04',{likes:2,replies:0,views:100})
];
const manifest={periods:['2025 Q1','2025 Q2','2025 Q3','2025 Q4','2026 Q2','2026 Q3','2026 Q4']};
const base={manifest,facebook:fb,instagramPosts:igp,instagramStories:igs,seguidores:{facebook:{value:12345,last:'2026-09-28',first:'2026-07-01',days:90,source:'Metricool'},instagram:null},status:null};
const HOJE='2026-12-18';
const E=(o)=>({ano:2026,tipo:'trimestre',tri:3,comparar:'nenhuma',...o});
const M=(o,ent=base,hoje=HOJE)=>VG.montarModelo(ent,E(o),hoje,deps);
const ind=(m,rede,id)=>m.redes.find(r=>r.id===rede).indicadores.find(i=>i.id===id);

// Referência independente: mesmas funções da página da rede, aplicadas diretamente.
function ref(rede,sel,filtro,metric){
 const src=rede==='facebook'?fb:[...igp,...igs];
 const rows=app.filterContent(app.selectRecords(src,{...sel,network:rede}),{scope:'all',format:'all',collab:false}).filter(filtro);
 return rows.length?app.metricSum(rows,metric):null;
}
const feedFb=r=>r.format!=='story',feedIg=r=>r.group==='instagram-posts';

test('maturação desativada (D3): parâmetro documentado e nenhum dado marcado como imaturo',()=>{
 assert.equal(VG.MATURACAO_DIAS,null);
 assert.equal(M({}).periodo.maturacao.ativa,false);
 assert.equal(M({tri:4}).periodo.maturacao.ativa,false);
});

const CASOS=[
 ['anual 2025',{ano:2025,tipo:'ano',tri:undefined},{year:'2025',quarter:'all',month:null}],
 ['trimestral 2026 T3',{ano:2026,tri:3},{year:'2026',quarter:'3',month:null}],
 ['mensal 2026-08',{ano:2026,tipo:'mes',tri:3,mes:8},{year:'2026',quarter:'3',month:8}],
 ['parcial 2026 T4',{ano:2026,tri:4},{year:'2026',quarter:'4',month:null}],
 ['sem dados 2025 T2 (na base, sem registros)',{ano:2025,tri:2},{year:'2025',quarter:'2',month:null}],
 ['sem fonte 2026 T1 (fora da base)',{ano:2026,tri:1},{year:'2026',quarter:'1',month:null}],
 ['anual 2026 (parcial)',{ano:2026,tipo:'ano',tri:undefined},{year:'2026',quarter:'all',month:null}]
];
for(const [nome,estado,sel] of CASOS){
 test('paridade numérica com a página da rede · '+nome,()=>{
  const m=M(estado);
  const has=app.periodState({year:sel.year,quarter:sel.quarter,periodType:sel.quarter==='all'?'year':'quarter'},manifest,new Date(HOJE+'T12:00:00-03:00')).hasSourcePeriod;
  for(const [rede,filtro] of [['facebook',feedFb],['instagram',feedIg]]){
   for(const [id,metric] of [['publicacoes','count'],['visualizacoes','views'],['interacoes','interactions']]){
    const esperado=has?ref(rede,sel,filtro,metric):null,i=ind(m,rede,id);
    assert.equal(i.valor,esperado?esperado.value:null,rede+' '+id);
    if(esperado&&esperado.value!==null)assert.deepEqual([i.cobertura.conhecidos,i.cobertura.total],[esperado.known,esperado.total],'cobertura '+rede+' '+id);
   }
  }
  const ig=m.redes[1];
  const est=has?ref('instagram',sel,r=>r.group==='instagram-stories','count'):null;
  assert.equal(ig.stories.publicacoes,est?est.value:null,'stories separados');
 });
}

test('zero informado é preservado e n/d não vira zero',()=>{
 const m=M({ano:2025,tipo:'mes',tri:1,mes:2});          // fev/2025: 1 post, views 0
 assert.equal(ind(m,'facebook','visualizacoes').valor,0);
 assert.equal(ind(m,'facebook','publicacoes').valor,1);
 const mar=M({ano:2025,tipo:'mes',tri:1,mes:3});         // mar/2025: post sem visualizações informadas
 assert.equal(ind(mar,'facebook','publicacoes').valor,1);
 assert.equal(ind(mar,'facebook','visualizacoes').valor,null);
 const html=VG.html(mar,deps);
 assert.match(html,/data-indicador="visualizacoes"><h4[^>]*>Visualizações<\/h4><p class="vg-value" data-valor="">n\/d</);
 const q1=M({ano:2025,tri:1});                           // cobertura parcial: 3 de 4 com views
 assert.equal(ind(q1,'facebook','visualizacoes').valor,300);
 assert.equal(ind(q1,'facebook','visualizacoes').cobertura.parcial,true);
 assert.deepEqual([ind(q1,'facebook','visualizacoes').cobertura.conhecidos,ind(q1,'facebook','visualizacoes').cobertura.total],[3,4]);
});

test('período sem registros e período sem fonte: tudo n/d, nunca zero',()=>{
 for(const estado of [{ano:2025,tri:2},{ano:2026,tri:1}]){
  const m=M(estado);
  for(const r of m.redes){for(const i of r.indicadores.filter(i=>i.id!=='seguidores'))assert.equal(i.valor,null,r.id+' '+i.id);assert.ok(['sem-dados','sem-periodo'].includes(r.situacao));assert.ok(r.aviso);}
 }
});

test('redes nunca somadas: não há total consolidado',()=>{
 const m=M({}),h=VG.html(m,deps);
 assert.equal(m.redes.length,2);
 assert.ok(!/consolidado|total geral|soma das redes/i.test(h));
 assert.ok(!('total' in m));
});

test('Seguidores: último valor do período com data de referência; sem observação = n/d; nunca preenche com o valor atual',()=>{
 const m=M({});
 const f=ind(m,'facebook','seguidores');
 assert.equal(f.valor,12345);assert.equal(f.referencia.data,'2026-09-28');assert.match(f.nota,/28\/09\/2026/);
 const i=ind(m,'instagram','seguidores');
 assert.equal(i.valor,null);assert.equal(i.referencia,null);assert.match(i.nota,/Sem observação/);
 const semValor=VG.montarModelo({...base,seguidores:{facebook:{value:null,days:0,source:'Metricool'},instagram:undefined}},E({}),HOJE,deps);
 assert.equal(ind(semValor,'facebook','seguidores').valor,null);
 const zero=VG.montarModelo({...base,seguidores:{facebook:{value:0,last:'2026-09-01',first:'2026-09-01',days:1,source:'X'},instagram:null}},E({}),HOJE,deps);
 assert.equal(ind(zero,'facebook','seguidores').valor,0,'zero informado é preservado');
});

test('Stories do Instagram em linha separada; Facebook só mostra stories observados',()=>{
 const m=M({});
 const ig=m.redes[1],f=m.redes[0];
 assert.equal(ind(m,'instagram','publicacoes').valor,2,'feed não inclui stories');
 assert.equal(ig.stories.publicacoes,1);assert.equal(ig.stories.visualizacoes,900);
 assert.equal(ind(m,'facebook','publicacoes').valor,2,'story do Facebook fora do feed');
 assert.equal(f.stories.publicacoes,1);assert.match(f.stories.detalhe,/Observados pelo Metricool/);   // E3 r2: título único "Stories" + detalhe da fonte
 assert.equal(M({ano:2025,tri:1}).redes[0].stories,null,'sem stories observados, sem linha');
 assert.ok(M({ano:2025,tri:1}).redes[1].stories,'Instagram sempre exibe a linha de stories (n/d quando ausente)');
 assert.equal(M({ano:2025,tri:1}).redes[1].stories.publicacoes,null);
});

test('comparação: padrão exige períodos encerrados e comparáveis; variação numérica correta',()=>{
 const m=M({ano:2026,tri:3,comparar:'anterior'});                // 2026 T2 está na base, mas sem registros
 assert.equal(m.redes[0].comparacao.ok,false);
 assert.equal(ind(m,'facebook','publicacoes').variacao,null);
 const a=M({ano:2025,tipo:'ano',tri:undefined,comparar:'ano-anterior'});
 assert.equal(a.redes[0].comparacao.ok,false);assert.match(a.redes[0].comparacao.motivo,/anterior a 2025/);
 const q=M({ano:2025,tri:4,comparar:'anterior'});                // 2025 T3 existe na base sem registros → bloqueado
 assert.equal(q.redes[0].comparacao.ok,false);
 // base com dados nos dois períodos
 const f2=[...fb,row('facebook','2025-05-10',{reactions:1,comments:0,shares:0,views:20}),row('facebook','2025-05-11',{reactions:1,comments:0,shares:0,views:30}),row('facebook','2025-06-11',{reactions:1,comments:0,shares:0,views:50})];
 const ok=VG.montarModelo({...base,facebook:f2},E({ano:2025,tri:3,comparar:'anterior'}),HOJE,deps);
 assert.equal(ok.redes[0].comparacao.ok,false,'2025 T3 sem registros');
 const t2=VG.montarModelo({...base,facebook:[...f2,row('facebook','2025-08-02',{reactions:2,comments:0,shares:0,views:200})]},E({ano:2025,tri:3,comparar:'anterior'}),HOJE,deps);
 const v=ind(t2,'facebook','visualizacoes');
 assert.equal(t2.redes[0].comparacao.ok,true);
 assert.equal(v.valor,200);assert.equal(v.variacao.estado,'ok');assert.equal(Math.round(v.variacao.pct),100);   // base 100 (20+30+50) → 200 = +100%
});

test('comparação bloqueada para período em andamento; sem variação percentual; motivo exibido',()=>{
 const m=M({ano:2026,tri:4,comparar:'anterior'});
 assert.equal(m.periodo.emAndamento,true);assert.equal(m.periodo.diasDecorridos,79);
 for(const r of m.redes){assert.equal(r.comparacao.ok,false);assert.equal(r.comparacao.codigo,'atual-em-andamento');for(const i of r.indicadores)assert.equal(i.variacao,null);}
 const h=VG.html(m,deps);
 assert.match(h,/Comparação indisponível/);assert.match(h,/ainda está em andamento/);assert.match(h,/Em andamento · dados parciais/);
 assert.ok(!/Variação: <strong>/.test(h));
});

test('"Sem comparação" explícita é respeitada; não há texto de variação',()=>{
 const t2=VG.montarModelo({...base,facebook:[...fb,row('facebook','2025-05-10',{reactions:1,comments:0,shares:0,views:20}),row('facebook','2025-08-02',{reactions:2,comments:0,shares:0,views:200})]},E({ano:2025,tri:3,comparar:'nenhuma'}),HOJE,deps);
 assert.equal(t2.comparar,'nenhuma');assert.equal(ind(t2,'facebook','visualizacoes').variacao,null);
 const h=VG.html(t2,deps);assert.match(h,/nenhuma selecionada/);assert.ok(!/vg-var/.test(h));
});

test('mudança de fonte entre períodos bloqueia o percentual (variação "fonte")',()=>{
 const f=[...fb,row('facebook','2025-05-10',{reactions:1,comments:0,shares:0,views:20}),row('facebook','2025-08-02',{reactions:2,comments:0,shares:0,views:200})];
 const m=VG.montarModelo({...base,facebook:f,assinaturaFonte:(r,p)=>p.trimestre===3?'a':'b'},E({ano:2025,tri:3,comparar:'anterior'}),HOJE,deps);
 const v=ind(m,'facebook','visualizacoes').variacao;
 assert.equal(v.estado,'fonte');assert.equal(v.pct,null);
});

test('falha de uma fonte não impede as demais redes',()=>{
 const m=VG.montarModelo({...base,instagramPosts:null,instagramStories:null},E({}),HOJE,deps);
 assert.equal(m.redes[1].situacao,'indisponivel');assert.ok(m.redes[1].aviso);
 for(const i of m.redes[1].indicadores.filter(i=>i.id!=='seguidores'))assert.equal(i.valor,null);
 assert.equal(ind(m,'facebook','publicacoes').valor,2);assert.equal(m.redes[0].situacao,'ok');
 const f=VG.montarModelo({...base,facebook:null},E({}),HOJE,deps);
 assert.equal(f.redes[0].situacao,'indisponivel');assert.equal(ind(f,'instagram','publicacoes').valor,2);
 assert.match(VG.html(f,deps),/não puderam ser carregados/);
});

test('séries mensais/diárias: n/d para meses sem registro, zero preservado, período futuro identificado',()=>{
 const a=M({ano:2025,tipo:'ano',tri:undefined}),pub=a.redes[0].series.publicacoes,vis=a.redes[0].series.visualizacoes;
 assert.equal(pub.length,12);assert.equal(pub[0].valor,2);assert.equal(pub[1].valor,1);assert.equal(pub[3].valor,null);
 assert.equal(vis[1].valor,0,'fev: visualizações = 0 informado');assert.equal(vis[2].valor,null,'mar: n/d');
 const andamento=M({ano:2026,tipo:'ano',tri:undefined});assert.equal(andamento.redes[0].series.publicacoes[11].futuro,false);   // dez/2026 já começou
 assert.equal(M({ano:2026,tipo:'ano',tri:undefined},base,'2026-09-10').redes[0].series.publicacoes[11].futuro,true);
 const dia=M({ano:2026,tipo:'mes',tri:3,mes:8});assert.equal(dia.redes[0].series.publicacoes.length,31);assert.equal(dia.redes[0].series.publicacoes[11].valor,1);
 assert.equal(M({ano:2026,tri:4}).redes[0].series.publicacoes.length,3);
});

test('destaques por publicação do feed (sem stories), com cobertura e sem conclusão automática',()=>{
 const m=M({});
 assert.equal(m.redes[0].destaques.views.valor,400);assert.equal(m.redes[1].destaques.views.valor,7000);
 assert.equal(m.redes[1].destaques.interacoes.valor,240);
 const nd=M({ano:2025,tri:2});assert.equal(nd.redes[0].destaques.views,null);
 assert.match(VG.html(nd,deps),/n\/d: nenhuma publicação com valor informado neste período/);   // E3 r2: texto reescrito
});

test('HTML: texto D7, metodologia expansível, cores/ícone da rede, gráficos acessíveis, escape de conteúdo',()=>{
 const m=M({}),h=VG.html(m,deps);
 assert.ok(h.includes('Os indicadores apresentam os resultados de cada rede social no período selecionado. Os dados podem ter diferentes datas de atualização. Valores indisponíveis são identificados por n/d.'));
 assert.match(h,/<details class="vg-como" id="vg-como-ler"><summary>Como ler esta página<\/summary>/);   // E3 r2: bloco único recolhível, fechado
 assert.ok(!/<details class="vg-como"[^>]*\bopen\b/.test(h),'Como ler começa fechado');
 for(const t of ['Origem dos dados','Diferenças entre as redes','Cobertura dos valores','Períodos parciais','>n/d<','Critérios de comparação','Limitações e recorte'])assert.ok(h.includes(t),t);
 assert.match(h,/--vg-cor:#4975bd/);assert.match(h,/--vg-cor:#126c4b/);
 assert.equal((h.match(/role="img"/g)||[]).length,4);assert.equal((h.match(/Ver dados do gráfico/g)||[]).length,4);
 assert.ok(!h.includes('<img src=x'),'título hostil escapado');assert.match(h,/&lt;img src=x/);
 assert.match(h,/href="https:\/\/www\.facebook\.com\/unifesspaoficial\/posts\/abc"[^>]*rel="noopener noreferrer"/);
 assert.match(h,/aria-label="Situação das coletas"/);assert.match(h,/href="status.html"/);
 for(const nome of ['Seguidores','Publicações','Visualizações','Interações'])assert.ok(h.includes('>'+nome+'<'));
 assert.ok(!/vg-card-title">(Alcance|Interações por mil)|por mil visualizações/i.test(h),'sem alcance somado nem fórmulas novas (D5)');
});

test('faixa de status: usa o resumo do E6, falha de uma rede não oculta as demais, catálogo indisponível não quebra',()=>{
 const st={estado:'atencao',atualizadas:5,atencao:1,falha:1,semInformacao:0,total:7,alertaGeral:false,geradoEm:'Catálogo gerado em 18/12/2026 10:00.',porRede:{facebook:{estado:'ok'},instagram:{estado:'falha'}}};
 const m=VG.montarModelo({...base,status:st},E({}),HOJE,deps),h=VG.html(m,deps);
 assert.match(h,/5 de 7 fontes atualizadas · 1 com atenção · 1 com falha/);
 assert.match(h,/data-coleta="falha"/);assert.match(h,/Falha na coleta/);assert.match(h,/Coleta atualizada/);
 const semCat=VG.html(M({}),deps);assert.match(semCat,/Coletas:<\/strong> situação indisponível/);assert.match(semCat,/Status da coleta indisponível/);
});

test('recorte institucional: anos anteriores a 2025 e valores inválidos não geram modelo',()=>{
 const m=VG.montarModelo(base,{ano:2024,tipo:'ano',comparar:'nenhuma'},HOJE,deps);
 assert.equal(m.invalido,true);assert.match(VG.html(m,deps),/a partir de 2025/);
 assert.equal(VG.montarModelo(base,{ano:'x',tipo:'trimestre',tri:9},HOJE,deps).invalido,true);
});

test('o módulo é puro: não toca DOM, rede nem relógio',()=>{
 const src=require('node:fs').readFileSync(require.resolve('../historico/interface/visao-geral.js'),'utf8');
 for(const proibido of [/\bdocument\./,/\bwindow\./,/\bfetch\(/,/Date\.now/,/new Date\(\)/,/XMLHttpRequest/,/localStorage|sessionStorage/])assert.ok(!proibido.test(src),String(proibido));
});

// ---------- E3 r2: linguagem institucional, destaques, stories indisponíveis, gráficos ----------
test('r2: rótulos institucionais dos formatos (valores originais preservados nos dados)',()=>{
 assert.equal(VG.rotuloFormato('instagram','carousel','FEED_CAROUSEL_ALBUM'),'Carrossel');
 assert.equal(VG.rotuloFormato('facebook','image','photo'),'Foto');
 assert.equal(VG.rotuloFormato('instagram','image','FEED_IMAGE'),'Imagem');
 assert.equal(VG.rotuloFormato('facebook','album','album'),'Álbum');
 assert.equal(VG.rotuloFormato('facebook','video','video'),'Vídeo');
 assert.equal(VG.rotuloFormato('instagram','reel','Reel'),'Reel');
 assert.equal(VG.rotuloFormato('facebook','','PHOTO'),'Foto');
 assert.equal(VG.rotuloFormato('x','desconhecido','ZZ_QQ'),'','código desconhecido nunca é exibido');
 const r=fb.find(x=>x.format==='story');assert.equal(r.format,'story','dados originais intactos');
});
test('r2: destaque sem título usa texto institucional (formato + data), sem códigos',()=>{
 const sem=[row('facebook','2026-08-12',{reactions:1,comments:0,shares:0,views:900},{format:'album',resto:{title:''}}),row('facebook','2026-08-13',{reactions:1,comments:0,shares:0,views:10}),row('facebook','2026-08-14',{reactions:1,comments:0,shares:0,views:20})];
 const m=VG.montarModelo({...base,facebook:sem},E({}),HOJE,deps),d=m.redes[0].destaques.views;
 assert.equal(d.titulo,'Álbum de 12/08/2026 (legenda indisponível)');assert.equal(d.formato,'Álbum');
 const h=VG.html(m,{...deps});assert.ok(!/\balbum\b/.test(h.replace(/Álbum/g,'')),'sem código bruto');
});
test('r2: destaque só é indicado com cobertura suficiente (≥ 50% das publicações com valor)',()=>{
 const f=[row('facebook','2026-08-01',{reactions:1,comments:0,shares:0,views:100}),row('facebook','2026-08-02',{reactions:1,comments:0,shares:0,views:null}),row('facebook','2026-08-03',{reactions:1,comments:0,shares:0,views:null}),row('facebook','2026-08-04',{reactions:1,comments:0,shares:0,views:null})];
 const m=VG.montarModelo({...base,facebook:f},E({}),HOJE,deps);
 assert.equal(m.redes[0].destaques.views.insuficiente,true);
 assert.match(VG.html(m,deps),/Cobertura insuficiente para indicar um destaque \(1 de 4 publicações com valor\)/);
 assert.equal(m.redes[0].destaques.interacoes.insuficiente,false);
 assert.match(VG.html(m,deps),/Considera somente publicações do feed/);
});
test('r2: stories com fonte indisponível aparecem como indisponíveis (n/d), nunca como zero',()=>{
 const m=VG.montarModelo({...base,storiesIndisponiveis:{facebook:true,instagram:true},instagramStories:[]},E({ano:2025,tri:1}),HOJE,deps);
 assert.equal(m.redes[1].stories.indisponivel,true);assert.equal(m.redes[1].stories.publicacoes,null);
 assert.equal(m.redes[0].stories.indisponivel,true);
 assert.match(VG.html(m,deps),/Fonte de stories indisponível no momento \(n\/d, não é zero\)/);
});
test('r2: gráfico — zero informado vira barra mínima com valor 0; n/d e futuro não são zero; largura real sem encolher',()=>{
 const pts=[{rotulo:'jan/26',eixo:'jan',valor:0,conhecidos:2,total:2},{rotulo:'fev/26',eixo:'fev',valor:null,futuro:false},{rotulo:'mar/26',eixo:'mar',valor:null,futuro:true},{rotulo:'abr/26',eixo:'abr',valor:40,parcial:true,conhecidos:1,total:2}];
 const svg=VG.graficoSVG(pts,'#123456','Teste',app.esc,420);
 assert.match(svg,/width="420" height="\d+" viewBox="0 0 420 /);
 assert.equal((svg.match(/<rect /g)||[]).length,2,'barras só onde há valor (inclui o zero)');
 assert.match(svg,/>0<\/text>/);assert.match(svg,/>n\/d<\/text>/);assert.match(svg,/>—<\/text>/);
 assert.match(svg,/stroke-dasharray/);assert.doesNotMatch(svg,/<polyline|<path d="M/);
 assert.match(svg,/sem registros na base \(não é zero\)/);assert.match(svg,/período futuro/);assert.match(svg,/dado parcial/);
 assert.match(VG.graficoSVG(pts,'#000','t',app.esc,50),/width="280"/,'largura mínima');
});
test('r2: "Como ler" contém todas as explicações exigidas e começa fechado',()=>{
 const h=VG.html(M({}),deps);
 assert.match(h,/<details class="vg-como" id="vg-como-ler">/);
 for(const t of ['Origem dos dados','Diferenças entre as redes','Cobertura dos valores','Períodos parciais','Critérios de comparação','Limitações e recorte','n/d indica informação indisponível'])assert.ok(h.includes(t),t);
});
test('r2: rótulos curtos de comparação por tipo de período (E2 preservada)',()=>{
 assert.equal(PERIODOS.rotuloComparacao('anterior','trimestre'),'Trimestre anterior');
 assert.equal(PERIODOS.rotuloComparacao('ano-anterior','trimestre'),'Mesmo trimestre do ano anterior');
 assert.equal(PERIODOS.rotuloComparacao('anterior','mes'),'Mês anterior');assert.equal(PERIODOS.rotuloComparacao('ano-anterior','mes'),'Mesmo mês do ano anterior');
 assert.equal(PERIODOS.rotuloComparacao('anterior','ano'),'Ano anterior');assert.equal(PERIODOS.rotuloComparacao('nenhuma','ano'),'Sem comparação');
 assert.equal(PERIODOS.NOMES_MODO.anterior,'Período imediatamente anterior','nomes longos da E2 permanecem disponíveis');
});
