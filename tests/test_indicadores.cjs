const {test} = require("node:test");
const assert = require("node:assert/strict");
const dash = require("../historico/interface/app.js");
const {medidas} = require("../historico/interface/indicadores.js");

test("Stories preservam zero, cobertura parcial e a distinção entre visualizações e impressões", () => {
  const rows = [{metrics:{views:10, replies:0}, provenance:{navigation_available:{exits:4,views:44}}},
    {metrics:{impressions:15, replies:null}}];
  const m = Object.fromEntries(medidas(dash, rows, true, true).map(x => [x.key,x]));
  assert.equal(m.views.value, 10);
  assert.equal(m.replies.value, 0);
  assert.equal(m.replies.coverage, "1/2");
  assert.equal(m.exits.value, 4);
  assert.equal(m.taps_back.value, null);
  assert.equal(rows[0].metrics.exits, undefined);
});
test("Facebook sem métricas de Stories não ganha valores fictícios", () => {
  const m = medidas(dash,[{metrics:{}}],false,true);
  assert.ok(m.every(x=>x.value===null && x.coverage==="0/1"));
  assert.ok(medidas(dash,[],false,true).every(x=>x.coverage==="n/d"));
});
test("indicadores de conteúdo preservam as diferenças entre redes e não somam alcance", () => {
  const r = [{metrics:{reach:12,saved:8,clicks:7}}];
  const keys = ig => medidas(dash,r,ig,false).map(x=>x.key);
  assert.ok(keys(true).includes("saved") && !keys(false).includes("saved"));
  assert.ok(keys(false).includes("clicks") && !keys(true).includes("clicks"));
  assert.ok(!keys(false).includes("reach") && !keys(true).includes("reach"));
});
test("navegação histórica é mantida separada das ações de navegação individuais", () => {
  const rows = [{metrics:{navigation:50}}, {metrics:{},provenance:{navigation_available:{exits:2}}}];
  const m = medidas(dash,rows,true,true);
  assert.equal(m.find(x=>x.key==="navigation").value,50);
  assert.equal(m.find(x=>x.key==="exits").value,2);
});
