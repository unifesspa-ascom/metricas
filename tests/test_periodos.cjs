const test=require('node:test'),assert=require('node:assert/strict');
const P=require('../historico/interface/periodos.js');
const c=(t,a,x)=>P.criar(t,a,x);
const completo=()=>({presente:true,completo:true});

test('limites: virada de ano, trimestre e anos bissextos',()=>{
 assert.deepEqual(P.limites(c('ano',2026)),{inicio:'2026-01-01',fim:'2026-12-31'});
 assert.deepEqual(P.limites(c('trimestre',2026,4)),{inicio:'2026-10-01',fim:'2026-12-31'});
 assert.deepEqual(P.limites(c('trimestre',2026,1)),{inicio:'2026-01-01',fim:'2026-03-31'});
 assert.equal(P.limites(c('mes',2028,2)).fim,'2028-02-29');
 assert.equal(P.limites(c('mes',2026,2)).fim,'2026-02-28');
 assert.equal(P.limites(c('mes',2100,2)).fim,'2100-02-28');
 assert.equal(P.limites(c('mes',2400,2)).fim,'2400-02-29');
 assert.equal(P.limites(c('trimestre',2026,5)),null);
});
test('meses com números diferentes de dias',()=>{
 const dias=[31,28,31,30,31,30,31,31,30,31,30,31];
 dias.forEach((d,i)=>assert.equal(P.totalDias(c('mes',2026,i+1)),d));
 assert.equal(P.totalDias(c('ano',2026)),365);assert.equal(P.totalDias(c('ano',2028)),366);
 assert.equal(P.totalDias(c('trimestre',2026,1)),90);assert.equal(P.totalDias(c('trimestre',2028,1)),91);
 assert.equal(P.totalDias(c('trimestre',2026,3)),92);assert.equal(P.totalDias(c('trimestre',2026,2)),91);
});
test('período anterior: virada de ano e de trimestre',()=>{
 assert.equal(P.chave(P.anterior(c('trimestre',2026,1))),'2025 T4');
 assert.equal(P.chave(P.anterior(c('trimestre',2026,3))),'2026 T2');
 assert.equal(P.chave(P.anterior(c('mes',2026,1))),'2025-12');
 assert.equal(P.chave(P.anterior(c('mes',2026,3))),'2026-02');
 assert.equal(P.chave(P.anterior(c('ano',2026))),'2025');
});
test('mesmo período do ano anterior',()=>{
 assert.equal(P.chave(P.anoAnterior(c('trimestre',2026,3))),'2025 T3');
 assert.equal(P.chave(P.anoAnterior(c('mes',2026,3))),'2025-03');
 assert.equal(P.chave(P.anoAnterior(c('mes',2028,2))),'2027-02');
});
test('situação: futuro, andamento e completo (inclusive nas bordas)',()=>{
 const t=c('trimestre',2026,4);
 assert.equal(P.situacao(t,'2026-09-30'),'futuro');
 assert.equal(P.situacao(t,'2026-10-01'),'andamento');
 assert.equal(P.situacao(t,'2026-12-31'),'andamento');
 assert.equal(P.situacao(t,'2027-01-01'),'completo');
 assert.equal(P.situacao(c('ano',2026),'2026-12-18'),'andamento');
});
test('tempo decorrido é calendário, não cobertura de dados',()=>{
 const d=P.decorrido(c('trimestre',2026,4),'2026-12-18');
 assert.equal(d.diasDecorridos,79);assert.equal(d.diasTotais,92);assert.equal(d.fimEfetivo,'2026-12-18');
 assert.ok(Math.abs(d.percentualTempo-79/92*100)<1e-9);
 assert.equal(P.decorrido(c('trimestre',2026,2),'2026-12-18').diasDecorridos,91);
 assert.equal(P.decorrido(c('trimestre',2027,1),'2026-12-18').diasDecorridos,0);
 assert.equal(P.decorrido(c('mes',2028,2),'2028-02-10').diasTotais,29);
});
test('intervalo observado vem das datas dos registros',()=>{
 assert.deepEqual(P.observado(['2026-10-05T10:00:00','2026-12-01','x',null]),{inicio:'2026-10-05',fim:'2026-12-01',dias:58});
 assert.equal(P.observado([]),null);
});
test('2024 é inválido e nunca vira base de comparação',()=>{
 assert.equal(P.valido(c('ano',2024)),false);assert.equal(P.valido(c('trimestre',2024,4)),false);
 assert.equal(P.valido(c('ano',2025)),true);
 const ctx={hoje:'2026-12-18',dados:completo};
 for(const [p,m] of [[c('ano',2025),'anterior'],[c('ano',2025),'ano-anterior'],[c('trimestre',2025,1),'anterior'],[c('trimestre',2025,1),'ano-anterior'],[c('mes',2025,1),'anterior'],[c('mes',2025,6),'ano-anterior']]){
  const r=P.resolverComparacao(p,m,ctx);assert.equal(r.ok,false,P.chave(p)+m);assert.equal(r.codigo,'base-antes-do-recorte');
 }
 assert.equal(P.resolverComparacao(c('trimestre',2025,2),'anterior',ctx).ok,true);
 assert.equal(P.chave(P.resolverComparacao(c('trimestre',2025,2),'anterior',ctx).base),'2025 T1');
});
test('anos futuros: sem comparação até começarem; depois seguem automaticamente',()=>{
 const f=P.resolverComparacao(c('ano',2027),'anterior',{hoje:'2026-12-18',dados:completo});
 assert.equal(f.codigo,'atual-futuro');
 assert.equal(P.valido(c('ano',2031)),true);
 const ctx={hoje:'2028-05-10',dados:completo};
 assert.equal(P.chave(P.resolverComparacao(c('trimestre',2028,1),'ano-anterior',ctx).base),'2027 T1');
 assert.equal(P.chave(P.resolverComparacao(c('mes',2029,3),'anterior',{hoje:'2030-01-01',dados:completo}).base),'2029-02');
});
test('períodos completos: exemplos pedidos',()=>{
 const ctx={hoje:'2026-12-18',dados:completo};
 const t=P.resolverComparacao(c('trimestre',2026,3),'anterior',ctx);assert.equal(P.rotuloCurto(t.base),'2026 T2');
 const y=P.resolverComparacao(c('trimestre',2026,3),'ano-anterior',ctx);assert.equal(P.rotuloCurto(y.base),'2025 T3');
 const m=P.resolverComparacao(c('mes',2026,3),'anterior',ctx);assert.equal(P.rotuloCurto(m.base),'Fev/2026');
 const m2=P.resolverComparacao(c('mes',2026,3),'ano-anterior',ctx);assert.equal(P.rotuloCurto(m2.base),'Mar/2025');
 assert.equal(P.rotuloCurto(P.resolverComparacao(c('ano',2026),'anterior',{hoje:'2027-02-01',dados:completo}).base),'2025');
});
test('período incompleto não é comparado com completo',()=>{
 const ctx={hoje:'2026-12-18',dados:completo};
 for(const m of ['anterior','ano-anterior']){
  const r=P.resolverComparacao(c('trimestre',2026,4),m,ctx);assert.equal(r.ok,false);assert.equal(r.codigo,'atual-em-andamento');assert.equal(r.base,null);
 }
 assert.equal(P.resolverComparacao(c('mes',2026,12),'anterior',ctx).codigo,'atual-em-andamento');
 assert.equal(P.resolverComparacao(c('ano',2026),'ano-anterior',ctx).codigo,'atual-em-andamento');
 // dia seguinte ao fim: passa a ser completo
 assert.equal(P.resolverComparacao(c('trimestre',2026,4),'anterior',{hoje:'2027-01-01',dados:completo}).ok,true);
});
test('períodos sem dados ou com cobertura insuficiente',()=>{
 const sem=p=>({presente:P.chave(p)!=='2026 T2',completo:true});
 assert.equal(P.resolverComparacao(c('trimestre',2026,3),'anterior',{hoje:'2026-12-18',dados:sem}).codigo,'base-sem-dados');
 assert.equal(P.resolverComparacao(c('trimestre',2026,2),'anterior',{hoje:'2026-12-18',dados:sem}).codigo,'atual-sem-dados');
 const inc=p=>({presente:true,completo:P.chave(p)!=='2025'});
 assert.equal(P.resolverComparacao(c('ano',2026),'anterior',{hoje:'2027-03-01',dados:inc}).codigo,'base-incompleta');
 assert.equal(P.resolverComparacao(c('ano',2025),'anterior',{hoje:'2027-03-01',dados:inc}).codigo,'atual-incompleto');
 assert.equal(P.resolverComparacao(c('trimestre',2026,3),'nenhuma',{hoje:'2026-12-18'}).codigo,'sem-comparacao');
 assert.equal(P.resolverComparacao(c('ano',2024),'anterior',{hoje:'2026-12-18'}).codigo,'atual-invalido');
});
const v=(value,known=1,total=1)=>({value,known,total,partial:known<total});
test('variação: fórmula (atual − anterior) ÷ anterior × 100',()=>{
 const r=P.variacao(v(150),v(100));assert.equal(r.estado,'ok');assert.equal(r.pct,50);assert.equal(r.abs,50);
 assert.equal(P.variacao(v(50),v(100)).pct,-50);
 assert.equal(P.variacao(v(100),v(100)).estado,'sem-variacao');
 assert.equal(P.formatarPct(12.345),'+12,3%');assert.equal(P.formatarPct(-5),'−5,0%');
});
test('variação: base zero, ambos zero, negativos, n/d, parcial, fonte',()=>{
 const bz=P.variacao(v(10),v(0));assert.equal(bz.estado,'base-zero');assert.equal(bz.pct,null);assert.equal(bz.abs,10);
 const zz=P.variacao(v(0),v(0));assert.equal(zz.estado,'sem-variacao');assert.equal(zz.pct,null);assert.equal(zz.abs,0);
 const neg=P.variacao(v(-5),v(10));assert.equal(neg.estado,'nao-interpretavel');assert.equal(neg.pct,null);assert.equal(neg.abs,-15);
 assert.equal(P.variacao(v(null),v(10)).estado,'nd');assert.equal(P.variacao(v(10),null).estado,'nd');
 const par=P.variacao(v(10,2,5),v(10));assert.equal(par.estado,'parcial');assert.equal(par.pct,null);assert.equal(par.abs,null);
 assert.equal(P.variacao(v(10),v(5),{mudancaFonte:true}).estado,'fonte');
 for(const r of [bz,zz,neg,par,P.variacao(v(NaN),v(1)),P.variacao(v(Infinity),v(1))]){assert.ok(r.pct===null||Number.isFinite(r.pct));assert.ok(r.abs===null||Number.isFinite(r.abs));}
 assert.equal(P.variacao(v(0),v(null)).estado,'nd'); // n/d ≠ zero
});
test('variação: indicador percentual usa pontos percentuais, nunca %',()=>{
 const r=P.variacao(v(12.5),v(10),{percentual:true});assert.equal(r.pp,2.5);assert.equal(r.pct,null);
 assert.equal(P.variacao(v(8),v(0),{percentual:true}).pct,null);
});
test('URL: ler, serializar e preservar URLs antigas',()=>{
 assert.deepEqual(P.lerURL('?rede=instagram'),{rede:'instagram'});
 assert.deepEqual(P.lerURL(''),{});
 const f=P.lerURL('?ano=2026&tipo=mes&tri=3&mes=8&rede=instagram&formato=reel&comparar=anterior');
 assert.deepEqual(f,{ano:2026,tipo:'mes',tri:3,mes:8,rede:'instagram',formato:'reel',comparar:'anterior'});
 assert.equal(P.serializarURL(f),'?ano=2026&tipo=mes&tri=3&mes=8&rede=instagram&formato=reel&comparar=anterior');
 assert.equal(P.serializarURL({ano:2026,tipo:'ano',tri:3,rede:'facebook',formato:'all',comparar:'nenhuma'}),'?ano=2026&tipo=ano');
 assert.deepEqual(P.lerURL('?year=2026&quarter=2'),{ano:2026,tri:2,tipo:'trimestre'});
});
test('URL: 2024, lixo e valores inválidos são ignorados',()=>{
 for(const q of ['?ano=2024','?year=2024&quarter=1&periodo=2024Q1','?ano=2024&tri=1&tipo=trimestre','?ano=abc&tri=9&mes=13&rede=tiktok&comparar=2024&formato=x'])
  assert.equal(P.lerURL(q).ano,undefined,q);
 const r=P.lerURL('?ano=2026&tri=9&mes=13&rede=tiktok&comparar=2024&formato=x&tipo=semana');
 assert.deepEqual(r,{ano:2026});
 assert.deepEqual(P.lerURL('?tri=2&mes=4&tipo=mes'),{}); // sem ano não há período
});
test('controles pertinentes por tipo de período e rede',()=>{
 assert.deepEqual(P.controlesVisiveis({pagina:'painel',tipo:'ano',rede:'facebook'}),{ano:true,tipo:true,trimestre:false,mes:false,formato:true,comparar:true});
 assert.equal(P.controlesVisiveis({pagina:'painel',tipo:'mes',rede:'instagram'}).mes,true);
 assert.equal(P.controlesVisiveis({pagina:'painel',tipo:'mes',rede:'instagram'}).formato,true);
 assert.equal(P.controlesVisiveis({pagina:'painel',tipo:'trimestre',rede:'instagram'}).mes,false);
 const rgi=P.controlesVisiveis({pagina:'rgi',tipo:'trimestre'});assert.equal(rgi.comparar,false);assert.equal(rgi.formato,false);
});
