"use strict";
// Ícones Lucide (ISC).
/* ISC License

Copyright (c) 2026 Lucide Icons and Contributors

Permission to use, copy, modify, and/or distribute this software for any
purpose with or without fee is hereby granted, provided that the above
copyright notice and this permission notice appear in all copies.

THE SOFTWARE IS PROVIDED "AS IS" AND THE AUTHOR DISCLAIMS ALL WARRANTIES
WITH REGARD TO THIS SOFTWARE INCLUDING ALL IMPLIED WARRANTIES OF
MERCHANTABILITY AND FITNESS. IN NO EVENT SHALL THE AUTHOR BE LIABLE FOR
ANY SPECIAL, DIRECT, INDIRECT, OR CONSEQUENTIAL DAMAGES OR ANY DAMAGES
WHATSOEVER RESULTING FROM LOSS OF USE, DATA OR PROFITS, WHETHER IN AN
ACTION OF CONTRACT, NEGLIGENCE OR OTHER TORTIOUS ACTION, ARISING OUT OF
OR IN CONNECTION WITH THE USE OR PERFORMANCE OF THIS SOFTWARE.

---

The following Lucide icons are derived from the Feather project:

airplay, alert-circle, alert-octagon, alert-triangle, aperture, arrow-down-circle, arrow-down-left, arrow-down-right, arrow-down, arrow-left-circle, arrow-left, arrow-right-circle, arrow-right, arrow-up-circle, arrow-up-left, arrow-up-right, arrow-up, at-sign, calendar, cast, check, chevron-down, chevron-left, chevron-right, chevron-up, chevrons-down, chevrons-left, chevrons-right, chevrons-up, circle, clipboard, clock, code, columns, command, compass, corner-down-left, corner-down-right, corner-left-down, corner-left-up, corner-right-down, corner-right-up, corner-up-left, corner-up-right, crosshair, database, divide-circle, divide-square, dollar-sign, download, external-link, feather, frown, hash, headphones, help-circle, info, italic, key, layout, life-buoy, link-2, link, loader, lock, log-in, log-out, maximize, meh, minimize, minimize-2, minus-circle, minus-square, minus, monitor, moon, more-horizontal, more-vertical, move, music, navigation-2, navigation, octagon, pause-circle, percent, plus-circle, plus-square, plus, power, radio, rss, search, server, share, shopping-bag, sidebar, smartphone, smile, square, table-2, tablet, target, terminal, trash-2, trash, triangle, tv, type, upload, x-circle, x-octagon, x-square, x, zoom-in, zoom-out

The MIT License (MIT) (for the icons listed above)

Copyright (c) 2013-present Cole Bemis

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
 */
const I = {
  "file-text":
    '<svg aria-hidden="true"\n  class="lucide lucide-file-text"\n  xmlns="http://www.w3.org/2000/svg"\n  width="24"\n  height="24"\n  viewBox="0 0 24 24"\n  fill="none"\n  stroke="currentColor"\n  stroke-width="2"\n  stroke-linecap="round"\n  stroke-linejoin="round"\n>\n  <path d="M6 22a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2h8a2.4 2.4 0 0 1 1.704.706l3.588 3.588A2.4 2.4 0 0 1 20 8v12a2 2 0 0 1-2 2z" />\n  <path d="M14 2v5a1 1 0 0 0 1 1h5" />\n  <path d="M10 9H8" />\n  <path d="M16 13H8" />\n  <path d="M16 17H8" />\n</svg>',
  printer:
    '<svg aria-hidden="true"\n  class="lucide lucide-printer"\n  xmlns="http://www.w3.org/2000/svg"\n  width="24"\n  height="24"\n  viewBox="0 0 24 24"\n  fill="none"\n  stroke="currentColor"\n  stroke-width="2"\n  stroke-linecap="round"\n  stroke-linejoin="round"\n>\n  <path d="M6 18H4a2 2 0 0 1-2-2v-5a2 2 0 0 1 2-2h16a2 2 0 0 1 2 2v5a2 2 0 0 1-2 2h-2" />\n  <path d="M6 9V3a1 1 0 0 1 1-1h10a1 1 0 0 1 1 1v6" />\n  <rect x="6" y="14" width="12" height="8" rx="1" />\n</svg>',
  download:
    '<svg aria-hidden="true"\n  class="lucide lucide-download"\n  xmlns="http://www.w3.org/2000/svg"\n  width="24"\n  height="24"\n  viewBox="0 0 24 24"\n  fill="none"\n  stroke="currentColor"\n  stroke-width="2"\n  stroke-linecap="round"\n  stroke-linejoin="round"\n>\n  <path d="M12 15V3" />\n  <path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4" />\n  <path d="m7 10 5 5 5-5" />\n</svg>',
  "chevron-left":
    '<svg aria-hidden="true"\n  class="lucide lucide-chevron-left"\n  xmlns="http://www.w3.org/2000/svg"\n  width="24"\n  height="24"\n  viewBox="0 0 24 24"\n  fill="none"\n  stroke="currentColor"\n  stroke-width="2"\n  stroke-linecap="round"\n  stroke-linejoin="round"\n>\n  <path d="m15 18-6-6 6-6" />\n</svg>',
  "chevron-right":
    '<svg aria-hidden="true"\n  class="lucide lucide-chevron-right"\n  xmlns="http://www.w3.org/2000/svg"\n  width="24"\n  height="24"\n  viewBox="0 0 24 24"\n  fill="none"\n  stroke="currentColor"\n  stroke-width="2"\n  stroke-linecap="round"\n  stroke-linejoin="round"\n>\n  <path d="m9 18 6-6-6-6" />\n</svg>',
  expand:
    '<svg aria-hidden="true"\n  class="lucide lucide-expand"\n  xmlns="http://www.w3.org/2000/svg"\n  width="24"\n  height="24"\n  viewBox="0 0 24 24"\n  fill="none"\n  stroke="currentColor"\n  stroke-width="2"\n  stroke-linecap="round"\n  stroke-linejoin="round"\n>\n  <path d="m15 15 6 6" />\n  <path d="m15 9 6-6" />\n  <path d="M21 16v5h-5" />\n  <path d="M21 8V3h-5" />\n  <path d="M3 16v5h5" />\n  <path d="m3 21 6-6" />\n  <path d="M3 8V3h5" />\n  <path d="M9 9 3 3" />\n</svg>',
  "file-spreadsheet":
    '<svg aria-hidden="true"\n  class="lucide lucide-file-spreadsheet"\n  xmlns="http://www.w3.org/2000/svg"\n  width="24"\n  height="24"\n  viewBox="0 0 24 24"\n  fill="none"\n  stroke="currentColor"\n  stroke-width="2"\n  stroke-linecap="round"\n  stroke-linejoin="round"\n>\n  <path d="M6 22a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2h8a2.4 2.4 0 0 1 1.704.706l3.588 3.588A2.4 2.4 0 0 1 20 8v12a2 2 0 0 1-2 2z" />\n  <path d="M14 2v5a1 1 0 0 0 1 1h5" />\n  <path d="M8 13h2" />\n  <path d="M14 13h2" />\n  <path d="M8 17h2" />\n  <path d="M14 17h2" />\n</svg>',
  x: '<svg aria-hidden="true"\n  class="lucide lucide-x"\n  xmlns="http://www.w3.org/2000/svg"\n  width="24"\n  height="24"\n  viewBox="0 0 24 24"\n  fill="none"\n  stroke="currentColor"\n  stroke-width="2"\n  stroke-linecap="round"\n  stroke-linejoin="round"\n>\n  <path d="M18 6 6 18" />\n  <path d="m6 6 12 12" />\n</svg>',
  eye: '<svg aria-hidden="true"\n  class="lucide lucide-eye"\n  xmlns="http://www.w3.org/2000/svg"\n  width="24"\n  height="24"\n  viewBox="0 0 24 24"\n  fill="none"\n  stroke="currentColor"\n  stroke-width="2"\n  stroke-linecap="round"\n  stroke-linejoin="round"\n>\n  <path d="M2.062 12.348a1 1 0 0 1 0-.696 10.75 10.75 0 0 1 19.876 0 1 1 0 0 1 0 .696 10.75 10.75 0 0 1-19.876 0" />\n  <circle cx="12" cy="12" r="3" />\n</svg>',
  "external-link":
    '<svg aria-hidden="true"\n  class="lucide lucide-external-link"\n  xmlns="http://www.w3.org/2000/svg"\n  width="24"\n  height="24"\n  viewBox="0 0 24 24"\n  fill="none"\n  stroke="currentColor"\n  stroke-width="2"\n  stroke-linecap="round"\n  stroke-linejoin="round"\n>\n  <path d="M15 3h6v6" />\n  <path d="M10 14 21 3" />\n  <path d="M18 13v6a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V8a2 2 0 0 1 2-2h6" />\n</svg>',
  "rotate-ccw":
    '<svg aria-hidden="true"\n  class="lucide lucide-rotate-ccw"\n  xmlns="http://www.w3.org/2000/svg"\n  width="24"\n  height="24"\n  viewBox="0 0 24 24"\n  fill="none"\n  stroke="currentColor"\n  stroke-width="2"\n  stroke-linecap="round"\n  stroke-linejoin="round"\n>\n  <path d="M3 12a9 9 0 1 0 9-9 9.75 9.75 0 0 0-6.74 2.74L3 8" />\n  <path d="M3 3v5h5" />\n</svg>',
};
const dashboard = window.HistoricalDashboard;
const today = dashboard.civilToday();
let manifest;
const report = document.body.dataset.pagina === "relatorios";
let data = [],
  stories = [[], []],
  feedFormat = "all",
  aud = [],
  audDate = "",
  audState = "carregando",
  years = [],
  sourceWarning = "";
const $ = (s) => document.querySelector(s),
  names = ["Facebook", "Instagram"],
  colors = ["#1d4ed8", "#a93776"],
  months =
    "Janeiro Fevereiro Março Abril Maio Junho Julho Agosto Setembro Outubro Novembro Dezembro".split(
      " ",
    ),
  tabs = [
    "Desempenho",
    "Destaques",
    "Formatos",
    "Dias e horários",
    "Audiência",
    "Comparativos",
    "Stories",
  ],
  sections = [
    "Resumo dos indicadores",
    "Evolução das publicações",
    "Formatos publicados",
    "Conteúdos em destaque",
    "Stories e navegação",
    "Comparação com o período anterior",
    "Observações metodológicas",
    "Ações nas publicações",
  ],
  models = ["Executivo", "Gerencial", "Completo", "Personalizado"],
  presets = [
    [0, 1, 5, 6],
    [0, 2, 3, 4, 6, 7],
    [0, 1, 2, 3, 4, 5, 6, 7],
  ],
  fmt = (v) => (v == null ? "n/d" : v.toLocaleString("pt-BR")),
  esc = (s) =>
    String(s)
      .replaceAll("&", "&amp;")
      .replaceAll("<", "&lt;")
      .replaceAll(">", "&gt;")
      .replaceAll('"', "&quot;"),
  date = (s) => s.split("-").reverse().join("/"),
  join = (a) => a.join(""),
  btn = (label, action, cls = "") =>
    '<button class="' +
    cls +
    '" onclick="' +
    action +
    '">' +
    label +
    "</button>",
  ic = (i) => I[i] || "",
  neticon = (n) =>
    '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">' +
    (n
      ? '<rect x="3" y="3" width="18" height="18" rx="5"/><circle cx="12" cy="12" r="4"/><circle cx="17.6" cy="6.5" r=".45"/>'
      : '<circle cx="12" cy="12" r="10"/><path d="M10 22v-8H7v-4h3V8q0-5 7-4v3q-4-.5-3 3h3l-1 4h-2v8" fill="currentColor" stroke="none"/>') +
    "</svg>";
let year = 2025,
  span = 12,
  unit = 0,
  network = 2,
  model = 0,
  sel = [...presets[0]],
  note = "",
  tab = 0,
  page = 0,
  pages = [],
  sheets = [],
  metric = 2;
const main = $("#area"),
  dialog = $("dialog"),
  networks = () => (network === 2 ? [0, 1] : [network]),
  start = () => 12 * year + unit * span,
  idx = (d) => +d.slice(0, 4) * 12 + Number(d.slice(5, 7)) - 1,
  inside = (d, s = start()) => idx(d) >= s && idx(d) < s + span,
  rows = (n, s = start()) => data.filter((r) => r[0] == n && inside(r[1], s) && (feedFormat === "all" || r[9].format === feedFormat)),
  partial = () => start() + span > idx(today),
  period = (s = start()) =>
    (span === 12
      ? "Ano de "
      : span === 3
        ? (s % 12) / 3 + 1 + "º trimestre de "
        : months[s % 12] + " de ") + Math.floor(s / 12);
function comparison(n) {
  const type = span === 12 ? "ano" : span === 3 ? "trimestre" : "mes";
  const current = PERIODOS.criar(type, year, unit + 1);
  return PERIODOS.resolverComparacao(current, "anterior", {
    hoje: today,
    dados: (p) => {
      const quarters = p.tipo === "ano" ? [1, 2, 3, 4] : [p.trimestre];
      const month =
        p.tipo === "ano"
          ? 0
          : p.tipo === "mes"
            ? p.mes - 1
            : (p.trimestre - 1) * 3;
      return {
        presente: rows(n, p.ano * 12 + month).length > 0,
        completo: quarters.every((q) =>
          manifest.periods.includes(p.ano + " Q" + q),
        ),
      };
    },
  });
}
function select(label, opts, val, action) {
  return (
    '<select aria-label="' +
    label +
    '" onchange="' +
    action +
    '">' +
    join(
      opts.map(
        ([k, v]) =>
          '<option value="' +
          k +
          '" ' +
          (val == k ? "selected" : "") +
          ">" +
          v +
          "</option>",
      ),
    ) +
    "</select>"
  );
}
const list = (a) => a.map((v, i) => [i, v]);
function filters(report) {
  return (
    '<div class="flex">' +
    select(
      "Periodicidade",
      [
        [12, "Anual"],
        [3, "Trimestral"],
        [1, "Mensal"],
      ],
      span,
      "span=+this.value;unit=0;render()",
    ) +
    select(
      "Ano",
      years.map((y) => [y, y]),
      year,
      "year=+this.value;render()",
    ) +
    (span != 12
      ? select(
          "Período",
          list(span === 3 ? [1, 2, 3, 4].map((x) => x + "º tri.") : months),
          unit,
          "unit=+this.value;render()",
        )
      : "") +
    (report || (tab !== 6 && tab !== 4)
      ? select("Formato do feed", [["all","Todos os formatos"], ...Object.entries(dashboard.FORMAT)
          .filter(([code]) => code !== "story" && data.some(row => row[9].format === code))],
          feedFormat, "feedFormat=this.value;render()")
      : "") +
    '</div><div class="flex">' +
    join(
      [...names, "Ambas"].map((x, i) =>
        btn(x, "network=" + i + ";render()", network == i ? "on" : ""),
      ),
    ) +
    "</div>"
  );
}
function stats(r, i) {
  let a = r.filter((v) => v[i] != null);
  return [
    a.length ? a.reduce((s, v) => s + v[i], 0) : null,
    a.length + "/" + r.length,
  ];
}
const group = (r, f) => {
  let g = Object.create(null);
  for (let v of r) {
    let k = f(v);
    g[k] = (g[k] || 0) + 1;
  }
  return Object.entries(g).sort((a, b) => b[1] - a[1]);
};
function series(r) {
  let count =
    span === 1 ? Math.ceil(new Date(year, unit + 1, 0).getDate() / 7) : span;
  return Array.from({ length: count }, (_, i) => [
    span === 1
      ? "Dias " +
        (i * 7 + 1) +
        "–" +
        Math.min(i * 7 + 7, new Date(year, unit + 1, 0).getDate())
      : months[unit * span + i].slice(0, 3),
    r.filter((x) =>
      span === 1
        ? Math.floor((Number(x[1].slice(-2)) - 1) / 7) == i
        : idx(x[1]) == start() + i,
    ).length || null,
  ]);
}
function storyRows(n) {
  return stories[n].filter(r => inside(r.date));
}
function storyNote(n, list) {
  const failed = n ? manifest.storyLoadFailed : manifest.facebookStoryLoadFailed;
  return (failed ? "A fonte de Stories está indisponível. Apenas os registros carregados são considerados. " : "") +
    IndicadoresAscom.notaStories(list, n);
}
function feedLabel() {
  return feedFormat === "all" ? "Feed e reels" : dashboard.formatLabel(feedFormat);
}
function tableMeasures(list, n, story) {
  const measures = IndicadoresAscom.medidas(dashboard, list, n, story);
  return '<div class="metric-list"><div class="metric-row heading"><span>Indicador</span><span>Valor</span><span>Cobertura</span></div>' +
    measures.map(m => '<div class="metric-row" data-metric="' + m.key + '"><span>' + m.label +
      '</span><b>' + fmt(m.value) + '</b><span class="ratio">' + m.coverage +
      '<span aria-hidden="true"><i style="width:' + (m.total ? 100*m.known/m.total : 0) + '%"></i></span></span></div>').join("") +
    '</div><small>Cobertura indica quantos registros têm valor informado. Os totais com cobertura incompleta são parciais.</small>';
}
function limitNote() {
  return "O bloqueio de comentários no defeso afeta a análise de julho a outubro de 2026.";
}
function affected(n) {
  return n === 1 && start() <= 2026 * 12 + 9 && start() + span > 2026 * 12 + 6;
}
function questions() {
  return '<details class="reading"><summary>Perguntas e limites da análise</summary>' +
    '<h3>Quantas pessoas viram o conteúdo?</h3><p>Visualizações incluem repetições. Para medir público único, consulte o alcance da conta na janela exata. Somar alcances de publicações ou dias conta algumas pessoas mais de uma vez.</p>' +
    '<h3>Como comparar formatos?</h3><p>Considere o número de publicações, a cobertura e o tempo de exposição. Uma amostra pequena ou uma publicação recente pode alterar o ranking. Uma associação entre formato, horário e resultado não comprova causa.</p>' +
    '<h3>Qual é a referência dos horários?</h3><p>Os horários são convertidos para Belém quando há fuso explícito. Os dias usam a data registrada. Stories e audiência são independentes do filtro de formato do feed.</p></details>';
}
function bars(a, suffix = "") {
  let mx = Math.max(...a.map((v) => v[1] || 0), 1);
  return (
    '<div class="series">' +
    join(
      a.map(
        ([k, v]) =>
          "<span>" +
          esc(k) +
          '</span><div class="track"><i style="width:' +
          (100 * v) / mx +
          '%"></i></div><b>' +
          fmt(v) +
          (v == null ? "" : suffix) +
          "</b>",
      ),
    ) +
    "</div>"
  );
}
function ranking(r, i = 2) {
  return r
    .filter((v) => v[i] != null)
    .sort((a, b) => b[i] - a[i])
    .slice(0, 5);
}
function compareText(n) {
  let a = rows(n).length,
    b = rows(n, start() - span).length;
  const result = comparison(n);
  return !result.ok
    ? result.motivo
    : !a || !b
      ? "Sem base comparável."
      : fmt(a) +
        " publicações ante " +
        fmt(b) +
        " em " +
        period(start() - span) +
        " (" +
        ((a / b - 1) * 100).toFixed(1).replace(".", ",") +
        "%).";
}
function panel(n, t) {
  let r = rows(n),
    a = stats(r, 2),
    html = "",
    kpi = (k, v, s) =>
      "<div><small>" +
      k +
      '</small><b class="big">' +
      fmt(v) +
      "</b><small>" +
      s +
      "</small></div>";
  if (t === 0 || t === -1)
    html =
      '<div class="kpis">' +
      kpi("Publicações", r.length || null, feedLabel()) +
      kpi("Visualizações", a[0], a[1] + " com valor") +
      kpi("Compartilhamentos", stats(r, 3)[0], stats(r, 3)[1] + " com valor") +
      "</div><hr><h3>Publicações por " +
      (span === 1 ? "intervalo" : "mês") +
      "</h3>" +
      bars(series(r)) +
      "<hr><h3>Ações nas publicações</h3>" +
      tableMeasures(r.map(v => v[9]), n, false) +
      (affected(n) ? '<p class="caution">' + limitNote() + '</p>' : "");
  if (t === 6) {
    const list = storyRows(n);
    const dates = list.map(x => x.date).sort();
    html = '<div class="story-lead"><div><small>Stories observados</small><b class="big">' +
      fmt(list.length || null) + '</b></div>' +
      (dates.length ? '<div><small>Primeiro e último registro</small><strong>' + date(dates[0]) +
        ' a ' + date(dates.at(-1)) + '</strong></div>' : '') + '</div>' +
      (list.length ? tableMeasures(list, n, true) : '') +
      '<p class="caution">' + esc(storyNote(n, list)) + '</p>';
  }
  if (t === 1)
    html =
      "<p>" +
      stats(r, metric)[1] +
      " publicações com valor informado.</p>" +
      join(
        ranking(r, metric).map(
          (v, i) =>
            '<a class="rank" ' +
            (v[7]
              ? 'href="' +
                esc(v[7]) +
                '" target="_blank" rel="noopener noreferrer"'
              : "") +
            "><b>" +
            (i + 1) +
            "</b><div>" +
            esc(v[6] || v[5] + " de " + date(v[1])) +
            "<br><small>" +
            date(v[1]) +
            " · " +
            fmt(v[metric]) +
            " " +
            (metric === 2 ? "visualizações" : "compartilhamentos") +
            "</small></div>" +
            (v[7] ? ic("external-link") : "") +
            "</a>",
        ),
      );
  if (t === 2)
    html =
      "<p>Publicações por formato</p>" +
      bars(dashboard.contarRotulos(r.map((x) => x[5])));
  if (t === 3) {
    let f = r.filter((x) => x[8] != null);
    html =
      "<p>Dia da semana conforme a data registrada · " +
      f.length +
      "/" +
      r.length +
      " horários disponíveis.</p>" +
      bars(
        group(
          r,
          (x) =>
            ["Dom", "Seg", "Ter", "Qua", "Qui", "Sex", "Sáb"][
              new Date(x[1] + "T12:00").getDay()
            ],
        ),
      ) +
      "<hr><h3>Faixas de horário em Belém</h3>" +
      (f.length ? "" : "<p>n/d · Nenhum horário com fuso confirmado.</p>") +
      bars(
        group(
          f,
          (x) =>
            Math.floor(x[8] / 4) * 4 +
            "h – " +
            (Math.floor(x[8] / 4) * 4 + 3) +
            "h59",
        ),
      ) +
      "<small>Os horários mostram quando a Ascom publicou. Horários sem fuso confirmado ficam de fora. A frequência sozinha não indica o melhor horário.</small>";
  }
  if (t === 4)
    html =
      audState === "carregando"
        ? "<p>Carregando audiência…</p>"
        : !aud[n]?.length
      ? "<p>Audiência indisponível no momento. As demais abas não são afetadas e nenhum valor é substituído por zero.</p>"
      : "<p>Principais cidades do público · " +
        date(audDate) +
        "</p>" +
        bars(aud[n], "%") +
        "<small>Metricool · Fotografia única da audiência, independente do período selecionado.</small>";
  if (t === 5)
    html =
      "<p>" +
      compareText(n) +
      "</p>" +
      (comparison(n).ok
        ? bars([
            ["Atual", r.length || null],
            ["Anterior", rows(n, start() - span).length || null],
          ])
        : "<small>A comparação exige dois períodos encerrados desde 2025.</small>");
  if (!r.length && t !== 4 && t !== 6)
    html =
      "<p>Não há publicações de feed ou reels localizadas neste período. Dados indisponíveis (n/d).</p>";
  return (
    '<section class="card net" style="--c:' +
    colors[n] +
    '"><h2>' +
    neticon(n) +
    names[n] +
    "</h2>" +
    html +
    "</section>"
  );
}
function query() {
  const params = new URLSearchParams(
    PERIODOS.serializarURL({
      ano: year,
      tipo: span === 12 ? "ano" : span === 3 ? "trimestre" : "mes",
      tri: Math.floor((unit * span) / 3) + 1,
      mes: unit + 1,
    }),
  );
  params.set("rede", ["facebook", "instagram", "ambas"][network]);
  if (feedFormat !== "all") params.set("formato", feedFormat);
  if (report ? model === 3 && sel.length === 1 && sel.includes(4) : tab === 6) params.set("aba", "stories");
  return "?" + params;
}
function render() {
  const rep = report;
  const oldFocus = [...main.querySelectorAll("button,select")].indexOf(
    document.activeElement,
  );
  page = 0;
  history.replaceState(null, "", location.pathname + query());
  document
    .querySelectorAll(
      '#app-nav a[href^="analise.html"],#app-nav a[href^="relatorios.html"]',
    )
    .forEach((a) => (a.search = query()));
  main.innerHTML =
    '<div class="row"><h1 id="page-title">' +
    (rep ? "Relatórios" : "Análise estratégica") +
    "</h1>" +
    (rep
      ? btn(ic("rotate-ccw") + " Restaurar padrão", "resetAll()", "ghost")
      : btn(
          ic("file-text") + " Montar relatório",
          "location.href=\'relatorios.html\'+query()",
          "primary",
        )) +
    "</div><p>" +
    (rep
      ? "Escolha o conteúdo e confira as páginas antes de exportar."
      : "Explore os resultados de cada rede por conteúdo, formato e período.") +
    "</p>";
  if (sourceWarning)
    main.insertAdjacentHTML(
      "beforeend",
      '<p role="status">' + esc(sourceWarning) + "</p>",
    );
  if (rep) {
    main.innerHTML +=
      '<div class="split"><section class="card config"><h2><b>1</b> Modelo do relatório</h2><div class="flex">' +
      select(
        "Modelo",
        list(models),
        model,
        "model=+this.value;if(model<3)sel=[...presets[model]];render()",
      ) +
      "</div><hr><h2><b>2</b> Período e redes</h2>" +
      filters(true) +
      '<small>O formato filtra o feed. A seção de Stories inclui todos os Stories do período.</small>' +
      "<hr><h2><b>3</b> Conteúdo do relatório</h2>" +
      join(
        sections.map(
          (s, i) =>
            '<label><input type="checkbox" ' +
            (sel.includes(i) ? "checked " : "") +
            ' onchange="toggle(' +
            i +
            ',this.checked)">' +
            s +
            "</label>",
        ),
      ) +
      "<hr><details " +
      (note ? "open" : "") +
      '><summary>Considerações institucionais</summary><textarea aria-label="Considerações institucionais" maxlength="425" rows="5" placeholder="Acrescente uma observação ao relatório…" oninput="note=this.value;build()">' +
      esc(note) +
      '</textarea></details><div class="actions">' +
      btn(ic("eye") + " Visualizar relatório", "zoom()", "primary output") +
      btn("Salvar modelo", "save()", "ghost") +
      '</div><small role="status" id="saved"></small></section><section class="card preview"><div class="row"><h2>Pré-visualização</h2><div class="flex" id="pager"></div></div><div class="stage" role="region" aria-label="Prévia do relatório" tabindex="0"></div><div class="actions">' +
      actions() +
      '</div><details id="transcript"><summary>Versão em texto</summary><div></div></details></section></div>';
    build();
  } else {
    main.innerHTML +=
      '<section class="bar row">' +
      filters(false) +
      (partial() ? '<span class="badge">Período parcial</span>' : "") +
      "</section>";
    main.innerHTML +=
      '<div class="analysis-tabs">' +
      join(
        tabs.map((t, i) =>
          btn(t, "tab=" + i + ";render()", i === tab ? "on" : ""),
        ),
      ) +
      "</div>" +
      (tab === 1
        ? "<p>" +
          select(
            "Ordenar por",
            [
              [2, "Por visualizações"],
              [3, "Por compartilhamentos"],
            ],
            metric,
            "metric=+this.value;render()",
          ) +
          "</p>"
        : "");
    main.innerHTML +=
      '<div class="' +
      (network === 2 ? "two" : "") +
      '">' +
      join(networks().map((n) => panel(n, tab))) +
      "</div>";
  }
  main
    .querySelectorAll(".analysis-tabs button,.flex button:not(#pager button)")
    .forEach((b) => b.setAttribute("aria-pressed", b.classList.contains("on")));
  main.querySelectorAll(".analysis-tabs").forEach((c) => {
    c.classList.add("ui-abas");
    c.querySelectorAll("button").forEach((b) => b.classList.add("ui-aba"));
  });
  if (!rep && span !== 12 && tab === 0) {
    const details = document.createElement("details");
    details.className = "details";
    details.innerHTML =
      "<summary>Ver indicadores de conta e detalhes do Metricool</summary><p>Os dados da conta abrangem todos os formatos do período.</p>";
    main.append(details);
    details.addEventListener("toggle", () => {
      if (!details.open || details.childElementCount > 2) return;
      for (const n of networks()) {
        const box = document.createElement("section");
        details.append(box);
        box.textContent = "Carregando detalhes…";
        StrategicMetrics.renderDetails(
          box,
          names[n].toLowerCase(),
          year,
          Math.floor((unit * span) / 3) + 1,
          span === 1 ? unit + 1 : null,
        ).catch(() => (box.textContent = "Detalhes indisponíveis."));
      }
    });
  }
  if (!report) main.insertAdjacentHTML("beforeend", questions());
  main.insertAdjacentHTML(
    "beforeend",
    "<footer>Fonte · Inventário do painel desde 2025. Feed e Stories são apresentados separadamente. A cobertura indica registros com valor informado. A completude do inventário não foi verificada. Visualizações incluem repetições. Valores ausentes aparecem como n/d.</footer>",
  );
  if (oldFocus >= 0)
    main
      .querySelectorAll("button,select")
      [oldFocus]?.focus({ preventScroll: true });
}
function resetAll() {
  feedFormat = "all";
  year = years[0];
  unit = model = 0;
  span = 12;
  network = 2;
  note = "";
  sel = [...presets[0]];
  render();
}
function toggle(i, v) {
  sel = v ? [...sel, i] : sel.filter((j) => j !== i);
  model = 3;
  $(".config select").value = 3;
  history.replaceState(null, "", location.pathname + query());
  build();
}
function save() {
  try {
    localStorage.ascomModelo = JSON.stringify({ sel, network, model });
    $("#saved").textContent =
      "Modelo salvo neste navegador para a próxima abertura. O texto livre fica só nesta sessão.";
  } catch {
    $("#saved").textContent = "Armazenamento local indisponível.";
  }
}
function actions() {
  return (
    btn(ic("download") + " Baixar PDF", "pdf()", "primary output") +
    btn(ic("file-spreadsheet") + " Excel", "excel()", "output") +
    btn(ic("printer") + " Imprimir", "printDoc()", "output")
  );
}
function build() {
  pages = [];
  sheets = [];
  const act = sel;
  if (act.length)
    for (let n of networks()) {

      let r = rows(n),
        a = stats(r, 2),
        c,
        y,
        ctx,
        col = colors[n],
        grid = [
          ["Relatório preliminar", names[n]],
          ["Período", period() + (partial() ? " • parcial" : "")],
          ["Formato do feed", feedLabel()],
          ["Fonte", "Inventário do painel · " + date(today)],
        ];
      function line(
        t,
        x,
        y,
        size = 16,
        w = 500,
        color = "#192e24",
        align = "left",
        width = 710,
      ) {
        ctx.font = w + " " + size + "px Montserrat, Arial, sans-serif";
        ctx.fillStyle = color;
        ctx.textAlign = align;
        ctx.fillText(t, x, y, width);
      }
      function rect(x, y, w, h, color) {
        ctx.fillStyle = color;
        ctx.fillRect(x, y, w, h);
      }
      function newPage() {
        c = document.createElement("canvas");
        c.className = "report-page";
        c.width = 1640;
        c.height = 2320;
        ctx = c.getContext("2d");
        ctx.scale(2, 2);
        rect(0, 0, 820, 1160, "white");
        if ($("header img").naturalWidth)
          ctx.drawImage($("header img"), 48, 40, 198, 44);
        line(
          "RELATÓRIO DE REDES SOCIAIS",
          770,
          68,
          15,
          700,
          "#53645c",
          "right",
        );
        rect(48, 103, 724, 2, "#d5ded7");
        line(names[n], 48, 162, 38, 800, col);
        line(
          period() + (partial() ? "  ·  Período parcial" : "") + (feedFormat === "all" ? "" : "  ·  Feed · " + feedLabel()),
          48,
          197,
          21,
          600,
        );
        line(
          "Ascom / Unifesspa     •     Inventário do painel     •     " +
            date(today),
          48,
          1116,
          14,
          500,
        );
        pages.push(c);
        y = 242;
      }
      function section(t, h) {
        if (y + h > 1070) newPage();
        line(t, 48, y, 21, 800);
        grid.push([], [t]);
        y += 23;
      }
      function wrap(t) {
        ctx.font = "500 16px Montserrat, Arial, sans-serif";
        let a = [""];
        for (let word of t.split(/\s+/)) {
          if (ctx.measureText(a.at(-1) + word).width > 700) a.push("");
          a[a.length - 1] += word + " ";
        }
        return a;
      }
      function paragraph(t) {
        let a = wrap(t);
        for (let s of a) {
          if (y > 1068) newPage();
          line(s, 48, y);
          y += 22;
        }
        grid.push([t]);
        y += 14;
      }
      newPage();
      if (act.includes(0)) {
        section("Resumo do período", 155);
        [
          ["Publicações", r.length || null, feedLabel()],
          ["Visualizações", a[0], a[1] + " com valor"],
          ["Compartilhamentos", stats(r, 3)[0], stats(r, 3)[1] + " com valor"],
        ].forEach(([k, v, z], i) => {
          let x = 48 + i * 245;
          rect(x, y, 233, 106, "#f1f5f6");
          rect(x, y, 233, 4, col);
          line(k, x + 13, y + 29, 15, 600);
          line(fmt(v), x + 13, y + 67, 30, 800, col);
          line(z, x + 13, y + 91, 14);
          grid.push([k, v ?? "n/d", z]);
        });
        y += 145;
      }
      if (act.includes(1)) {
        section("Evolução das publicações", 274);
        let g = series(r),
          max = Math.max(1, ...g.map((x) => x[1])),
          w = 716 / g.length;
        for (let [i, [k, v]] of g.entries()) {
          let x = 51 + w * i,
            h = (v * 135) / max;
          rect(x + w * 0.21, y + 170 - h, w * 0.58, h, col);
          line(fmt(v), x + w / 2, y + 159 - h, 15, 700, col, "center");
          line(k, x + w / 2, y + 197, 15, 600, "#41584d", "center");
          grid.push([k, v ?? "n/d"]);
        }
        rect(48, y + 170, 724, 1, "#becdc6");
        y += 246;
      }
      if (act.includes(2)) {
        let g = group(r, (x) => x[5]);
        section("Formatos publicados", g.length * 30 + 62);
        for (let [k, v] of g) {
          line(k, 48, y + 3);
          rect(248, y - 11, (447 * v) / r.length, 14, col);
          line(fmt(v), 766, y + 3, 16, 700, col, "right");
          grid.push([k, v]);
          y += 30;
        }
        if (!g.length) paragraph("Sem publicações localizadas.");
        y += 23;
      }
      if (act.includes(3)) {
        section("Destaques por visualizações", 255);
        let top = ranking(r);
        if (!top.length) paragraph("Visualizações indisponíveis.");
        else {
          line("Entre os registros com valor informado · " + a[1], 48, y, 15);
          y += 32;
          top.forEach((v, i) => {
            let t = v[6] || v[5] + " de " + date(v[1]);
            line(
              i + 1 + ".  " + t.slice(0, 61) + (t.length > 61 ? "…" : ""),
              48,
              y,
              16,
              500,
              "#182821",
              "left",
              594,
            );
            line(fmt(v[2]), 770, y, 16, 700, col, "right");
            grid.push([t, v[2], v[7]]);
            y += 31;
          });
          y += 23;
        }
      }
      function indicatorTable(title, list, story) {
        const measures = IndicadoresAscom.medidas(dashboard, list, n, story);
        section(title, 172 + measures.length * 28);
        if (story) {
          line("Stories observados", 48, y + 8, 16, 600);
          line(fmt(list.length || null), 770, y + 8, 18, 700, col, "right");
          grid.push(["Stories observados", list.length || "n/d"]);
          y += 34;
        }
        if (list.length) {
          for (const m of measures) {
            rect(48, y-8, 722, 25, "#f1f5f6");
            line(m.label, 58, y+11, 15);
            line(fmt(m.value), 535, y+11, 16, 700, col, "right");
            line(m.coverage + " com valor", 758, y+11, 14, 500, "#41584d", "right");
            grid.push([m.label, m.value ?? "n/d", m.coverage + " com valor"]);
            y += 28;
          }
          y += 6;
        }
        if (story) paragraph(storyNote(n, list));
        else if (!list.length) paragraph("Sem publicações localizadas.");
        else if (affected(n)) paragraph(limitNote());
        else y += 21;
      }
      if (act.includes(7)) indicatorTable("Ações nas publicações", r.map(v => v[9]), false);
      if (act.includes(4)) indicatorTable("Stories · " + names[n], storyRows(n), true);
      if (act.includes(5)) {
        section("Comparação com o período anterior", 115);
        paragraph(compareText(n));
      }
      if (note.trim()) {
        section("Considerações institucionais", 270);
        paragraph(note);
      }
      if (act.includes(6)) {
        section("Como ler os dados", 124);
        paragraph(
          "Visualizações incluem repetições. A fração mostra os registros com valor. Totais com cobertura incompleta são parciais. Dados ausentes aparecem como n/d." +
            (n
              ? " A autoria de parte das publicações ainda está em análise."
              : ""),
        );
      }
      sheets.push([names[n], grid]);
    }
  pages.forEach((c, i) => {
    let t = c.getContext("2d");
    t.textAlign = "right";
    t.font = "700 15px Montserrat, Arial, sans-serif";
    t.fillText(i + 1 + " / " + pages.length, 770, 1116);
    c.setAttribute("aria-label", "Prévia da página " + (i + 1));
  });
  const text = $("#transcript div");
  text.replaceChildren();
  for (const [name, grid] of sheets) {
    const heading = document.createElement("h3");
    heading.textContent = name;
    const values = document.createElement("p");
    values.textContent = grid.map((row) => row.join(" · ")).join("\n");
    text.append(heading, values);
  }
  $("#transcript").hidden = !sheets.length;
  show(0);
}
function show(i) {
  page = i;
  let a = $(".stage");
  a.replaceChildren(pages[i] || "Selecione ao menos uma seção disponível.");
  a.scrollTop = 0;
  $("#pager").innerHTML = pages.length
    ? '<button aria-label="Anterior" onclick="show(page-1)" ' +
      (!page ? "disabled" : "") +
      ">" +
      ic("chevron-left") +
      "</button><small>" +
      (page + 1) +
      " de " +
      pages.length +
      '</small><button aria-label="Próxima" onclick="show(page+1)" ' +
      (page === pages.length - 1 ? "disabled" : "") +
      ">" +
      ic("chevron-right") +
      "</button>" +
      btn(ic("expand") + " Ampliar", "zoom()")
    : "";
  document
    .querySelectorAll(".output")
    .forEach((b) => (b.disabled = !pages.length));
}
function copies(el) {
  for (let p of pages) {
    let c = p.cloneNode();
    c.getContext("2d").drawImage(p, 0, 0);
    el.append(c);
  }
}
function zoom() {
  dialog.innerHTML =
    '<div class="row"><div class="actions">' +
    actions() +
    "</div>" +
    btn(ic("x") + " Voltar", "dialog.close()") +
    "</div>";
  copies(dialog);
  dialog.showModal();
  dialog.scrollTop = 0;
}
if (report) {
  window.addEventListener("beforeprint", () => {
    $("#print").replaceChildren();
    copies($("#print"));
  });
  window.addEventListener("afterprint", () => $("#print").replaceChildren());
}
function printDoc() {
  if (dialog.open) dialog.close();
  window.print();
}
function download(blob, ext) {
  const link = document.createElement("a");
  link.href = URL.createObjectURL(blob);
  link.download = "Ascom-" + period().replaceAll(" ", "-") + "." + ext;
  link.click();
  setTimeout(() => URL.revokeObjectURL(link.href), 60000);
}
function excel() {
  const bytes = HistoricalExports.workbook(
    sheets.map(([name, rows]) => ({
      name,
      rows,
      cols: [
        ["title", "Indicador / conteúdo"],
        ["value", "Valor"],
        ["url", "Observação / link"],
      ],
      style: 1,
    })),
  );
  download(
    new Blob([bytes], {
      type: "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    }),
    "xlsx",
  );
}
// Uma imagem JPEG por página A4, sem enviar dados ou textos a serviços externos.
function pdf() {
  const parts = [],
    offsets = [0];
  let length = 0;
  function put(part) {
    parts.push(part);
    length += typeof part === "string" ? part.length : part.byteLength;
  }
  function object(id, text) {
    offsets[id] = length;
    put(id + " 0 obj\n" + text + "\nendobj\n");
  }
  put("%PDF-1.4\n");
  object(1, "<< /Type /Catalog /Pages 2 0 R >>");
  object(
    2,
    "<< /Type /Pages /Count " +
      pages.length +
      " /Kids [" +
      pages.map((_, i) => 3 + i * 3 + " 0 R").join(" ") +
      "] >>",
  );
  pages.forEach((canvas, i) => {
    const id = 3 + i * 3,
      image = Uint8Array.from(
        atob(canvas.toDataURL("image/jpeg", 0.95).split(",")[1]),
        (c) => c.charCodeAt(0),
      );
    const draw = "q 595 0 0 842 0 0 cm /Img Do Q";
    object(
      id,
      "<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] /Resources << /XObject << /Img " +
        (id + 2) +
        " 0 R >> >> /Contents " +
        (id + 1) +
        " 0 R >>",
    );
    object(
      id + 1,
      "<< /Length " + draw.length + " >>\nstream\n" + draw + "\nendstream",
    );
    offsets[id + 2] = length;
    put(
      id +
        2 +
        " 0 obj\n<< /Type /XObject /Subtype /Image /Width " +
        canvas.width +
        " /Height " +
        canvas.height +
        " /ColorSpace /DeviceRGB /BitsPerComponent 8 /Filter /DCTDecode /Length " +
        image.length +
        " >>\nstream\n",
    );
    put(image);
    put("\nendstream\nendobj\n");
  });
  const xref = length;
  put("xref\n0 " + offsets.length + "\n0000000000 65535 f \n");
  for (const offset of offsets.slice(1))
    put(String(offset).padStart(10, "0") + " 00000 n \n");
  put(
    "trailer\n<< /Size " +
      offsets.length +
      " /Root 1 0 R >>\nstartxref\n" +
      xref +
      "\n%%EOF",
  );
  download(new Blob(parts, { type: "application/pdf" }), "pdf");
}
function preferences() {
  let saved = {};
  try {
    saved = PERIODOS.lerURL(sessionStorage.getItem("metricas:filtros") || "");
    const preset = JSON.parse(localStorage.getItem("ascomModelo"));
    if (
      report &&
      preset &&
      [0, 1, 2, 3].includes(preset.model) &&
      [0, 1, 2].includes(preset.network) &&
      Array.isArray(preset.sel) &&
      preset.sel.every(
        (i) => Number.isInteger(i) && i >= 0 && i < sections.length,
      )
    ) {
      ({ sel, network, model } = preset);
    }
  } catch {}
  const url = PERIODOS.lerURL(location.search),
    f = url.ano ? url : saved;
  year = years.includes(f.ano) ? f.ano : years[0];
  span = f.tipo === "ano" ? 12 : f.tipo === "mes" ? 1 : 3;
  unit =
    span === 12
      ? 0
      : span === 1
        ? (f.mes || 1) - 1
        : (f.tri || Math.floor((idx(today) % 12) / 3) + 1) - 1;
  const params = new URLSearchParams(location.search);
  const requested = params.get("rede");
  const format = params.get("formato");
  if (format && format !== "story" && Object.hasOwn(dashboard.FORMAT, format) &&
      data.some(r => r[9].format === format)) feedFormat = format;
  if (params.get("aba") === "stories" || format === "story") {
    if (report) { model = 3; sel = [4]; }
    else tab = 6;
  }
  if (requested === "ambas") network = 2;
  else if (url.rede) network = url.rede === "instagram" ? 1 : 0;
}
async function init() {
  const source = dashboard.createSource();
  const audience = AUDIENCIA.carregar(new URL("historico/data/metricool-audience.json", location.href));
  const base = await source.base;
  let bundle;
  try {
    bundle = await source.instagram();
  } catch {
    bundle = base;
    sourceWarning = "Publicações do Instagram indisponíveis.";
  }
  manifest = bundle.manifest;
  years = [
    ...new Set(
      dashboard
        .navigationPeriods(bundle.manifest)
        .map((p) => Number(p.slice(0, 4)))
        .filter((y) => y >= 2025),
    ),
  ].sort((a, b) => b - a);
  for (const [n, key] of ["facebook", "instagram-posts"].entries()) {
    for (const row of dashboard.uniqueRecords(bundle[key]?.records || [])) {
      if (row.format === "story" || row.year < 2025) continue;
      const stamp = row.published_at;
      const hour =
        stamp &&
        /(Z|[+-]\d\d:\d\d)$/.test(stamp) &&
        Number.isFinite(Date.parse(stamp))
          ? Number(
              new Intl.DateTimeFormat("pt-BR", {
                timeZone: "America/Belem",
                hour: "2-digit",
                hourCycle: "h23",
              }).format(new Date(stamp)),
            )
          : null;
      // Rede, data, métricas do conteúdo, formato, legenda, link e hora verificada.
      data.push([
        n,
        row.date,
        dashboard.metricValue(row, "views"),
        dashboard.metricValue(row, "shares"),
        null,
        dashboard.formatLabel(row.format),
        String(row.title || "")
          .replace(/\s+/g, " ")
          .slice(0, 100),
        HistoricalExports.safeLink(row.url),
        hour,
        row,
      ]);
    }
  }
  stories = ["facebook", "instagram-stories"].map(key =>
    dashboard.uniqueRecords((bundle[key]?.records || []).filter(r => r.format === "story" && r.year >= 2025)));
  if (bundle.manifest.facebookStoryLoadFailed)
    sourceWarning += " A atualização de Stories do Facebook está indisponível.";
  if (bundle.manifest.storyLoadFailed)
    sourceWarning +=
      " A atualização de stories do Instagram está indisponível. Somente os registros carregados entram na contagem.";
  preferences();
  if (report) {
    await Promise.allSettled([
      $("header img").decode(),
      ...[400, 500, 600, 700, 800].map((weight) =>
        document.fonts.load(weight + " 16px Montserrat"),
      ),
    ]);
  }
  render();
  // A audiência carrega à parte: a demora ou a falha dela nunca atrasa a Análise, os Relatórios ou as demais abas.
  audience.then((snapshot) => {
    if (snapshot) {
      audDate = snapshot.collectedOn;
      aud = names.map((n) => AUDIENCIA.cidades(snapshot, n, 5));
    }
    audState = snapshot ? "ok" : "indisponivel";
    if (!report && tab === 4) render();
  });
}
init().catch((error) => {
  console.error(error);
  main.textContent =
    "Não foi possível carregar o painel. Atualize a página para tentar novamente.";
});
