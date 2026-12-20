(function(root,factory){const api=factory();if(typeof module==='object'&&module.exports)module.exports=api;else root.INSTITUCIONAL=api;})(globalThis,function(){
'use strict';
// Entrega 2 — camada de leitura dos indicadores institucionais PUBLICADOS (arquivo estático gerado de inst_hom.public_indicator).
// Desativada por padrão: o painel só consulta o arquivo se `habilitado` for true (hoje sempre false; ligar exige autorização).
// Regras: nunca somar valores; nunca preencher lacuna com zero ("ausente" ≠ 0); valor parcial sempre acompanha a cobertura;
// divergência com o painel atual é mostrada, nunca escondida nem "corrigida" em silêncio.
const ARQUIVO='historico/data/institucional-publico.json';
const habilitado=false;
const CAMPOS=['indicador','rede','formato','tipo_periodo','periodo','valor','cobertura','situacao_tecnica','versao','publicado_em'];
function valido(d){
 if(!d||typeof d!=='object'||d.schema_version!==1||!Array.isArray(d.indicadores)||typeof d.gerado_em!=='string')return false;
 return d.indicadores.every(i=>i&&typeof i==='object'&&Object.keys(i).every(k=>CAMPOS.includes(k))&&(i.valor===null||typeof i.valor==='number'));
}
async function carregar(fetchFn,opcoes){
 if(!((opcoes&&opcoes.habilitado)??habilitado))return null;
 try{const r=await fetchFn(ARQUIVO,{cache:'no-cache'});if(!r||!r.ok)return null;const d=await r.json();return valido(d)?d:null;}catch(e){return null;}
}
// Último indicador (maior versão) que combina com o filtro; null se não houver — NUNCA 0.
function buscar(dados,f){
 if(!valido(dados))return null;
 const ok=dados.indicadores.filter(i=>Object.keys(f).every(k=>(i[k]??null)===(f[k]??null)));
 if(!ok.length)return null;
 return ok.reduce((a,b)=>(b.versao>a.versao?b:a));
}
const parcial=i=>!!i&&typeof i.cobertura==='string'&&/parcial/i.test(i.cobertura);
// Apresentação: valor + cobertura + situação; ausente → "n/d".
function apresentar(i,fmt){
 if(!i||i.valor===null)return {texto:'n/d',parcial:false,ressalva:'Sem indicador institucional publicado para este recorte.'};
 const f=fmt||(v=>String(v));
 return {texto:f(i.valor),parcial:parcial(i),ressalva:i.cobertura||null,situacao:i.situacao_tecnica,versao:i.versao,publicado_em:i.publicado_em};
}
// Conciliação com o valor que o painel já exibe: sem institucional → 'sem_institucional' (não é divergência).
function conciliar(valorPainel,i,tolerancia){
 if(!i||i.valor===null)return {estado:'sem_institucional'};
 if(valorPainel===null||valorPainel===undefined)return {estado:'sem_painel',institucional:i.valor};
 const t=tolerancia||0,dif=i.valor-valorPainel;
 return Math.abs(dif)<=t?{estado:'igual',institucional:i.valor,painel:valorPainel}:{estado:'divergente',institucional:i.valor,painel:valorPainel,diferenca:dif,parcial:parcial(i)};
}
return {ARQUIVO,habilitado,valido,carregar,buscar,apresentar,conciliar,parcial};
});
