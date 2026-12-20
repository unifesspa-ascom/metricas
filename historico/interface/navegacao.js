(function(root,factory){const api=factory();if(typeof module==='object'&&module.exports)module.exports=api;else root.NAVEGACAO=api;})(globalThis,function(){
'use strict';
// Navegação lateral do painel (E1). Estrutura aprovada: 7 destinos em 5 grupos.
// `pronto:false` = destino previsto para uma etapa futura; NÃO é exibido em produção até a etapa correspondente
// (nenhuma página vazia, botão sem função ou destino inexistente). Para liberar um destino basta
// implementar a página e trocar `pronto` para true.
const GRUPOS=[
 {id:'navegacao',rotulo:'Navegação'},
 {id:'redes',rotulo:'Redes sociais'},
 {id:'estrategia',rotulo:'Inteligência estratégica'},
 {id:'contas',rotulo:'Prestação de contas'},
 {id:'sistema',rotulo:'Sistema'}
];
// paginas: em quais páginas do painel o destino funciona (index = painel de métricas; rgi = Indicador RGI; status = Status das coletas).
const DESTINOS=[
 {id:'visao-geral',grupo:'navegacao',rotulo:'Visão geral',icone:'grade',pronto:true,tipo:'link',href:'index.html',paginas:['index','rgi','status','analise','relatorios']},
 {id:'facebook',grupo:'redes',rotulo:'Facebook',icone:'facebook',pronto:true,tipo:'rede',rede:'facebook',href:'index.html?rede=facebook',paginas:['index','rgi','status','analise','relatorios']},
 {id:'instagram',grupo:'redes',rotulo:'Instagram',icone:'instagram',pronto:true,tipo:'rede',rede:'instagram',href:'index.html?rede=instagram',paginas:['index','rgi','status','analise','relatorios']},
 {id:'analise',grupo:'estrategia',rotulo:'Análise estratégica',icone:'grafico',pronto:true,tipo:'link',href:'analise.html',paginas:['index','rgi','status','analise','relatorios']},
 {id:'relatorios',grupo:'contas',rotulo:'Relatórios',icone:'relatorio',pronto:true,tipo:'link',href:'relatorios.html',paginas:['index','rgi','status','analise','relatorios']},
 {id:'rgi',grupo:'contas',rotulo:'Indicador RGI',icone:'rgi',pronto:true,tipo:'link',href:'rgi.html',paginas:['index','rgi','status','analise','relatorios']},
 {id:'status',grupo:'sistema',rotulo:'Status das coletas',icone:'pulso',pronto:true,tipo:'link',href:'status.html',paginas:['index','rgi','status','analise','relatorios']}
];
// Ícones: mesmos traçados e estilo do Clipping (viewBox 24, traço 1,8, 21 px). Constantes internas, sem dados externos.
const ICONES={
 grade:'<rect x="3" y="3" width="7" height="7" rx="1"/><rect x="14" y="3" width="7" height="7" rx="1"/><rect x="3" y="14" width="7" height="7" rx="1"/><rect x="14" y="14" width="7" height="7" rx="1"/>',
 facebook:'<path d="M14 22v-9h3l.5-4H14V7c0-1 .5-1.5 1.5-1.5H18V2h-3c-3 0-5 2-5 5v2H7v4h3v9z"/>',
 instagram:'<rect x="2" y="2" width="20" height="20" rx="5"/><circle cx="12" cy="12" r="4"/><path d="M17.5 6.5h.01"/>',
 grafico:'<path d="M3 3v18h18M6 15l5-6 4 3 6-8"/>',
 relatorio:'<path d="M6 3h8l4 4v14H6zM14 3v5h4M9 16v-3m3 3v-5m3 5v-2"/>',
 rgi:'<path d="M9 3h6v3H9zM8 5H5v16h14V5h-3M8 11l2 2 5-5M8 17h8"/>',
 pulso:'<path d="M3 12h4l3-7 4 14 3-7h4"/>'
};
const BREAKPOINT=850; // mesmo ponto de quebra do Clipping
function visiveis(pagina){return DESTINOS.filter(d=>d.pronto&&d.paginas.includes(pagina));}
function agrupados(pagina){return GRUPOS.map(g=>({...g,itens:visiveis(pagina).filter(d=>d.grupo===g.id)})).filter(g=>g.itens.length);}
function svg(nome){return '<svg aria-hidden="true" focusable="false" viewBox="0 0 24 24">'+ICONES[nome]+'</svg>';}
function esc(s){return String(s).replace(/[&<>"]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]));}
function itemHTML(d,pagina,redeAtiva){
 const ic=svg(d.icone),nome='<span>'+esc(d.rotulo)+'</span>';
 if(d.tipo==='rede'&&pagina==='index')return ''; // abas renderizadas por app.js (role=tab)
 const atual=d.id===pagina?' aria-current="page"':'';
 return '<a class="nav-item" href="'+esc(d.href)+'"'+(d.id==='visao-geral'?' data-destino="visao-geral"':'')+atual+'>'+ic+nome+'</a>';
}
function iconeRede(rede){return svg(rede);}
function html(pagina){
 return agrupados(pagina).map(g=>{
  const rotuloId='nav-grupo-'+g.id;
  const lista=g.id==='redes'&&pagina==='index'
   ?'<div class="tabs" role="tablist" aria-label="Rede social" aria-orientation="vertical" id="tabs"></div>'
   :'<div class="app-nav-lista">'+g.itens.map(d=>itemHTML(d,pagina)).join('')+'</div>';
  return '<div class="app-nav-group" role="group" aria-labelledby="'+rotuloId+'"><p class="app-nav-label" id="'+rotuloId+'">'+esc(g.rotulo)+'</p>'+lista+'</div>';
 }).join('');
}
function montar(doc,pagina){
 const alvo=doc.getElementById('app-nav-inner');if(!alvo)return false;
 alvo.innerHTML='<nav aria-label="Navegação do painel">'+html(pagina)+'</nav>';return true;
}
// Menu recolhível no celular: botão com aria-expanded/aria-controls; Esc fecha e devolve o foco ao botão.
function menuRecolhivel(win,doc){
 const botao=doc.getElementById('nav-toggle'),nav=doc.getElementById('app-nav');if(!botao||!nav)return null;
 const mq=win.matchMedia('(max-width:'+BREAKPOINT+'px)');
 function aplicar(aberto){const mobile=mq.matches;botao.setAttribute('aria-expanded',String(mobile&&aberto));nav.hidden=mobile&&!aberto;}
 let aberto=false;
 function definir(v,devolverFoco){aberto=v;aplicar(v);if(v&&mq.matches){const primeiro=nav.querySelector('[tabindex="0"],a[href],button:not([tabindex="-1"])');if(primeiro)primeiro.focus();}if(!v&&devolverFoco)botao.focus();}
 botao.addEventListener('click',()=>definir(!aberto));
 nav.addEventListener('click',e=>{if(!mq.matches||!e.target.closest('a,button'))return;definir(false);if(e.target.closest('[role=tab]'))focarTitulo(doc);});
 doc.addEventListener('keydown',e=>{if(e.key==='Escape'&&mq.matches&&aberto){const dentro=nav.contains(doc.activeElement)||doc.activeElement===botao;definir(false,dentro);}});
 const mudou=()=>{aberto=false;aplicar(false);};
 if(mq.addEventListener)mq.addEventListener('change',mudou);else mq.addListener(mudou);
 aplicar(false);doc.documentElement.classList.add('nav-js');
 return {definir};
}
// Após escolher uma rede no menu móvel (que se recolhe), o foco vai ao título principal da página selecionada.
function focarTitulo(doc){const h=doc.getElementById('page-title')||doc.querySelector('main h1, main h2');if(!h)return false;if(!h.hasAttribute('tabindex'))h.setAttribute('tabindex','-1');h.focus();return doc.activeElement===h;}
function iniciar(win,doc){
 const pagina=doc.body.dataset.pagina||'index';
 if(pagina==='index'){
  const params=new URLSearchParams(win.location.search);
  const legacy=params.get('acao')==='relatorios'?'relatorios':win.location.hash==='#strategic-analysis'?'analise':null;
  if(legacy){
   params.delete('acao');
   const resto=params.toString();   // compatível com navegadores sem URLSearchParams.size
   win.location.replace(legacy+'.html'+(resto?'?'+resto:''));
   return;
  }
 }
 montar(doc,pagina);menuRecolhivel(win,doc);
}
if(typeof document!=='undefined'&&typeof window!=='undefined')iniciar(window,document);
return {focarTitulo,GRUPOS,DESTINOS,ICONES,BREAKPOINT,visiveis,agrupados,html,iconeRede,montar,menuRecolhivel};
});
