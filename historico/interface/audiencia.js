(function(root,factory){const api=factory();if(typeof module==='object'&&module.exports)module.exports=api;else root.AUDIENCIA=api;})(globalThis,function(){
'use strict';
// Dados de audiência compartilhados (Metricool, retrato datado). Usado pelo painel das redes (audience.js, análise individual) e
// pela Análise estratégica (areas.js, comparação entre redes). Um único carregamento, validação e normalização; cada página
// decide como apresentar. O retrato não acompanha o período selecionado.
const dataValida=s=>typeof s==='string'&&/^\d{4}-\d\d-\d\d$/.test(s);
function valido(s){return !!s&&typeof s==='object'&&dataValida(s.collectedOn)&&!!s.networks&&typeof s.networks==='object';}
const cache=new Map();
// Uma requisição por URL em cada página; falha de rede ou arquivo inválido → null (nunca zeros inventados).
const LIMITE_MS=12000;
function carregar(url,fetchFn,opcoes){
 const chave=String(url);
 if(!cache.has(chave)){
  const f=fetchFn||(typeof fetch==='function'?fetch.bind(globalThis):null),ms=(opcoes&&opcoes.limiteMs)??LIMITE_MS;
  let timer;
  const prazo=new Promise(r=>{timer=setTimeout(()=>r(null),ms);});          // demora excessiva = indisponível (nunca bloqueia quem chamou)
  const leitura=(f?Promise.resolve().then(()=>f(chave)).then(r=>r&&r.ok?r.json():null).then(s=>valido(s)?s:null):Promise.resolve(null)).catch(()=>null);
  cache.set(chave,Promise.race([leitura,prazo]).finally(()=>clearTimeout(timer)));
 }
 return cache.get(chave);
}
const dataBR=s=>valido(s)?s.collectedOn.split('-').reverse().join('/'):'';
const rede=(s,nome)=>valido(s)?s.networks[String(nome).toLowerCase()]||null:null;
const lista=(rows,n)=>(Array.isArray(rows)?rows:[]).filter(v=>Array.isArray(v)&&typeof v[0]==='string'&&Number.isFinite(v[1])).slice(0,n??Infinity);
const cidades=(s,nome,n)=>lista(rede(s,nome)?.cities,n);
const paises=(s,nome,n)=>lista(rede(s,nome)?.countries,n);
const horas=(s,nome)=>rede(s,nome)?.hours??null;
return {valido,carregar,dataBR,rede,cidades,paises,horas};
});
