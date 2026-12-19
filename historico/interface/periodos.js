/* Períodos, comparações e filtros compartilháveis (E2).
 * Módulo puro: sem DOM, sem rede, sem relógio implícito. Toda função que depende
 * da data recebe `hoje` (AAAA-MM-DD, calendário civil de America/Sao_Paulo).
 * Não define fórmulas novas de indicadores: apenas a álgebra de períodos e a
 * variação (atual − anterior) ÷ anterior × 100 pedida para a E2. */
(function (root, factory) {
  const api = factory();
  if (typeof module === 'object' && module.exports) module.exports = api;
  else root.PERIODOS = api;
})(typeof globalThis !== 'undefined' ? globalThis : this, function () {
  'use strict';

  /* Recorte institucional: nada anterior a 2025 entra em filtros ou comparações. */
  const ANO_MINIMO = 2025;
  const TIPOS = ['ano', 'trimestre', 'mes'];
  const MODOS = ['nenhuma', 'anterior', 'ano-anterior'];
  const NOMES_MODO = {
    'nenhuma': 'Sem comparação',
    'anterior': 'Período imediatamente anterior',
    'ano-anterior': 'Mesmo período do ano anterior'
  };
  /* Rótulos curtos das comparações, adaptados ao tipo de período (campo de seleção legível sem corte). */
  const NOMES_MODO_CURTO = {
    trimestre: {'nenhuma': 'Sem comparação', 'anterior': 'Trimestre anterior', 'ano-anterior': 'Mesmo trimestre do ano anterior'},
    mes: {'nenhuma': 'Sem comparação', 'anterior': 'Mês anterior', 'ano-anterior': 'Mesmo mês do ano anterior'},
    ano: {'nenhuma': 'Sem comparação', 'anterior': 'Ano anterior', 'ano-anterior': 'Ano anterior'}
  };
  function rotuloComparacao(modo, tipo) {
    return (NOMES_MODO_CURTO[tipo] || NOMES_MODO_CURTO.trimestre)[modo] || NOMES_MODO[modo] || '';
  }
  const MESES = ['janeiro', 'fevereiro', 'março', 'abril', 'maio', 'junho', 'julho', 'agosto', 'setembro', 'outubro', 'novembro', 'dezembro'];
  const MESES_CURTOS = ['jan', 'fev', 'mar', 'abr', 'mai', 'jun', 'jul', 'ago', 'set', 'out', 'nov', 'dez'];

  const MOTIVOS = {
    'sem-comparacao': 'Nenhuma comparação selecionada.',
    'atual-invalido': 'O período selecionado é inválido.',
    'atual-futuro': 'O período selecionado ainda não começou.',
    'atual-em-andamento': 'O período selecionado ainda está em andamento; um período incompleto não é comparado diretamente com um período completo.',
    'atual-sem-dados': 'Não há dados do período selecionado.',
    'base-antes-do-recorte': 'O período de comparação seria anterior a 2025, fora do recorte institucional.',
    'base-sem-dados': 'Não há dados do período de comparação.',
    'base-incompleta': 'O período de comparação não tem todos os trimestres disponíveis.',
    'atual-incompleto': 'O período selecionado não tem todos os trimestres disponíveis.'
  };

  const inteiro = n => Number.isInteger(n);
  const dois = n => String(n).padStart(2, '0');
  const bissexto = a => (a % 4 === 0 && a % 100 !== 0) || a % 400 === 0;
  const diasNoMes = (a, m) => [31, bissexto(a) ? 29 : 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31][m - 1];
  const iso = (a, m, d) => a + '-' + dois(m) + '-' + dois(d);

  /* Período: { tipo:'ano'|'trimestre'|'mes', ano, trimestre?, mes? } */
  function criar(tipo, ano, trimestreOuMes) {
    ano = Number(ano);
    if (tipo === 'ano') return { tipo, ano };
    if (tipo === 'mes') { const mes = Number(trimestreOuMes); return { tipo, ano, mes, trimestre: Math.ceil(mes / 3) }; }
    return { tipo: 'trimestre', ano, trimestre: Number(trimestreOuMes) };
  }

  function valido(p) {
    if (!p || !TIPOS.includes(p.tipo) || !inteiro(p.ano) || p.ano < ANO_MINIMO || p.ano > 9999) return false;
    if (p.tipo === 'trimestre') return inteiro(p.trimestre) && p.trimestre >= 1 && p.trimestre <= 4;
    if (p.tipo === 'mes') return inteiro(p.mes) && p.mes >= 1 && p.mes <= 12;
    return true;
  }

  function limites(p) {
    if (!p || !TIPOS.includes(p.tipo) || !inteiro(p.ano)) return null;
    if (p.tipo === 'ano') return { inicio: iso(p.ano, 1, 1), fim: iso(p.ano, 12, 31) };
    if (p.tipo === 'trimestre') {
      if (!inteiro(p.trimestre) || p.trimestre < 1 || p.trimestre > 4) return null;
      const m1 = (p.trimestre - 1) * 3 + 1, m3 = m1 + 2;
      return { inicio: iso(p.ano, m1, 1), fim: iso(p.ano, m3, diasNoMes(p.ano, m3)) };
    }
    if (!inteiro(p.mes) || p.mes < 1 || p.mes > 12) return null;
    return { inicio: iso(p.ano, p.mes, 1), fim: iso(p.ano, p.mes, diasNoMes(p.ano, p.mes)) };
  }

  const paraDias = s => Date.UTC(+s.slice(0, 4), +s.slice(5, 7) - 1, +s.slice(8, 10)) / 86400000;
  const diasEntre = (a, b) => Math.round(paraDias(b) - paraDias(a)) + 1; // inclusivo

  function totalDias(p) { const l = limites(p); return l ? diasEntre(l.inicio, l.fim) : null; }

  /* Período imediatamente anterior, do mesmo tipo (jan → dez do ano anterior; T1 → T4 do ano anterior). */
  function anterior(p) {
    if (p.tipo === 'ano') return criar('ano', p.ano - 1);
    if (p.tipo === 'trimestre') return p.trimestre === 1 ? criar('trimestre', p.ano - 1, 4) : criar('trimestre', p.ano, p.trimestre - 1);
    return p.mes === 1 ? criar('mes', p.ano - 1, 12) : criar('mes', p.ano, p.mes - 1);
  }

  function anoAnterior(p) {
    if (p.tipo === 'ano') return criar('ano', p.ano - 1);
    if (p.tipo === 'trimestre') return criar('trimestre', p.ano - 1, p.trimestre);
    return criar('mes', p.ano - 1, p.mes);
  }

  /* futuro | andamento | completo */
  function situacao(p, hoje) {
    const l = limites(p);
    if (!l) return null;
    return hoje < l.inicio ? 'futuro' : hoje > l.fim ? 'completo' : 'andamento';
  }

  /* Tempo decorrido ≠ cobertura de dados: aqui só calendário. */
  function decorrido(p, hoje) {
    const l = limites(p), total = totalDias(p);
    if (!l) return null;
    const fimEfetivo = hoje < l.inicio ? null : hoje > l.fim ? l.fim : hoje;
    const dias = fimEfetivo ? diasEntre(l.inicio, fimEfetivo) : 0;
    return { inicio: l.inicio, fim: l.fim, fimEfetivo, diasDecorridos: dias, diasTotais: total, percentualTempo: total ? dias / total * 100 : null };
  }

  /* Intervalo realmente observado nos registros (datas AAAA-MM-DD). */
  function observado(datas) {
    const v = (datas || []).filter(d => typeof d === 'string' && /^\d{4}-\d{2}-\d{2}/.test(d)).map(d => d.slice(0, 10)).sort();
    if (!v.length) return null;
    return { inicio: v[0], fim: v[v.length - 1], dias: diasEntre(v[0], v[v.length - 1]) };
  }

  const chave = p => p.tipo === 'ano' ? String(p.ano) : p.tipo === 'trimestre' ? p.ano + ' T' + p.trimestre : p.ano + '-' + dois(p.mes);
  const igual = (a, b) => !!a && !!b && chave(a) === chave(b);

  function rotulo(p) {
    if (!p) return '';
    if (p.tipo === 'ano') return String(p.ano);
    if (p.tipo === 'trimestre') return p.trimestre + 'º trimestre de ' + p.ano;
    return MESES[p.mes - 1][0].toUpperCase() + MESES[p.mes - 1].slice(1) + ' de ' + p.ano;
  }
  function rotuloCurto(p) {
    if (!p) return '';
    if (p.tipo === 'ano') return String(p.ano);
    if (p.tipo === 'trimestre') return p.ano + ' T' + p.trimestre;
    return MESES_CURTOS[p.mes - 1][0].toUpperCase() + MESES_CURTOS[p.mes - 1].slice(1) + '/' + p.ano;
  }

  /* Resolve a base de comparação ou explica por que está bloqueada.
   * ctx.hoje: data civil; ctx.dados(p) → { presente:boolean, completo:boolean } (disponibilidade na base).
   * Comparações com recorte equivalente de período parcial NÃO existem: dependem de metodologia
   * a ser aprovada (docs/modernizacao/E2-FILTROS.md). */
  function resolverComparacao(atual, modo, ctx) {
    const hoje = ctx && ctx.hoje, dados = (ctx && ctx.dados) || (() => ({ presente: true, completo: true }));
    if (!modo || modo === 'nenhuma') return { ok: false, codigo: 'sem-comparacao', motivo: MOTIVOS['sem-comparacao'], base: null };
    if (!MODOS.includes(modo)) return bloqueio('sem-comparacao');
    if (!valido(atual)) return bloqueio('atual-invalido');
    const sit = situacao(atual, hoje);
    if (sit === 'futuro') return bloqueio('atual-futuro');
    if (sit === 'andamento') return bloqueio('atual-em-andamento');
    const dAtual = dados(atual);
    if (!dAtual || !dAtual.presente) return bloqueio('atual-sem-dados');
    if (!dAtual.completo) return bloqueio('atual-incompleto');
    const base = modo === 'anterior' ? anterior(atual) : anoAnterior(atual);
    if (!valido(base)) return bloqueio('base-antes-do-recorte', base);
    if (situacao(base, hoje) !== 'completo') return bloqueio('base-sem-dados', base);
    const dBase = dados(base);
    if (!dBase || !dBase.presente) return bloqueio('base-sem-dados', base);
    if (!dBase.completo) return bloqueio('base-incompleta', base);
    return { ok: true, codigo: 'ok', motivo: '', base, modo };
    function bloqueio(codigo, base) { return { ok: false, codigo, motivo: MOTIVOS[codigo], base: base || null, modo }; }
  }

  /* Variação entre dois resultados {value, known, total, partial}.
   * Retorna { estado, abs, pct, pp, motivo }.
   *  estado: 'ok' | 'sem-variacao' | 'base-zero' | 'nao-interpretavel' | 'nd' | 'parcial' | 'fonte'
   * opcoes.percentual: indicador já expresso em % → diferença em pontos percentuais.
   * opcoes.mudancaFonte: fonte/metodologia diferente entre os períodos. */
  function variacao(atual, base, opcoes) {
    const o = opcoes || {};
    const res = (estado, extra) => Object.assign({ estado, abs: null, pct: null, pp: null, motivo: '' }, extra);
    const num = x => x !== null && x !== undefined && typeof x === 'number' && Number.isFinite(x);
    if (!atual || !base || !num(atual.value) || !num(base.value)) return res('nd', { motivo: 'Dado indisponível em um dos períodos (n/d não é zero).' });
    if (o.mudancaFonte) return res('fonte', { motivo: 'Fonte ou metodologia diferente entre os períodos.' });
    if (atual.partial || base.partial) return res('parcial', { motivo: 'Cobertura incompleta dos valores em ' + (atual.partial && base.partial ? 'ambos os períodos' : atual.partial ? 'um período' : 'um período') + '.' });
    const a = atual.value, b = base.value, abs = a - b;
    if (o.percentual) return res(abs === 0 ? 'sem-variacao' : 'ok', { pp: abs, abs });
    if (a < 0 || b < 0) return res('nao-interpretavel', { abs, motivo: 'Valores negativos: variação percentual não interpretável.' });
    if (b === 0 && a === 0) return res('sem-variacao', { abs: 0 });
    if (b === 0) return res('base-zero', { abs, motivo: 'Base de comparação igual a zero: variação percentual não definida.' });
    return res(abs === 0 ? 'sem-variacao' : 'ok', { abs, pct: abs / b * 100 });
  }

  function formatarPct(pct) {
    if (!Number.isFinite(pct)) return 'n/d';
    const r = Math.round(pct * 10) / 10;
    return (r > 0 ? '+' : r < 0 ? '−' : '') + Math.abs(r).toLocaleString('pt-BR', { minimumFractionDigits: 1, maximumFractionDigits: 1 }) + '%';
  }
  function formatarAbs(n, sufixo) {
    if (!Number.isFinite(n)) return 'n/d';
    return (n > 0 ? '+' : n < 0 ? '−' : '') + Math.abs(n).toLocaleString('pt-BR') + (sufixo || '');
  }

  /* ---------- Filtros em URL ---------- */
  const REDES = ['facebook', 'instagram'];
  const FORMATOS = ['image', 'reel', 'carousel', 'video', 'album', 'link', 'text', 'story'];

  /* Lê os parâmetros (novos e legados). Valores inválidos ou de 2024 são ignorados — nunca viram filtro. */
  function lerURL(busca) {
    const q = new URLSearchParams(String(busca || '').replace(/^\?/, ''));
    const out = {};
    const ano = Number(q.get('ano') ?? q.get('year'));
    if (inteiro(ano) && ano >= ANO_MINIMO && ano <= 9999) out.ano = ano;
    let tipo = q.get('tipo');
    if (tipo === 'anual') tipo = 'ano';
    if (tipo === 'mensal') tipo = 'mes';
    if (TIPOS.includes(tipo)) out.tipo = tipo;
    const tri = Number(q.get('tri') ?? q.get('trimestre') ?? q.get('quarter'));
    if (inteiro(tri) && tri >= 1 && tri <= 4) out.tri = tri;
    const mes = Number(q.get('mes'));
    if (q.get('mes') !== null && inteiro(mes) && mes >= 1 && mes <= 12) out.mes = mes;
    const rede = q.get('rede');
    if (REDES.includes(rede)) out.rede = rede;
    const formato = q.get('formato');
    if (FORMATOS.includes(formato)) out.formato = formato;
    const comparar = q.get('comparar');
    if (MODOS.includes(comparar)) out.comparar = comparar;
    if (out.ano === undefined) { delete out.tri; delete out.mes; delete out.tipo; return out; }
    if (out.tipo === 'mes' && out.mes === undefined) delete out.tipo;
    if (!out.tipo) { if (out.mes !== undefined) out.tipo = 'mes'; else if (out.tri !== undefined) out.tipo = 'trimestre'; }
    return out;
  }

  /* Serializa só o que pertence à página atual e é compatível com o tipo de período. */
  function serializarURL(f) {
    const q = new URLSearchParams();
    if (!f) return '';
    if (f.ano) q.set('ano', String(f.ano));
    if (f.tipo && TIPOS.includes(f.tipo)) q.set('tipo', f.tipo);
    if (f.tipo !== 'ano' && f.tri) q.set('tri', String(f.tri));
    if (f.tipo === 'mes' && f.mes) q.set('mes', String(f.mes));
    if (f.rede && f.rede !== 'facebook') q.set('rede', f.rede);
    if (f.formato && f.formato !== 'all') q.set('formato', f.formato);
    if (f.comparar && f.comparar !== 'nenhuma') q.set('comparar', f.comparar);
    const s = q.toString();
    return s ? '?' + s : '';
  }

  /* Quais controles fazem sentido para a combinação página + tipo de período. */
  function controlesVisiveis({ pagina, tipo, rede } = {}) {
    const painel = pagina === 'painel' || pagina === undefined;
    return {
      ano: true,
      tipo: painel,
      trimestre: painel && tipo !== 'ano',
      mes: painel && tipo === 'mes',
      formato: painel,
      comparar: painel
    };
  }

  return {
    ANO_MINIMO, TIPOS, MODOS, NOMES_MODO, NOMES_MODO_CURTO, rotuloComparacao, MOTIVOS, MESES,
    bissexto, diasNoMes, criar, valido, limites, totalDias, anterior, anoAnterior, situacao, decorrido, observado,
    chave, igual, rotulo, rotuloCurto, resolverComparacao, variacao, formatarPct, formatarAbs, lerURL, serializarURL, controlesVisiveis
  };
});
