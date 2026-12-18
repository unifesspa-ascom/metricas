(function(root,factory){const api=factory();if(typeof module==='object'&&module.exports)module.exports=api;else root.STATUS=api;})(globalThis,function(){
'use strict';
// Status das coletas (E6). Classificação pura (testável em Node) + renderização da página e do contador do menu.
// Regras (aprovadas):
//  VERDE atualizada · AMARELO atenção (atraso, atraso crítico, coleta efetivamente parcial) ·
//  VERMELHO falha confirmada · CINZA sem informação suficiente.
//  Atraso isolado NÃO é falha; execução cancelada/ignorada NÃO é falha; sucesso posterior resolve o alerta anterior;
//  resultado vazio pode ser legítimo; trimestre em andamento não é atraso nem coleta incompleta;
//  fonte só com data (sem horário) é medida na melhor hipótese (fim do dia em Brasília): nunca alerta prematuro.
const H=36e5,BRT_H=-3;
const NIVEIS={
 atualizada:{cor:'verde',rotulo:'Atualizada',simbolo:'✔'},
 atraso:{cor:'amarelo',rotulo:'Atenção: atraso',simbolo:'!'},
 'atraso-critico':{cor:'amarelo',rotulo:'Atenção: atraso crítico',simbolo:'!'},
 parcial:{cor:'amarelo',rotulo:'Atenção: coleta parcial',simbolo:'!'},
 falha:{cor:'vermelho',rotulo:'Falha confirmada',simbolo:'✖'},
 'sem-informacao':{cor:'cinza',rotulo:'Sem informação suficiente',simbolo:'?'}
};
const ROTULO_CATEGORIA={historica:'Fonte histórica preservada',legada:'Rotina ou arquivo legado',desativada:'Rotina desativada'};
const p2=n=>String(n).padStart(2,'0');
const esc=s=>String(s==null?'':s).replace(/[&<>"]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]));

// ---------- tempo ----------
// Instante (ms) em que a atualização comprovada ocorreu, na melhor hipótese: só data => fim do dia em Brasília.
function instante(iso,precisao){
 if(typeof iso!=='string'||!iso)return null;
 if(precisao==='dia'||/^\d{4}-\d{2}-\d{2}$/.test(iso)){const t=Date.parse(iso+'T23:59:59-03:00');return Number.isFinite(t)?{ms:t,precisao:'dia',iso}:null;}
 const t=Date.parse(iso);return Number.isFinite(t)?{ms:t,precisao:'hora',iso}:null;
}
const brt=ms=>new Date(ms+BRT_H*H);
function formatar(inst){
 if(!inst)return 'n/d';
 if(inst.precisao==='dia'){const [a,m,d]=inst.iso.slice(0,10).split('-');return d+'/'+m+'/'+a+' (só a data é informada)';}
 const d=brt(inst.ms);return p2(d.getUTCDate())+'/'+p2(d.getUTCMonth()+1)+'/'+d.getUTCFullYear()+' às '+p2(d.getUTCHours())+':'+p2(d.getUTCMinutes())+' (horário de Brasília)';
}
function formatarData(inst){if(!inst)return 'n/d';const d=brt(inst.precisao==='dia'?Date.parse(inst.iso.slice(0,10)+'T12:00:00-03:00'):inst.ms);return p2(d.getUTCDate())+'/'+p2(d.getUTCMonth()+1)+'/'+d.getUTCFullYear();}
function idadeTexto(horas){
 if(horas<1)return 'há menos de 1 hora';
 if(horas<48)return 'há '+Math.floor(horas)+' h';
 const d=Math.floor(horas/24),h=Math.floor(horas%24);return 'há '+d+' dias'+(h?' e '+h+' h':'');
}
function nivelPorIdade(freq,horas,cfg){
 const l=cfg.limites[freq];if(!l)return null;
 return horas<=l.atualizada_horas?'atualizada':horas<=l.atencao_horas?'atraso':'atraso-critico';
}

// ---------- períodos ----------
function periodoCorrente(agora){const d=brt(agora.getTime());return {ano:d.getUTCFullYear(),mes:d.getUTCMonth()+1,tri:Math.floor(d.getUTCMonth()/3)+1};}
function nomeFamilia(modelo,agora){const p=periodoCorrente(agora);return modelo.replace('{ano}',p.ano).replace('{tri}',p.tri).replace('{mes}',p2(p.mes));}
function fimDoPeriodo(periodo){
 if(!periodo)return null;
 if(periodo.tipo==='trimestre'){const m=periodo.trimestre*3,u=new Date(Date.UTC(periodo.ano,m,0));return Date.parse(u.toISOString().slice(0,10)+'T23:59:59-03:00');}
 if(periodo.tipo==='mes'){const u=new Date(Date.UTC(periodo.ano,periodo.mes,0));return Date.parse(u.toISOString().slice(0,10)+'T23:59:59-03:00');}
 return null;
}
function rotuloPeriodo(p){return p.tipo==='trimestre'?'T'+p.trimestre+'/'+p.ano:p2(p.mes)+'/'+p.ano;}
function dataBR(ms){const d=brt(ms);return p2(d.getUTCDate())+'/'+p2(d.getUTCMonth()+1)+'/'+d.getUTCFullYear();}

// ---------- classificação ----------
function arquivoDe(catalogo,ev,agora){
 const lista=catalogo.arquivos||[];
 if(ev.arquivo)return lista.find(a=>a.caminho===ev.arquivo)||null;
 if(ev.familia){const nome=nomeFamilia(ev.familia,agora);return lista.find(a=>a.nome===nome&&/^historico\/data\//.test(a.caminho))||null;}
 return null;
}
function resultado(fonte,nivel,extra){
 const n=NIVEIS[nivel];
 return Object.assign({id:fonte.id,nome:fonte.nome,categoria:fonte.categoria,nivel,cor:n.cor,rotulo:n.rotulo,simbolo:n.simbolo,explicacao:'',acao:null,ultima:null,idadeHoras:null,notas:[]},extra||{});
}
function notasDe(fonte,arquivo,cfg,agora){
 const notas=[];
 if(arquivo&&arquivo.periodo){
  const fim=fimDoPeriodo(arquivo.periodo);
  if(fim&&fim>=agora.getTime())notas.push({tipo:'periodo-andamento',texto:'Período em andamento ('+rotuloPeriodo(arquivo.periodo)+', até '+dataBR(fim)+'). Isso não indica atraso nem coleta incompleta.'});
 }
 if(arquivo&&arquivo.periodo&&arquivo.registros===0)notas.push({tipo:'ausencia-legitima',texto:'Sem registros no período. Pode ser um resultado válido, e não uma falha.'});
 if(fonte.conteudo)notas.push({tipo:'completude',texto:'Completude do inventário não verificada: o status mede a atualização da fonte e não prova que todas as publicações foram coletadas.'});
 if(fonte.externa)notas.push({tipo:'limitacao',texto:cfg.automacao_externa.limitacao_curta});
 return notas;
}
function avaliarIdade(fonte,inst,cfg,agora){
 const horas=Math.max(0,(agora.getTime()-inst.ms)/H);
 return {nivel:nivelPorIdade(fonte.frequencia,horas,cfg)||'sem-informacao',horas};
}
const TEXTO={
 atualizada:fonte=>'Dados dentro do prazo esperado ('+(fonte.frequencia_texto||'')+').',
 atraso:()=>'A atualização passou do prazo esperado. Atraso isolado não comprova falha técnica.',
 'atraso-critico':()=>'A atualização está muito além do prazo esperado. Ainda assim, o atraso por si só não comprova falha técnica.'
};
function classificarOperacional(fonte,catalogo,cfg,agora){
 const ev=fonte.evidencia,ex=catalogo.execucoes||{},sb=catalogo.supabase||{};
 let arquivo=null,inst=null,execucao=null,falha=null,observacao='';
 if(ev.tipo==='workflow'||ev.arquivo||ev.familia)arquivo=arquivoDe(catalogo,ev,agora);
 if(ev.tipo==='workflow'){
  execucao=(ex.workflows||{})[ev.workflow]||null;
  if(execucao&&execucao.estado&&execucao.estado!=='active')return resultado(fonte,'sem-informacao',{explicacao:'O workflow está desativado no GitHub, então não há coleta agendada.',acao:fonte.acao,ultima:null,notas:notasDe(fonte,arquivo,cfg,agora)});
  if(execucao&&execucao.ultima_conclusiva&&execucao.ultima_conclusiva.conclusao!=='success')falha=execucao.ultima_conclusiva;
  if(execucao&&execucao.ultimo_sucesso)inst=instante(execucao.ultimo_sucesso.concluida_em,'hora');
  if(!inst&&arquivo&&arquivo.coletado_em)inst=instante(arquivo.coletado_em,arquivo.precisao);
  if(ex.disponivel===false)observacao=' A consulta às execuções do GitHub falhou na última geração do catálogo; foi usada a última evidência conhecida.';
 }else if(ev.tipo==='arquivo'){
  if(!arquivo){
   const nome=ev.familia?nomeFamilia(ev.familia,agora):ev.arquivo;
   return resultado(fonte,'sem-informacao',{explicacao:'O arquivo do período corrente ('+nome.split('/').pop()+') ainda não foi gerado. É esperado logo após a virada do período, até a próxima coleta.',acao:fonte.acao,notas:notasDe(fonte,null,cfg,agora)});
  }
  if(arquivo.json_valido===false)falha={conclusao:'arquivo_invalido'};
  else if(arquivo.coletado_em)inst=instante(arquivo.coletado_em,arquivo.precisao);
 }else if(ev.tipo==='supabase'){
  const t=(sb.tabelas||{})[ev.tabela];
  if(!t)return resultado(fonte,'sem-informacao',{explicacao:'Não foi possível consultar a última sincronização no Supabase. Isso não comprova falha.',acao:fonte.acao,notas:notasDe(fonte,null,cfg,agora)});
  if(t.ultima_sincronizacao)inst=instante(t.ultima_sincronizacao,'hora');
  if(sb.disponivel===false)observacao=' A consulta ao Supabase falhou na última geração do catálogo; foi usada a última sincronização conhecida.';
 }
 const notas=notasDe(fonte,arquivo,cfg,agora);
 const ultima=inst?{iso:inst.iso,precisao:inst.precisao,texto:formatar(inst)}:null;
 const preservados=ultima?' O painel continua exibindo os últimos dados válidos, de '+formatarData(inst)+'.':'';
 if(falha){
  const motivo=falha.conclusao==='arquivo_invalido'?'O arquivo de dados está ilegível (JSON inválido).':'A última execução concluída do workflow terminou em falha, sem execução bem-sucedida posterior.';
  return resultado(fonte,'falha',{explicacao:motivo+preservados,acao:fonte.acao,ultima,notas});
 }
 if(!inst)return resultado(fonte,'sem-informacao',{explicacao:'Não há registro de data de atualização para esta fonte.'+observacao,acao:fonte.acao,notas});
 const {nivel,horas}=avaliarIdade(fonte,inst,cfg,agora);
 const coleta=arquivo&&arquivo.coleta;
 const parcial=coleta&&coleta.status!==undefined&&coleta.status!=='complete';
 if(nivel==='atraso-critico'||nivel==='atraso'){
  return resultado(fonte,nivel,{explicacao:TEXTO[nivel](fonte)+preservados+observacao,acao:fonte.acao,ultima,idadeHoras:horas,notas});
 }
 if(parcial){
  notas.push({tipo:'coleta-parcial',texto:'A última coleta registrou resultado parcial ("'+coleta.status+'"): parte dos dados pode não ter sido obtida.'});
  return resultado(fonte,'parcial',{explicacao:'A última coleta terminou de forma parcial.'+preservados,acao:fonte.acao,ultima,idadeHoras:horas,notas});
 }
 return resultado(fonte,'atualizada',{explicacao:TEXTO.atualizada(fonte)+observacao,acao:null,ultima,idadeHoras:horas,notas});
}
function classificarPreservada(fonte,catalogo,cfg,agora){
 const ev=fonte.evidencia,ex=(catalogo.execucoes&&catalogo.execucoes.workflows)||{};
 let inst=null,detalhe='';
 if(ev.tipo==='arquivo'){const a=arquivoDe(catalogo,ev,agora);if(a&&a.coletado_em)inst=instante(a.coletado_em,a.precisao);}
 else if(ev.tipo==='workflow'){const w=ex[ev.workflow];if(w&&w.ultima)inst=instante(w.ultima.concluida_em,'hora');
  if(w&&fonte.categoria==='desativada'){detalhe=w.estado&&w.estado!=='active'?'Desativada manualmente no GitHub, sem alerta.':'Sem agendamento; não gera alerta.';}}
 else if(ev.tipo==='workflow-grupo'){
  const ultimos=ev.workflows.map(w=>ex[w]&&ex[w].ultima).filter(Boolean).sort((a,b)=>Date.parse(b.concluida_em)-Date.parse(a.concluida_em));
  if(ultimos[0])inst=instante(ultimos[0].concluida_em,'hora');
  detalhe='Execuções sob demanda; nenhum resultado antigo gera alerta.';
 }else if(ev.tipo==='encerrados'){
  const atual=periodoCorrente(agora),datas=(catalogo.arquivos||[]).filter(a=>a.periodo&&/^historico\/data\/metricool-/.test(a.caminho)&&a.coletado_em).filter(a=>{
   const p=a.periodo;return p.tipo==='trimestre'?(p.ano*4+p.trimestre-1)<(atual.ano*4+atual.tri-1):(p.ano*12+p.mes-1)<(atual.ano*12+atual.mes-1);}).map(a=>a.coletado_em).sort();
  if(datas.length)inst=instante(datas[datas.length-1],'dia');
 }
 return {id:fonte.id,nome:fonte.nome,categoria:fonte.categoria,rotulo:ROTULO_CATEGORIA[fonte.categoria]||'Preservada',
  explicacao:fonte.explicacao+(detalhe?' '+detalhe:''),ultima:inst?{iso:inst.iso,precisao:inst.precisao,texto:formatar(inst)}:null,notas:[]};
}
function classificar(fonte,catalogo,cfg,agora){
 if(fonte.categoria!=='operacional')return classificarPreservada(fonte,catalogo||{},cfg,agora);
 if(!catalogo||!Array.isArray(catalogo.arquivos))return resultado(fonte,'sem-informacao',{explicacao:'O catálogo de fontes está indisponível, então o estado não pôde ser verificado. O painel continua funcionando normalmente.',acao:'Verificar o workflow “Catalogo de fontes” em Actions.',notas:[]});
 return classificarOperacional(fonte,catalogo,cfg,agora);
}
function classificarTodas(cfg,catalogo,agora){
 const itens=cfg.fontes.map(f=>classificar(f,catalogo,cfg,agora||new Date()));
 return {operacionais:itens.filter(i=>i.categoria==='operacional'),preservadas:itens.filter(i=>i.categoria!=='operacional')};
}
// Contagem operacional (NUNCA inclui fontes históricas/legadas/desativadas). O alerta do menu = amarelo + vermelho.
function resumir(operacionais){
 const r={atualizada:0,atencao:0,falha:0,semInformacao:0,total:operacionais.length};
 for(const i of operacionais){if(i.cor==='verde')r.atualizada++;else if(i.cor==='amarelo')r.atencao++;else if(i.cor==='vermelho')r.falha++;else r.semInformacao++;}
 r.alertas=r.atencao+r.falha;return r;
}
function catalogoTexto(catalogo,agora){
 if(!catalogo)return {texto:'Catálogo indisponível.',antigo:true};
 const inst=instante(catalogo.gerado_em,'hora');
 return {texto:'Catálogo gerado em '+formatar(inst)+'.',antigo:(agora.getTime()-inst.ms)/H>(catalogo.validade_horas||72)};
}

// ---------- renderização ----------
function campo(rotulo,valor){return '<div><dt>'+esc(rotulo)+'</dt><dd>'+esc(valor)+'</dd></div>';}
function cartaoOperacional(fonte,item){
 const id='st-'+item.id;
 const dl='<dl class="status-campos">'+campo('Origem dos dados',fonte.origem)+campo('Mecanismo de coleta',fonte.coleta)+campo('Mecanismo de armazenamento',fonte.armazenamento)+campo('Mecanismo de atualização',fonte.atualizacao)+campo('Frequência esperada',fonte.frequencia_texto)+campo('Última atualização comprovada',item.ultima?item.ultima.texto+(item.idadeHoras!=null&&item.ultima.precisao==='hora'?' · '+idadeTexto(item.idadeHoras):''):'Sem registro')+'</dl>';
 const notas=item.notas.length?'<ul class="status-notas">'+item.notas.map(n=>'<li data-nota="'+esc(n.tipo)+'">'+esc(n.texto)+'</li>').join('')+'</ul>':'';
 const acao=item.acao&&item.cor!=='verde'?'<p class="status-acao"><strong>O que fazer:</strong> '+esc(item.acao)+'</p>':'';
 return '<article class="status-card" data-status="'+item.cor+'" data-fonte="'+esc(item.id)+'" aria-labelledby="'+id+'"><header><h3 id="'+id+'">'+esc(fonte.nome)+'</h3><span class="status-selo" data-cor="'+item.cor+'"><span aria-hidden="true">'+item.simbolo+'</span> '+esc(item.rotulo)+'</span></header><p class="status-ident">'+esc(fonte.identificacao)+'</p><p class="status-expl">'+esc(item.explicacao)+'</p>'+acao+dl+notas+'</article>';
}
function cartaoPreservado(fonte,item){
 const id='st-'+item.id;
 return '<article class="status-card status-preservada" data-categoria="'+esc(item.categoria)+'" data-fonte="'+esc(item.id)+'" aria-labelledby="'+id+'"><header><h3 id="'+id+'">'+esc(fonte.nome)+'</h3><span class="status-selo status-selo-neutro">'+esc(item.rotulo)+'</span></header><p class="status-ident">'+esc(fonte.identificacao)+'</p><p class="status-expl">'+esc(item.explicacao)+'</p><dl class="status-campos">'+campo('Origem dos dados',fonte.origem)+campo('Mecanismo de coleta',fonte.coleta)+campo('Mecanismo de armazenamento',fonte.armazenamento)+campo('Mecanismo de atualização',fonte.atualizacao)+campo('Frequência esperada',fonte.frequencia_texto)+campo('Última atualização comprovada',item.ultima?item.ultima.texto:'Sem registro')+'</dl></article>';
}
function paginaHTML(cfg,catalogo,agora){
 const {operacionais,preservadas}=classificarTodas(cfg,catalogo,agora),r=resumir(operacionais),meta=catalogoTexto(catalogo,agora);
 const porId=Object.fromEntries(cfg.fontes.map(f=>[f.id,f]));
 const aviso=!catalogo?'<div class="status-aviso" role="status"><strong>Catálogo indisponível.</strong> Não foi possível verificar o estado das fontes agora. Isso não indica falha nas coletas e o painel continua funcionando normalmente.</div>':meta.antigo?'<div class="status-aviso" role="status"><strong>Catálogo desatualizado.</strong> '+esc(meta.texto)+' As evidências abaixo podem estar defasadas.</div>':'';
 const cartao=(cor,rotulo,n)=>'<div class="status-resumo-item" data-cor="'+cor+'"><span class="status-resumo-n">'+n+'</span><span>'+rotulo+'</span></div>';
 const cards='<div class="status-resumo" aria-label="Resumo das fontes operacionais">'+cartao('verde','Atualizadas',r.atualizada)+cartao('amarelo','Em atenção',r.atencao)+cartao('vermelho','Falhas confirmadas',r.falha)+cartao('cinza','Sem informação',r.semInformacao)+'</div>';
 const ordem={vermelho:0,amarelo:1,cinza:2,verde:3};
 const lista=operacionais.slice().sort((a,b)=>ordem[a.cor]-ordem[b.cor]);
 return '<section class="status-intro"><h2 id="page-title">Status das coletas</h2><p>Mostra se cada fonte de dados foi atualizada no prazo esperado. '+esc(meta.texto)+'</p></section>'+aviso+
  '<section aria-label="Resumo"><p class="status-legenda"><span class="status-selo" data-cor="verde"><span aria-hidden="true">✔</span> Atualizada</span> <span class="status-selo" data-cor="amarelo"><span aria-hidden="true">!</span> Atenção (atraso ou coleta parcial)</span> <span class="status-selo" data-cor="vermelho"><span aria-hidden="true">✖</span> Falha confirmada</span> <span class="status-selo" data-cor="cinza"><span aria-hidden="true">?</span> Sem informação suficiente</span></p>'+cards+
  '<p class="status-nota-geral"><strong>Automação externa:</strong> '+esc(cfg.automacao_externa.descricao+' '+cfg.automacao_externa.limitacao)+'</p><p class="status-nota-geral">Atraso não é o mesmo que falha. Resultados vazios podem ser válidos. Um trimestre em andamento não é atraso. O horário usado é o de Brasília.</p></section>'+
  '<section aria-labelledby="st-operacionais"><h2 id="st-operacionais">Fontes operacionais</h2><div class="status-lista">'+lista.map(i=>cartaoOperacional(porId[i.id],i)).join('')+'</div></section>'+
  '<section aria-labelledby="st-preservadas"><h2 id="st-preservadas">Fontes históricas, suplementos e rotinas legadas</h2><p class="status-nota-geral">Preservadas por decisão institucional. Não entram nas contagens acima nem no contador do menu.</p><div class="status-lista">'+preservadas.map(i=>cartaoPreservado(porId[i.id],i)).join('')+'</div></section>';
}
async function buscarJSON(url){try{const r=await fetch(url,{cache:'no-cache'});return r.ok?await r.json():null;}catch(e){return null;}}
async function carregarTudo(doc){
 const cfg=await buscarJSON('historico/interface/status-config.json');
 if(!cfg)return null;
 const catalogo=typeof CATALOGO!=='undefined'?await CATALOGO.carregar(cfg.catalogo.arquivo):await buscarJSON(cfg.catalogo.arquivo);
 return {cfg,catalogo};
}
async function iniciarMenu(doc){
 const link=doc.querySelector('.nav-item[href="status.html"]');if(!link)return null;
 const t=await carregarTudo(doc);if(!t)return null;
 const r=resumir(classificarTodas(t.cfg,t.catalogo&&{...t.catalogo,validade_horas:t.cfg.catalogo.validade_horas},new Date()).operacionais);
 const antigo=link.querySelector('.nav-badge');if(antigo)antigo.remove();
 if(!t.catalogo||!r.alertas)return r;
 const b=doc.createElement('span');b.className='nav-badge';b.setAttribute('role','img');b.setAttribute('aria-label',r.alertas+(r.alertas===1?' alerta de coleta':' alertas de coleta'));b.textContent=String(r.alertas);link.append(b);return r;
}
async function iniciarPagina(doc){
 const alvo=doc.getElementById('status-conteudo');if(!alvo)return;
 const t=await carregarTudo(doc);
 if(!t){alvo.innerHTML='<div class="status-aviso" role="status"><strong>Configuração indisponível.</strong> Não foi possível carregar a configuração do status. O painel continua funcionando normalmente.</div>';return;}
 const cat=t.catalogo&&{...t.catalogo,validade_horas:t.cfg.catalogo.validade_horas};
 alvo.innerHTML=paginaHTML(t.cfg,cat,new Date());
}
if(typeof document!=='undefined'&&typeof window!=='undefined'){
 const iniciar=()=>{if(document.body.dataset.pagina==='status')iniciarPagina(document);iniciarMenu(document);};
 if(document.readyState==='loading')document.addEventListener('DOMContentLoaded',iniciar);else iniciar();
}
return {NIVEIS,instante,formatar,formatarData,idadeTexto,nivelPorIdade,periodoCorrente,nomeFamilia,fimDoPeriodo,classificar,classificarTodas,resumir,paginaHTML,iniciarMenu,iniciarPagina,catalogoTexto};
});
