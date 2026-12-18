(function(root,factory){const api=factory();if(typeof module==='object'&&module.exports)module.exports=api;else root.CATALOGO=api;})(globalThis,function(){
'use strict';
// Catálogo de fontes (E6): lista dos arquivos que existem em historico/data/. O painel só pede ao servidor
// os arquivos OPCIONAIS que constam do catálogo, eliminando os 404 esperados. Se o catálogo estiver
// indisponível, inválido ou velho, tudo volta ao comportamento anterior (pede-se o arquivo, como antes).
const ARQUIVO='historico/data/catalogo.json';
const VALIDADE_HORAS=72;           // mesmo valor de status-config.json (catalogo.validade_horas)
const cache=new Map();
const BRT_OFFSET=-3;
function valido(c){return !!c&&typeof c==='object'&&c.schema_version===1&&Array.isArray(c.arquivos)&&typeof c.gerado_em==='string';}
function confiavel(c,agora){
 if(!valido(c))return false;
 const t=Date.parse(c.gerado_em);if(!Number.isFinite(t))return false;
 const idade=((agora instanceof Date?agora.getTime():Date.now())-t)/36e5;
 return idade<=VALIDADE_HORAS;
}
function periodoDoNome(nome){
 let m=/-(\d{4})-q([1-4])\.json$/.exec(nome);if(m)return {ano:+m[1],ordem:+m[1]*4+(+m[2]-1),tipo:'tri'};
 m=/-(\d{4})-(0[1-9]|1[0-2])\.json$/.exec(nome);if(m)return {ano:+m[1],ordem:+m[1]*12+(+m[2]-1),tipo:'mes'};
 return null;
}
// Período corrente no fuso de Brasília (UTC-3, sem horário de verão).
function periodoCorrente(agora){
 const d=new Date((agora instanceof Date?agora:new Date()).getTime()+BRT_OFFSET*36e5);
 const ano=d.getUTCFullYear(),mes=d.getUTCMonth();
 return {tri:ano*4+Math.floor(mes/3),mes:ano*12+mes};
}
// Decide se vale pedir o arquivo opcional `nome` (apenas o nome, sem pasta).
// - sem catálogo confiável: sim (comportamento anterior);
// - listado: sim;
// - não listado: não, exceto períodos corrente/futuros (o arquivo pode ter acabado de ser gerado e o catálogo ainda não);
// - arquivos sem período no nome: sempre sim (não são opcionais por período).
function permitido(catalogo,nome,agora){
 if(!confiavel(catalogo,agora))return true;
 const base=String(nome).split('/').pop();
 if(catalogo.arquivos.some(a=>a&&a.nome===base))return true;
 const p=periodoDoNome(base);if(!p)return true;
 const atual=periodoCorrente(agora);
 return p.ordem>=(p.tipo==='tri'?atual.tri:atual.mes);
}
function carregar(url){
 const chave=url||ARQUIVO;
 if(!cache.has(chave))cache.set(chave,(typeof fetch==='function'?fetch(chave,{cache:'no-cache',signal:typeof AbortSignal!=='undefined'&&AbortSignal.timeout?AbortSignal.timeout(8000):undefined}):Promise.reject(new Error('sem fetch')))
  .then(r=>r.ok?r.json():null).then(c=>valido(c)?c:null).catch(()=>null));
 return cache.get(chave);
}
function limparCache(){cache.clear();}
return {ARQUIVO,VALIDADE_HORAS,valido,confiavel,periodoDoNome,periodoCorrente,permitido,carregar,limparCache};
});
