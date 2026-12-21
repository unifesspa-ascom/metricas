// Um único conjunto de valores para Análise, prévia, impressão, PDF e Excel.
const IndicadoresAscom = (() => {
  const feed = [
    ["views", "Visualizações"], ["likes", "Curtidas"], ["reactions", "Reações"],
    ["comments", "Comentários"], ["shares", "Compartilhamentos"],
    ["saved", "Salvamentos"], ["clicks", "Cliques"], ["follows", "Seguimentos atribuídos"],
  ];
  const stories = [
    ["views", "Visualizações"], ["replies", "Respostas"], ["likes", "Curtidas"],
    ["profile_visits", "Visitas ao perfil"], ["follows", "Seguimentos atribuídos"],
    ["taps_forward", "Toques para avançar"], ["taps_back", "Toques para voltar"],
    ["exits", "Saídas"], ["navigation", "Navegação informada"],
  ];
  function medidas(dashboard, registros, instagram, story) {
    const campos = story ? (instagram ? stories : stories.slice(0, 2)) :
      feed.filter(([k]) => !(instagram ? ["reactions", "clicks"] : ["likes", "saved", "follows"]).includes(k));
    const rows = story ? registros.map(r => {
      const metrics = {...r.metrics};
      const nav = r.provenance?.navigation_available;
      for (const key of ["taps_forward", "taps_back", "exits"]) {
        if (nav?.[key] != null) metrics[key] = nav[key];
      }
      return {metrics};
    }) : registros;
    return campos.map(([key, label]) => {
      const {value, known, total} = dashboard.metricSum(rows, key);
      return {key, label, value, known, total, coverage: total ? known + "/" + total : "n/d"};
    }).filter(m => m.key !== "navigation" || m.known > 0);
  }
  function notaStories(registros, instagram) {
    if (!registros.length) return "Nenhum Story localizado. A quantidade publicada é desconhecida.";
    if (!instagram) return "O Metricool identifica os registros por horário, formato e ocorrência. A fonte disponível só informa a quantidade.";
    const nav = registros.some(r => r.provenance?.navigation_available);
    return "Contagem provisória. Respostas e comentários do feed são ações distintas. " +
      (nav ? "Toques e saídas do Metricool podem incluir várias ações da mesma conta." :
        "A fonte não detalha avanços, voltas ou saídas neste recorte.");
  }
  return {medidas, notaStories};
})();
if (typeof module !== "undefined") module.exports = IndicadoresAscom;
