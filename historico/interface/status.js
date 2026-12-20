(function(root,factory){const api=factory();if(typeof module==='object'&&module.exports)module.exports=api;else root.STATUS=api;})(globalThis,function(){
'use strict';
// Status das coletas (E6). Classificação pura (testável em Node) + renderização da página e do contador do menu.
// Regras aprovadas:
//  VERDE atualizada · AMARELO atenção (atraso, atraso crítico, coleta efetivamente parcial) ·
//  VERMELHO falha confirmada · CINZA sem informação (suficiente ou atual).
//  Atraso isolado NÃO é falha; execução cancelada/ignorada NÃO é falha; sucesso posterior resolve o alerta;
//  resultado vazio pode ser legítimo; trimestre em andamento não é atraso nem coleta incompleta;
//  fonte só com data (sem horário) é medida na melhor hipótese (fim do dia em Brasília): nunca alerta prematuro.
//  Execução bem-sucedida NÃO oculta arquivo comprovadamente inválido (existência, JSON, estrutura, metadados).
//  Catálogo vencido ou indisponível = UM alerta geral de monitoramento; as fontes ficam "sem informação atual"
//  (mantendo a última informação conhecida e sua data), sem virar atrasadas nem gerar alertas individuais.
const H=36e5,BRT_H=-3;
const NIVEIS={
 atualizada:{cor:'verde',rotulo:'Atualizada',simbolo:'✔'},
 atraso:{cor:'amarelo',rotulo:'Atenção: atraso',simbolo:'!'},
 'atraso-critico':{cor:'amarelo',rotulo:'Atenção: atraso crítico',simbolo:'!'},
 parcial:{cor:'amarelo',rotulo:'Atenção: coleta parcial',simbolo:'!'},
 falha:{cor:'vermelho',rotulo:'Falha confirmada',simbolo:'✖'},
 'sem-informacao':{cor:'cinza',rotulo:'Sem informação suficiente',simbolo:'?'},
 'sem-informacao-atual':{cor:'cinza',rotulo:'Sem informação atual',simbolo:'?'}
};
const SITUACOES=[['verde','Atualizadas'],['amarelo','Em atenção'],['vermelho','Falhas confirmadas'],['cinza','Sem informação']];
const ROTULO_CATEGORIA={historica:'Fonte histórica preservada',legada:'Rotina ou arquivo legado',desativada:'Rotina desativada'};
const MOTIVOS={
 raiz_nao_e_objeto:'o conteúdo não é um objeto',
 schema_version_desconhecido:'versão de esquema desconhecida',
 fonte_incompativel:'a origem declarada não confere',
 data_de_coleta_ausente_ou_invalida:'a data de coleta está ausente ou inválida',
 periodo_incompativel_com_o_nome:'o período interno não corresponde ao nome do arquivo'
};
function motivoLegivel(codigo){
 if(MOTIVOS[codigo])return MOTIVOS[codigo];
 const [c,k]=String(codigo).split(':');
 if(c==='chave_ausente')return 'falta o campo “'+k+'”';
 if(c==='tipo_incompativel')return 'o campo “'+k+'” tem tipo inesperado';
 return codigo;
}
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
function inicioDoPeriodoCorrente(modelo,agora){
 const p=periodoCorrente(agora),mes=/\{mes\}/.test(modelo)?p.mes:(p.tri-1)*3+1;
 return Date.parse(p.ano+'-'+p2(mes)+'-01T00:00:00-03:00');
}
function fimDoPeriodo(periodo){
 if(!periodo)return null;
 if(periodo.tipo==='trimestre'){const m=periodo.trimestre*3,u=new Date(Date.UTC(periodo.ano,m,0));return Date.parse(u.toISOString().slice(0,10)+'T23:59:59-03:00');}
 if(periodo.tipo==='mes'){const u=new Date(Date.UTC(periodo.ano,periodo.mes,0));return Date.parse(u.toISOString().slice(0,10)+'T23:59:59-03:00');}
 return null;
}
function rotuloPeriodo(p){return p.tipo==='trimestre'?'T'+p.trimestre+'/'+p.ano:p2(p.mes)+'/'+p.ano;}
function dataBR(ms){const d=brt(ms);return p2(d.getUTCDate())+'/'+p2(d.getUTCMonth()+1)+'/'+d.getUTCFullYear();}

// ---------- monitoramento (validade das evidências) ----------
function validade(cfg){return (cfg.catalogo&&cfg.catalogo.validade_horas)||72;}
// 'ok' | 'desatualizado' | 'indisponivel'
function estadoMonitoramento(catalogo,cfg,agora){
 if(!catalogo||!Array.isArray(catalogo.arquivos))return 'indisponivel';
 const inst=instante(catalogo.gerado_em,'hora');if(!inst)return 'indisponivel';
 return (agora.getTime()-inst.ms)/H>validade(cfg)?'desatualizado':'ok';
}
// Bloco de evidências cuja consulta falhou e cuja última obtenção bem-sucedida já venceu.
function blocoVencido(bloco,cfg,agora){
 if(!bloco||bloco.disponivel!==false)return false;
 const inst=instante(bloco.obtido_em,'hora');
 return !inst||(agora.getTime()-inst.ms)/H>validade(cfg);
}

// ---------- classificação ----------
function arquivoDe(catalogo,ev,agora){
 const lista=catalogo.arquivos||[];
 if(ev.arquivo)return lista.find(a=>a.caminho===ev.arquivo)||null;
 if(ev.familia){const nome=nomeFamilia(ev.familia,agora);return lista.find(a=>a.nome===nome&&/^historico\/data\//.test(a.caminho))||null;}
 return null;
}
function resultado(fonte,nivel,extra){
 const n=NIVEIS[nivel];
 return Object.assign({id:fonte.id,nome:fonte.nome,categoria:fonte.categoria,nivel,cor:n.cor,rotulo:n.rotulo,simbolo:n.simbolo,explicacao:'',acao:null,ultima:null,idadeHoras:null,notas:[],redes:fonte.redes||[],origemGrupo:fonte.origem_grupo||''},extra||{});
}
function notasDe(fonte,arquivo,catalogo,cfg,agora){
 const notas=[];
 if(arquivo&&arquivo.periodo){
  const fim=fimDoPeriodo(arquivo.periodo);
  if(fim&&fim>=agora.getTime())notas.push({tipo:'periodo-andamento',texto:'Período em andamento ('+rotuloPeriodo(arquivo.periodo)+', até '+dataBR(fim)+'). Isso não indica atraso nem coleta incompleta.'});
 }
 if(arquivo&&arquivo.periodo&&arquivo.registros===0&&arquivo.json_valido!==false&&!(arquivo.estrutura&&arquivo.estrutura.valida===false))notas.push({tipo:'ausencia-legitima',texto:'Sem registros no período. Pode ser um resultado válido, e não uma falha.'});
 if(fonte.conteudo)notas.push({tipo:'completude',texto:'Completude do inventário não verificada: o status mede a atualização da fonte e não prova que todas as publicações foram coletadas.'});
 if(fonte.externa)notas.push({tipo:'limitacao',texto:cfg.automacao_externa.limitacao_curta});
 const w=fonte.evidencia&&fonte.evidencia.workflow&&catalogo&&catalogo.execucoes&&catalogo.execucoes.workflows&&catalogo.execucoes.workflows[fonte.evidencia.workflow];
 if(w&&w.cadencia&&fonte.agendamento_por_dia&&w.cadencia.janela_dias){
  const prev=fonte.agendamento_por_dia*w.cadencia.janela_dias,c=w.cadencia;
  notas.push({tipo:'cadencia',texto:'Nos últimos '+c.janela_dias+' dias o GitHub iniciou '+c.agendadas+' execuções agendadas (previstas: cerca de '+prev+'); maior intervalo entre execuções: '+String(c.intervalo_maximo_horas==null?'n/d':c.intervalo_maximo_horas).replace('.',',')+' h. O GitHub não garante o horário das execuções agendadas.'});
 }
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
// Integridade do arquivo vinculado à fonte: existência, JSON, estrutura mínima, metadados e compatibilidade.
// Vale também para fontes com workflow: execução bem-sucedida não oculta arquivo comprovadamente inválido.
function integridade(ev,arquivo){
 if(!ev.arquivo&&!ev.familia)return null;
 if(!arquivo){
  if(ev.familia)return null; // período corrente ainda não gerado: tratado por prazo, não é falha comprovada
  return 'O arquivo obrigatório ('+ev.arquivo.split('/').pop()+') não foi encontrado no repositório.';
 }
 if(arquivo.json_valido===false)return 'O arquivo de dados está ilegível (JSON inválido).';
 if(arquivo.estrutura&&arquivo.estrutura.valida===false)return 'O arquivo existe, mas seu conteúdo é incompatível com o esperado ('+(arquivo.estrutura.problemas||[]).map(motivoLegivel).join('; ')+').';
 return null;
}
// ---------- completude da coleta (Insights das contas) ----------
// A data do arquivo mede atualidade; a completude diz se as métricas esperadas foram de fato obtidas.
const REDE_ROTULO={facebook:'Facebook',instagram:'Instagram'};
const METRICA_ROTULO={followers_count:'seguidores',page_daily_follows_unique:'novos seguidores',page_daily_unfollows_unique:'deixaram de seguir',page_media_view:'visualizações',page_total_media_view_unique:'alcance',page_post_engagements:'interações nas publicações',page_views_total:'visitas à Página',reach:'alcance',views:'visualizações',accounts_engaged:'contas engajadas',profile_links_taps:'toques em links do perfil',total_interactions:'interações totais'};
const PROBLEMA_ORDEM=['inconsistente','insufficient_permission','account_unavailable','communication_failure','request_error','validation_error','unsupported_metric','no_data_available','not_executed','sem_registro'];
const DIAGNOSTICO_REDE={insufficient_permission:'rede sem autorização',account_unavailable:'conta indisponível',communication_failure:'falha de comunicação',request_error:'requisições recusadas',validation_error:'respostas reprovadas na validação',unsupported_metric:'métricas não oferecidas',no_data_available:'sem dados no período',not_executed:'coleta não executada'};
const PROBLEMA_TEXTO={
 insufficient_permission:{problema:'permissão insuficiente ou token sem acesso',impacto:'essas métricas não são coletadas e aparecem como n/d (nunca como zero).',acao:'Verificar o token e as permissões do aplicativo da Meta. Não ampliar permissões sem autorização.'},
 unsupported_metric:{problema:'a Meta informou que a métrica não é oferecida (descontinuada ou incompatível com a versão da API)',impacto:'essas métricas ficam sem série diária e aparecem como n/d.',acao:'Rodar o workflow “Compatibilidade Meta Graph” e revisar a métrica e a versão da API.'},
 request_error:{problema:'a Meta recusou a requisição (por exemplo, parâmetro inválido); a causa exata não foi identificada',impacto:'essas métricas não foram coletadas e aparecem como n/d.',acao:'Consultar o código registrado no log do workflow “Observacoes de conta Meta” e comparar com a documentação da Graph API.'},
 account_unavailable:{problema:'a conta não está disponível (identificador ausente ou conta não vinculada)',impacto:'nenhuma métrica dessa rede foi consultada; ficam como n/d.',acao:'Verificar o vínculo da conta do Instagram com a Página e as credenciais configuradas.'},
 not_executed:{problema:'a consulta não foi executada (dependia de uma etapa anterior ou do limite de requisições)',impacto:'essas métricas ficam como n/d nesta observação.',acao:'Conferir a causa da etapa anterior no log do workflow “Observacoes de conta Meta”.'},
 inconsistente:{problema:'o registro está inconsistente: valor, cobertura, resumo ou data de referência não conferem',impacto:'a observação não é tratada como completa e os valores duvidosos não são considerados coletados.',acao:'Não usar essa observação como completa; verificar dados/contas.json e o workflow “Observacoes de conta Meta”.'},
 validation_error:{problema:'a resposta chegou, mas não passou na validação de integridade',impacto:'os valores foram descartados de propósito para não gravar dado duvidoso; aparecem como n/d.',acao:'Consultar o motivo no registro de cobertura de dados/contas.json e no log do workflow “Observacoes de conta Meta”.'},
 communication_failure:{problema:'falha de comunicação ou limite temporário de requisições',impacto:'a observação do dia ficou sem essas métricas; elas não são recuperadas automaticamente.',acao:'Aguardar a próxima execução. Se persistir, verificar o workflow “Observacoes de conta Meta” e o uso da Graph API.'},
 no_data_available:{problema:'a Meta respondeu sem dados para o dia',impacto:'essas métricas aparecem como n/d, não como zero, e a série diária fica com lacuna.',acao:'Conferir no log do workflow “Observacoes de conta Meta” o motivo registrado por métrica.'},
 sem_registro:{problema:'métricas ausentes sem motivo registrado (observação anterior ao registro de cobertura)',impacto:'a série diária dessas métricas está vazia e aparece como n/d.',acao:'Conferir a próxima execução do workflow “Observacoes de conta Meta”, que já registra o motivo por métrica.'}
};
const nomes=l=>l.map(k=>METRICA_ROTULO[k]||k).join(', ');
function completude(coleta){
 const redes=coleta&&coleta.redes;
 if(!redes||typeof redes!=='object')return null;
 const partes=[],porCodigo={};
 for(const [r,d] of Object.entries(redes)){
  if(!d||typeof d!=='object')continue;
  partes.push((REDE_ROTULO[r]||r)+': '+d.observados+' de '+d.esperados+' itens'+(d.diagnostico&&DIAGNOSTICO_REDE[d.diagnostico]?' ('+DIAGNOSTICO_REDE[d.diagnostico]+')':''));
  for(const [cod,lista] of Object.entries(d.problemas||{})){
   if(!PROBLEMA_TEXTO[cod]||!Array.isArray(lista)||!lista.length)continue;
   (porCodigo[cod]=porCodigo[cod]||[]).push((REDE_ROTULO[r]||r)+': '+nomes(lista));
  }
 }
 const presentes=new Set(Object.keys(porCodigo));
 const notas=PROBLEMA_ORDEM.filter(c=>porCodigo[c]).map(c=>{const t=PROBLEMA_TEXTO[c];return {tipo:'completude-'+c,texto:'Problema: '+t.problema+' — '+porCodigo[c].join('; ')+'. Impacto: '+t.impacto+' Ação recomendada: '+t.acao};});
 const acaoCod=PROBLEMA_ORDEM.find(c=>presentes.has(c));
 const soSeguidores=Object.values(redes).every(d=>d&&d.observados===1);
 const explicacao='O arquivo está atualizado, mas a coleta não está completa ('+partes.join('; ')+').'+(soSeguidores?' Apenas o número de seguidores foi coletado; as métricas de alcance, visualizações e interações (Insights) não foram obtidas.':'')+' Arquivo atualizado não significa que todos os Insights foram coletados.';
 return {explicacao,notas,acao:acaoCod?PROBLEMA_TEXTO[acaoCod].acao:null};
}
function classificarOperacional(fonte,catalogo,cfg,agora){
 const ev=fonte.evidencia,ex=catalogo.execucoes||{},sb=catalogo.supabase||{};
 let arquivo=null,inst=null,execucao=null,falha=null,observacao='';
 if(ev.tipo==='workflow'||ev.arquivo||ev.familia)arquivo=arquivoDe(catalogo,ev,agora);
 const dependeExec=ev.tipo==='workflow',dependeSb=ev.tipo==='supabase';
 const velho=(dependeExec&&blocoVencido(ex,cfg,agora))||(dependeSb&&blocoVencido(sb,cfg,agora));
 if(ev.tipo==='workflow'){
  execucao=(ex.workflows||{})[ev.workflow]||null;
  if(execucao&&execucao.estado&&execucao.estado!=='active')return resultado(fonte,'sem-informacao',{explicacao:'O workflow está desativado no GitHub, então não há coleta agendada.',acao:fonte.acao,ultima:null,notas:notasDe(fonte,arquivo,catalogo,cfg,agora)});
  if(execucao&&execucao.ultima_conclusiva&&execucao.ultima_conclusiva.conclusao!=='success')falha=execucao.ultima_conclusiva;
  if(execucao&&execucao.ultimo_sucesso)inst=instante(execucao.ultimo_sucesso.concluida_em,'hora');
  if(!inst&&arquivo&&arquivo.coletado_em)inst=instante(arquivo.coletado_em,arquivo.precisao);
  if(ex.disponivel===false)observacao=' A consulta às execuções do GitHub falhou na última geração do catálogo; foi usada a última evidência conhecida.';
 }else if(ev.tipo==='arquivo'){
  if(!arquivo&&ev.familia){
   const nome=nomeFamilia(ev.familia,agora),notas=notasDe(fonte,null,catalogo,cfg,agora);
   const horas=(agora.getTime()-inicioDoPeriodoCorrente(ev.familia,agora))/H,n=nivelPorIdade(fonte.frequencia,horas,cfg);
   if(n&&n!=='atualizada')return resultado(fonte,n,{explicacao:'O arquivo do período corrente ('+nome+') ainda não foi gerado, mais de '+Math.floor(horas)+' h depois do início do período.',acao:fonte.acao,notas});
   return resultado(fonte,'sem-informacao',{explicacao:'O arquivo do período corrente ('+nome+') ainda não foi gerado. É esperado logo após a virada do período, até a próxima coleta.',acao:fonte.acao,notas});
  }
  if(arquivo&&arquivo.coletado_em)inst=instante(arquivo.coletado_em,arquivo.precisao);
 }else if(dependeSb){
  const t=(sb.tabelas||{})[ev.tabela];
  if(!t)return resultado(fonte,'sem-informacao',{explicacao:'Não foi possível consultar a última sincronização no Supabase. Isso não comprova falha.',acao:fonte.acao,notas:notasDe(fonte,null,catalogo,cfg,agora)});
  if(t.ultima_sincronizacao)inst=instante(t.ultima_sincronizacao,'hora');
  if(sb.disponivel===false)observacao=' A consulta ao Supabase falhou na última geração do catálogo; foi usada a última sincronização conhecida.';
 }
 const notas=notasDe(fonte,arquivo,catalogo,cfg,agora);
 const ultima=inst?{iso:inst.iso,precisao:inst.precisao,texto:formatar(inst)}:null;
 if(velho)return resultado(fonte,'sem-informacao-atual',{explicacao:'A evidência desta fonte não pôde ser renovada recentemente'+(ultima?'. Última informação conhecida: '+ultima.texto+'.':'.')+' Isso não indica atraso nem falha da fonte.',acao:'Verificar o workflow “Catalogo de fontes” em Actions.',ultima,notas});
 const integr=integridade(ev,arquivo);
 const preservados=ultima?' O painel continua exibindo os últimos dados válidos, de '+formatarData(inst)+'.':'';
 if(integr)return resultado(fonte,'falha',{explicacao:integr+' Uma execução bem-sucedida não oculta esse problema; enquanto ele durar, o painel trata a fonte como “sem dados” (nunca como zero).',acao:fonte.acao,ultima,notas});
 if(falha)return resultado(fonte,'falha',{explicacao:'A última execução concluída do workflow terminou em falha, sem execução bem-sucedida posterior.'+preservados,acao:fonte.acao,ultima,notas});
 if(!inst)return resultado(fonte,'sem-informacao',{explicacao:'Não há registro de data de atualização para esta fonte.'+observacao,acao:fonte.acao,notas});
 const {nivel,horas}=avaliarIdade(fonte,inst,cfg,agora);
 const coleta=arquivo&&arquivo.coleta;
 const parcial=coleta&&coleta.status!==undefined&&coleta.status!=='complete';
 const comp=parcial?completude(coleta):null;
 if(comp)notas.push(...comp.notas);
 if(nivel==='atraso-critico'||nivel==='atraso')return resultado(fonte,nivel,{explicacao:TEXTO[nivel](fonte)+preservados+observacao,acao:fonte.acao,ultima,idadeHoras:horas,notas});
 if(parcial){
  if(comp)return resultado(fonte,'parcial',{explicacao:comp.explicacao+preservados,acao:comp.acao||fonte.acao,ultima,idadeHoras:horas,notas});
  notas.push({tipo:'coleta-parcial',texto:'A última coleta registrou resultado parcial ("'+coleta.status+'"): parte dos dados pode não ter sido obtida.'});
  return resultado(fonte,'parcial',{explicacao:'A última coleta terminou de forma parcial.'+preservados,acao:fonte.acao,ultima,idadeHoras:horas,notas});
 }
 return resultado(fonte,'atualizada',{explicacao:TEXTO.atualizada(fonte)+observacao,acao:null,ultima,idadeHoras:horas,notas});
}
// Catálogo vencido/indisponível: UMA falha do monitoramento, não N atrasos. Mantém a última informação conhecida.
function classificarSemMonitoramento(fonte,catalogo,cfg,agora,estado){
 let ultima=null;
 if(catalogo&&Array.isArray(catalogo.arquivos)){
  const geradoMs=Date.parse(catalogo.gerado_em);
  const base=classificarOperacional(fonte,catalogo,cfg,new Date(Number.isFinite(geradoMs)?geradoMs:agora.getTime()));
  ultima=base.ultima;
 }
 const gerado=catalogo&&instante(catalogo.gerado_em,'hora');
 const expl=estado==='desatualizado'
  ?'O catálogo de monitoramento está desatualizado (gerado em '+formatar(gerado)+'), então o estado atual desta fonte não pode ser confirmado. '+(ultima?'Última informação conhecida: '+ultima.texto+'. ':'')+'Isso não indica atraso nem falha da fonte.'
  :'O monitoramento está indisponível, então o estado desta fonte não pôde ser verificado. Isso não indica falha da fonte e o painel continua funcionando normalmente.';
 return resultado(fonte,'sem-informacao-atual',{explicacao:expl,acao:'Verificar o workflow “Catalogo de fontes” em Actions.',ultima,notas:fonte.conteudo?[{tipo:'completude',texto:'Completude do inventário não verificada: o status mede a atualização da fonte e não prova que todas as publicações foram coletadas.'}]:[]});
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
 const estado=estadoMonitoramento(catalogo,cfg,agora);
 if(estado!=='ok')return classificarSemMonitoramento(fonte,catalogo,cfg,agora,estado);
 return classificarOperacional(fonte,catalogo,cfg,agora);
}
function classificarTodas(cfg,catalogo,agora){
 agora=agora||new Date();
 const itens=cfg.fontes.map(f=>classificar(f,catalogo,cfg,agora));
 return {operacionais:itens.filter(i=>i.categoria==='operacional'),preservadas:itens.filter(i=>i.categoria!=='operacional'),monitoramento:estadoMonitoramento(catalogo,cfg,agora)};
}
// Contagem operacional (NUNCA inclui fontes históricas/legadas/desativadas). Alertas individuais = amarelo + vermelho.
// Falha do monitoramento é UM alerta geral, separado, e não multiplica alertas por fonte.
function resumir(operacionais,monitoramento){
 const r={atualizada:0,atencao:0,falha:0,semInformacao:0,total:operacionais.length};
 for(const i of operacionais){if(i.cor==='verde')r.atualizada++;else if(i.cor==='amarelo')r.atencao++;else if(i.cor==='vermelho')r.falha++;else r.semInformacao++;}
 r.alertas=r.atencao+r.falha;r.monitoramento=monitoramento||'ok';r.alertaGeral=r.monitoramento!=='ok';
 return r;
}
function catalogoTexto(catalogo){
 if(!catalogo)return {texto:'Catálogo indisponível.'};
 return {texto:'Catálogo gerado em '+formatar(instante(catalogo.gerado_em,'hora'))+'.'};
}
// Filtros: rede, origem e situação (cor). Valores vazios = todos.
function filtrar(operacionais,f){
 f=f||{};
 return operacionais.filter(i=>(!f.rede||i.redes.includes(f.rede))&&(!f.origem||i.origemGrupo===f.origem)&&(!f.situacao||i.cor===f.situacao));
}

// ---------- renderização ----------
function campo(rotulo,valor){return '<div><dt>'+esc(rotulo)+'</dt><dd>'+esc(valor)+'</dd></div>';}
function cartaoOperacional(fonte,item){
 const id='st-'+item.id;
 const dl='<dl class="status-campos">'+campo('Origem dos dados',fonte.origem)+campo('Mecanismo de coleta',fonte.coleta)+campo('Mecanismo de armazenamento',fonte.armazenamento)+campo('Mecanismo de atualização',fonte.atualizacao)+campo('Frequência esperada',fonte.frequencia_texto)+campo(item.nivel==='sem-informacao-atual'?'Última informação conhecida':'Última atualização comprovada',item.ultima?item.ultima.texto+(item.idadeHoras!=null&&item.ultima.precisao==='hora'?' · '+idadeTexto(item.idadeHoras):''):'Sem registro')+'</dl>';
 const notas=item.notas.length?'<ul class="status-notas">'+item.notas.map(n=>'<li data-nota="'+esc(n.tipo)+'">'+esc(n.texto)+'</li>').join('')+'</ul>':'';
 const acao=item.acao&&item.cor!=='verde'?'<p class="status-acao"><strong>O que fazer:</strong> '+esc(item.acao)+'</p>':'';
 return '<article class="status-card" data-status="'+item.cor+'" data-nivel="'+esc(item.nivel)+'" data-fonte="'+esc(item.id)+'" data-redes="'+esc(item.redes.join(' '))+'" data-origem="'+esc(item.origemGrupo)+'" aria-labelledby="'+id+'"><header><h3 id="'+id+'">'+esc(fonte.nome)+'</h3><span class="status-selo" data-cor="'+item.cor+'"><span aria-hidden="true">'+item.simbolo+'</span> '+esc(item.rotulo)+'</span></header><p class="status-ident">'+esc(fonte.identificacao)+'</p><p class="status-expl">'+esc(item.explicacao)+'</p>'+acao+dl+notas+'</article>';
}
function cartaoPreservado(fonte,item){
 const id='st-'+item.id;
 return '<article class="status-card status-preservada" data-categoria="'+esc(item.categoria)+'" data-fonte="'+esc(item.id)+'" aria-labelledby="'+id+'"><header><h3 id="'+id+'">'+esc(fonte.nome)+'</h3><span class="status-selo status-selo-neutro">'+esc(item.rotulo)+'</span></header><p class="status-ident">'+esc(fonte.identificacao)+'</p><p class="status-expl">'+esc(item.explicacao)+'</p><dl class="status-campos">'+campo('Origem dos dados',fonte.origem)+campo('Mecanismo de coleta',fonte.coleta)+campo('Mecanismo de armazenamento',fonte.armazenamento)+campo('Mecanismo de atualização',fonte.atualizacao)+campo('Frequência esperada',fonte.frequencia_texto)+campo('Última atualização comprovada',item.ultima?item.ultima.texto:'Sem registro')+'</dl></article>';
}
const CEL={coberto:['●','Com dados'],vazio:['○','Sem registros (resultado válido)'],'sem-arquivo':['–','Sem arquivo ou registro']};
function matrizHTML(catalogo,cfg,agora){
 const c=catalogo&&catalogo.cobertura;
 if(!c||!Array.isArray(c.linhas)||!c.linhas.length)return '<p class="status-nota-geral">A matriz de cobertura não está disponível neste catálogo.</p>';
 const atual=periodoCorrente(agora),corrente=atual.ano+'-Q'+atual.tri;
 const rot=p=>p.replace('-Q',' T');
 const cab=c.periodos.map(p=>'<th scope="col">'+esc(rot(p))+(p===corrente?'<span class="status-em-andamento"> (em andamento)</span>':'')+'</th>').join('');
 const linhas=c.linhas.map(l=>'<tr><th scope="row">'+esc(l.nome)+'</th>'+c.periodos.map(p=>{
  const cel=l.celulas[p]||{estado:'sem-arquivo'},[sim,txt]=CEL[cel.estado]||CEL['sem-arquivo'];
  const det=cel.registros!=null&&cel.estado!=='sem-arquivo'?' ('+cel.registros+' registros)':'';
  return '<td data-estado="'+esc(cel.estado)+'"><span aria-hidden="true">'+sim+'</span><span class="sr-only">'+esc(txt+det)+'</span></td>';}).join('')+'</tr>').join('');
 return '<div class="status-matriz-rolagem" tabindex="0" role="region" aria-label="Matriz de cobertura histórica, role para ver todos os trimestres"><table class="status-matriz"><caption>Cobertura histórica desde '+esc(rot(c.desde))+' por fonte e trimestre</caption><thead><tr><th scope="col">Fonte</th>'+cab+'</tr></thead><tbody>'+linhas+'</tbody></table></div>'+
  '<p class="status-legenda-matriz"><span><span aria-hidden="true">●</span> Com dados</span> <span><span aria-hidden="true">○</span> Sem registros (resultado válido)</span> <span><span aria-hidden="true">–</span> Sem arquivo ou registro</span></p>'+
  '<p class="status-nota-geral">'+esc(c.aviso||'')+' “Sem arquivo” não indica falha nem ausência de atividade: mostra apenas que não há evidência guardada para o período. Trimestres em andamento aparecem parcialmente preenchidos.</p>';
}
// ---------- consumo observado da Graph API (monitoramento; limites internos preventivos, não oficiais da Meta) ----------
const USO_NIVEIS={normal:['verde','✔','Normal'],atencao:['amarelo','!','Atenção'],critico:['vermelho','✖','Crítico'],nd:['cinza','–','N/D']};
const USO_COLUNAS=[['call_count_max','Chamadas (call_count)'],['total_cputime_max','CPU (total_cputime)'],['total_time_max','Tempo (total_time)']];
const num=v=>typeof v==='number'&&Number.isFinite(v)&&v>=0;
function nivelUso(valores,cfg){
 const u=(cfg&&cfg.consumo_api)||{atencao_percentual:50,critico_percentual:80},v=valores.filter(num);
 if(!v.length)return 'nd';const m=Math.max(...v);
 return m>=u.critico_percentual?'critico':m>=u.atencao_percentual?'atencao':'normal';
}
function pct(v){return num(v)?String(Number(v.toLocaleString('en-US',{maximumFractionDigits:1,useGrouping:false})).toString().replace('.',','))+'%':'N/D';}
function usoApiLinhas(uso){
 if(!uso||typeof uso!=='object'||!uso.categorias)return [];
 const c=uso.categorias,linhas=[];
 const bloco=(rotulo,b,extra)=>{if(b&&typeof b==='object')linhas.push({rotulo,b,extra});};
 bloco('Aplicativo (X-App-Usage)',c.app);
 bloco('Página (X-Page-Usage)',c.page);
 if(c.business_use_case&&typeof c.business_use_case==='object')for(const t of Object.keys(c.business_use_case).sort())bloco('Caso de uso: '+t+' (X-Business-Use-Case-Usage)',c.business_use_case[t],true);
 return linhas;
}
function usoApiHTML(catalogo,cfg,agora){
 const arq=catalogo&&Array.isArray(catalogo.arquivos)?catalogo.arquivos.find(a=>a&&a.caminho==='dados/stories.json'):null,uso=arq&&arq.uso_api;
 const aviso='<p class="status-nota-geral">Percentuais de uso informados pela Meta nos cabeçalhos das requisições que o coletor de stories do Instagram já faz (sem requisições adicionais). Os limites <strong>50% (atenção)</strong> e <strong>80% (crítico)</strong> são limites operacionais preventivos internos, <strong>não limites oficiais da Meta</strong>. Máximos das últimas 24 h de execuções; os volumes de chamadas por permissão do painel da Meta não são somados nem equivalem a cota.</p>';
 const linhas=usoApiLinhas(uso);
 const inst=uso&&uso.ultima_medicao?instante(uso.ultima_medicao):null;
 const medidas=uso&&Number.isFinite(uso.execucoes_com_medicao)?uso.execucoes_com_medicao:0,total=uso&&Number.isFinite(uso.execucoes_janela)?uso.execucoes_janela:0;
 const todos=linhas.flatMap(l=>USO_COLUNAS.map(([k])=>l.b[k]));
 // Atualidade: uma medição antiga nunca é apresentada como atual (limite em status-config.json → consumo_api.desatualizada_horas).
 const limiteH=(cfg&&cfg.consumo_api&&Number.isFinite(cfg.consumo_api.desatualizada_horas)?cfg.consumo_api.desatualizada_horas:6);
 const idadeH=inst&&agora?(agora.getTime()-inst.ms)/36e5:null;
 const antiga=linhas.length>0&&(!inst||idadeH===null||idadeH>limiteH||idadeH<-1);
 // Cobertura: respostas da API com cabeçalhos válidos ÷ respostas recebidas (janela de 24 h).
 const u=uso&&typeof uso==='object'?uso:{};
 const rt=Number.isFinite(u.respostas_total)?u.respostas_total:null,rv=Number.isFinite(u.respostas_com_cabecalho)?u.respostas_com_cabecalho:null;
 const cob=u.cobertura==='integral'||u.cobertura==='parcial'||u.cobertura==='nenhuma'?u.cobertura:(medidas>0&&medidas===total?'integral':medidas>0?'parcial':'nenhuma');
 const geral=nivelUso(todos,cfg),[cor0,simb0,rot0]=USO_NIVEIS[geral];
 const [cor,simb,rot]=antiga?['cinza','⏱','Desatualizado']:(geral==='normal'&&cob!=='integral')?['cinza','~','Baixo, cobertura parcial']:[cor0,simb0,rot0];
 const selo='<span class="status-selo" data-cor="'+cor+'" data-uso-nivel="'+geral+'" data-uso-atualidade="'+(antiga?'desatualizada':'atual')+'" data-uso-cobertura="'+cob+'"><span aria-hidden="true">'+simb+'</span> '+rot+'</span>';
 const cobTxt={integral:'integral',parcial:'parcial',nenhuma:'ausente'}[cob];
 const cobHTML='<p class="status-uso-cobertura" data-uso-cobertura="'+cob+'"><strong>Cobertura das medições: '+cobTxt+'.</strong> '+(rt!==null&&rv!==null?rv+' de '+rt+' respostas da API trouxeram cabeçalhos de uso válidos'+(rt?' ('+Math.round(rv/rt*100)+'%)':''):'Quantidade de respostas indisponível (N/D)')+'; '+medidas+' de '+total+' execuções com medição.'+(cob!=='integral'?' <strong>Consumo baixo com cobertura parcial não garante disponibilidade da API.</strong>':'')+'</p>';
 const idadeTxt=antiga?'<p class="status-uso-antiga" role="note"><strong>Medição desatualizada.</strong> '+(inst?'A última medição válida é de '+esc(formatar(inst))+(idadeH!==null&&idadeH>=0?' ('+esc(idadeTexto(idadeH))+')':'')+' e não representa o consumo atual.':'Não há data de medição válida.')+'</p>':'';
 if(!linhas.length){
  return aviso+'<p class="status-uso-resumo">'+selo+' <strong>Sem informações de uso.</strong> Nenhuma execução recente registrou cabeçalhos de uso (N/D, não é zero). Última medição disponível: <strong>n/d</strong>.</p>'+cobHTML;
 }
 const corpo=linhas.map(l=>{
  const n=nivelUso(USO_COLUNAS.map(([k])=>l.b[k]),cfg),[c2,s2,r2]=USO_NIVEIS[n];
  const rec=l.extra&&num(l.b.tempo_recuperacao_max_min)&&l.b.tempo_recuperacao_max_min>0?'<br><span class="status-uso-rec">Recuperação de acesso estimada: '+esc(l.b.tempo_recuperacao_max_min)+' min</span>':'';
  return '<tr data-uso-nivel="'+n+'"><th scope="row">'+esc(l.rotulo)+rec+'</th>'+USO_COLUNAS.map(([k])=>'<td>'+esc(pct(l.b[k]))+'</td>').join('')+'<td><span class="status-selo" data-cor="'+c2+'"><span aria-hidden="true">'+s2+'</span> '+r2+'</span></td></tr>';}).join('');
 return aviso+'<p class="status-uso-resumo">'+selo+' Situação geral pelo maior percentual observado entre todas as dimensões disponíveis. Última medição válida: <strong>'+(inst?esc(formatar(inst)):'n/d')+'</strong>. Janela: últimas '+esc(u.janela_horas||24)+' h de execuções.</p>'+idadeTxt+cobHTML+
  '<div class="status-matriz-rolagem" tabindex="0" role="region" aria-label="Consumo observado da Graph API, role para ver todas as colunas"><table class="status-matriz status-uso"><caption>Consumo observado da Graph API (maior percentual por categoria)</caption><thead><tr><th scope="col">Categoria</th>'+USO_COLUNAS.map(([,t])=>'<th scope="col">'+esc(t)+'</th>').join('')+'<th scope="col">Nível</th></tr></thead><tbody>'+corpo+'</tbody></table></div>';
}
const RESULTADOS={failure:'Falha',timed_out:'Tempo esgotado',cancelled:'Cancelada',startup_failure:'Falha ao iniciar',action_required:'Ação necessária'};
function ocorrenciasHTML(catalogo,cfg){
 const ex=(catalogo&&catalogo.execucoes)||{},ws=ex.workflows||{},dias=cfg.ocorrencias_dias||30;
 const nomes={};for(const f of cfg.fontes){const e=f.evidencia||{};if(e.workflow)nomes[e.workflow]=f.nome;(e.workflows||[]).forEach(w=>{nomes[w]=f.nome;});}
 const todas=[];for(const [w,v] of Object.entries(ws))for(const o of (v.ocorrencias||[]))todas.push({w,nome:nomes[w]||w,...o});
 todas.sort((a,b)=>Date.parse(b.concluida_em)-Date.parse(a.concluida_em));
 const limite='<p class="status-nota-geral"><strong>Limitação:</strong> só há histórico das execuções do GitHub Actions. A automação externa do Metricool e as sincronizações do Supabase não fornecem registros de execução; por isso não aparecem aqui, e a ausência delas na lista não significa ausência de problemas. A proposta de histórico próprio está em docs/modernizacao/E6-STATUS.md.</p>';
 if(!catalogo||!ex.workflows)return '<p class="status-nota-geral">Sem evidência de execuções disponível no momento.</p>'+limite;
 const corpo=todas.length?'<div class="status-matriz-rolagem" tabindex="0" role="region" aria-label="Ocorrências recentes"><table class="status-matriz status-ocorrencias"><caption>Falhas, cancelamentos e outras ocorrências nos últimos '+dias+' dias</caption><thead><tr><th scope="col">Data</th><th scope="col">Rotina</th><th scope="col">Resultado</th><th scope="col">Origem da execução</th></tr></thead><tbody>'+todas.map(o=>'<tr><td>'+esc(formatar(instante(o.concluida_em,'hora')))+'</td><td>'+esc(o.nome)+'</td><td>'+esc(RESULTADOS[o.conclusao]||o.conclusao)+'</td><td>'+esc(o.evento==='schedule'?'Agendada':o.evento==='workflow_dispatch'?'Manual':o.evento)+'</td></tr>').join('')+'</tbody></table></div>'
  :'<p class="status-nota-geral">Nenhuma falha ou cancelamento nas execuções do GitHub Actions nos últimos '+dias+' dias.</p>';
 return corpo+limite;
}
function filtrosHTML(){
 const sel=(id,rotulo,ops)=>'<label for="'+id+'">'+rotulo+'<select id="'+id+'"><option value="">Todas</option>'+ops.map(([v,t])=>'<option value="'+esc(v)+'">'+esc(t)+'</option>').join('')+'</select></label>';
 return '<form class="status-filtros" role="search" aria-label="Filtrar fontes" onsubmit="return false">'+
  sel('flt-rede','Rede social',[['facebook','Facebook'],['instagram','Instagram']])+
  sel('flt-origem','Origem',[['Meta Graph API','Meta Graph API'],['Metricool','Metricool'],['Supabase','Supabase'],['Repositório','Repositório']])+
  sel('flt-situacao','Situação',SITUACOES)+
  '<button type="button" class="button" id="flt-limpar">Limpar filtros</button></form><p class="status-contagem" id="status-contagem" role="status" aria-live="polite"></p>';
}
function paginaHTML(cfg,catalogo,agora){
 const {operacionais,preservadas,monitoramento}=classificarTodas(cfg,catalogo,agora),r=resumir(operacionais,monitoramento),meta=catalogoTexto(catalogo);
 const porId=Object.fromEntries(cfg.fontes.map(f=>[f.id,f]));
 const aviso=monitoramento==='indisponivel'?'<div class="status-aviso" role="status" data-aviso="monitoramento-indisponivel"><strong>Monitoramento indisponível.</strong> Não foi possível carregar o catálogo de fontes. Isso é um alerta do monitoramento, e não de cada fonte: nenhuma fonte foi marcada como atrasada ou com falha. O painel continua funcionando normalmente.</div>'
  :monitoramento==='desatualizado'?'<div class="status-aviso" role="status" data-aviso="monitoramento-desatualizado"><strong>Monitoramento desatualizado.</strong> '+esc(meta.texto)+' O catálogo passou da validade de '+validade(cfg)+' h. É um alerta geral do mecanismo de monitoramento: as fontes ficam “sem informação atual”, com a última informação conhecida e sua data, e não são tratadas como atrasadas. Ação: verificar o workflow “Catalogo de fontes” em Actions.</div>':'';
 const cartao=(cor,rotulo,n)=>'<button type="button" class="status-resumo-item" data-cor="'+cor+'" data-filtro-situacao="'+cor+'" aria-pressed="false"><span class="status-resumo-n">'+n+'</span><span>'+rotulo+'</span></button>';
 const n={verde:r.atualizada,amarelo:r.atencao,vermelho:r.falha,cinza:r.semInformacao};
 const cards='<div class="status-resumo" role="group" aria-label="Resumo das fontes operacionais (clique para filtrar)">'+SITUACOES.map(([c,t])=>cartao(c,t,n[c])).join('')+'</div>';
 const ordem={vermelho:0,amarelo:1,cinza:2,verde:3};
 const lista=operacionais.slice().sort((a,b)=>ordem[a.cor]-ordem[b.cor]);
 return '<section class="status-intro"><h2 id="page-title">Status das coletas</h2><p>Mostra se cada fonte de dados foi atualizada no prazo esperado e, quando a coleta registra isso, se as métricas esperadas foram de fato obtidas. '+esc(meta.texto)+'</p></section>'+aviso+
  '<section aria-label="Resumo"><p class="status-legenda"><span class="status-selo" data-cor="verde"><span aria-hidden="true">✔</span> Atualizada</span> <span class="status-selo" data-cor="amarelo"><span aria-hidden="true">!</span> Atenção (atraso ou coleta parcial)</span> <span class="status-selo" data-cor="vermelho"><span aria-hidden="true">✖</span> Falha confirmada</span> <span class="status-selo" data-cor="cinza"><span aria-hidden="true">?</span> Sem informação suficiente ou atual</span></p>'+cards+
  '<p class="status-nota-geral"><strong>Automação externa:</strong> '+esc(cfg.automacao_externa.descricao+' '+cfg.automacao_externa.limitacao)+'</p><p class="status-nota-geral">Atraso não é o mesmo que falha. Resultados vazios podem ser válidos. Um trimestre em andamento não é atraso. O horário usado é o de Brasília.</p></section>'+
  '<section aria-labelledby="st-operacionais"><h2 id="st-operacionais">Fontes operacionais</h2>'+filtrosHTML()+'<div class="status-lista" id="status-lista">'+lista.map(i=>cartaoOperacional(porId[i.id],i)).join('')+'</div><p class="status-vazio" id="status-vazio" hidden>Nenhuma fonte corresponde aos filtros escolhidos.</p></section>'+
  '<section aria-labelledby="st-api"><h2 id="st-api">Consumo observado da API (Graph)</h2>'+usoApiHTML(catalogo,cfg,agora)+'</section>'+
  '<section aria-labelledby="st-matriz"><h2 id="st-matriz">Cobertura histórica desde 2025</h2>'+matrizHTML(catalogo,cfg,agora)+'</section>'+
  '<section aria-labelledby="st-ocorrencias"><h2 id="st-ocorrencias">Histórico de ocorrências</h2>'+ocorrenciasHTML(catalogo,cfg)+'</section>'+
  '<section aria-labelledby="st-preservadas"><h2 id="st-preservadas">Fontes históricas, suplementos e rotinas legadas</h2><p class="status-nota-geral">Preservadas por decisão institucional. Não entram nas contagens acima, nos filtros nem no contador do menu.</p><div class="status-lista">'+preservadas.map(i=>cartaoPreservado(porId[i.id],i)).join('')+'</div></section>';
}
// Liga filtros e cartões de resumo clicáveis. O estado vai para a URL (?rede=&origem=&situacao=) para compartilhar.
function ligarFiltros(doc,win){
 const rede=doc.getElementById('flt-rede'),origem=doc.getElementById('flt-origem'),sit=doc.getElementById('flt-situacao');
 if(!rede||!origem||!sit)return;
 const cartoes=[...doc.querySelectorAll('#status-lista .status-card')],botoes=[...doc.querySelectorAll('[data-filtro-situacao]')];
 const lerURL=()=>{try{const q=new URLSearchParams(win.location.search);for(const [el,k] of [[rede,'rede'],[origem,'origem'],[sit,'situacao']]){const v=q.get(k);if(v&&[...el.options].some(o=>o.value===v))el.value=v;}}catch(e){}};
 function aplicar(gravar){
  let visiveis=0;
  for(const c of cartoes){
   const ok=(!rede.value||c.dataset.redes.split(' ').includes(rede.value))&&(!origem.value||c.dataset.origem===origem.value)&&(!sit.value||c.dataset.status===sit.value);
   c.hidden=!ok;if(ok)visiveis++;
  }
  for(const b of botoes)b.setAttribute('aria-pressed',String(b.dataset.filtroSituacao===sit.value));
  doc.getElementById('status-contagem').textContent='Mostrando '+visiveis+' de '+cartoes.length+' fontes operacionais.';
  doc.getElementById('status-vazio').hidden=visiveis>0;
  if(gravar){try{const q=new URLSearchParams();if(rede.value)q.set('rede',rede.value);if(origem.value)q.set('origem',origem.value);if(sit.value)q.set('situacao',sit.value);const s=q.toString();win.history.replaceState(null,'',win.location.pathname+(s?'?'+s:''));}catch(e){}}
 }
 for(const el of [rede,origem,sit])el.addEventListener('change',()=>aplicar(true));
 for(const b of botoes)b.addEventListener('click',()=>{sit.value=sit.value===b.dataset.filtroSituacao?'':b.dataset.filtroSituacao;aplicar(true);});
 doc.getElementById('flt-limpar').addEventListener('click',()=>{rede.value=origem.value=sit.value='';aplicar(true);});
 lerURL();aplicar(false);
}
async function buscarJSON(url){try{const r=await fetch(url,{cache:'no-cache'});return r.ok?await r.json():null;}catch(e){return null;}}
async function carregarTudo(){
 const cfg=await buscarJSON('historico/interface/status-config.json');
 if(!cfg)return null;
 const catalogo=typeof CATALOGO!=='undefined'?await CATALOGO.carregar(cfg.catalogo.arquivo):await buscarJSON(cfg.catalogo.arquivo);
 return {cfg,catalogo};
}
async function iniciarMenu(doc){
 const link=doc.querySelector('.nav-item[href="status.html"]');if(!link)return null;
 const t=await carregarTudo();if(!t)return null;
 const todas=classificarTodas(t.cfg,t.catalogo,new Date()),r=resumir(todas.operacionais,todas.monitoramento);
 const antigo=link.querySelector('.nav-badge');if(antigo)antigo.remove();
 let texto=null,rotulo=null;
 if(r.alertaGeral){texto='!';rotulo=r.monitoramento==='desatualizado'?'Monitoramento de coletas desatualizado':'Monitoramento de coletas indisponível';}
 else if(r.alertas){texto=String(r.alertas);rotulo=r.alertas+(r.alertas===1?' alerta de coleta':' alertas de coleta');}
 if(!texto)return r;
 const b=doc.createElement('span');b.className='nav-badge';b.setAttribute('role','img');b.setAttribute('aria-label',rotulo);b.textContent=texto;link.append(b);return r;
}
async function iniciarPagina(doc){
 const alvo=doc.getElementById('status-conteudo');if(!alvo)return;
 const t=await carregarTudo();
 if(!t){alvo.innerHTML='<div class="status-aviso" role="status"><strong>Configuração indisponível.</strong> Não foi possível carregar a configuração do status. O painel continua funcionando normalmente.</div>';return;}
 alvo.innerHTML=paginaHTML(t.cfg,t.catalogo,new Date());
 ligarFiltros(doc,doc.defaultView||window);
}
if(typeof document!=='undefined'&&typeof window!=='undefined'){
 const iniciar=()=>{if(document.body.dataset.pagina==='status')iniciarPagina(document);iniciarMenu(document);};
 if(document.readyState==='loading')document.addEventListener('DOMContentLoaded',iniciar);else iniciar();
}
return {NIVEIS,SITUACOES,instante,formatar,formatarData,idadeTexto,nivelPorIdade,periodoCorrente,nomeFamilia,fimDoPeriodo,estadoMonitoramento,blocoVencido,integridade,motivoLegivel,classificar,classificarTodas,resumir,filtrar,matrizHTML,ocorrenciasHTML,usoApiHTML,nivelUso,paginaHTML,iniciarMenu,iniciarPagina,catalogoTexto};
});
