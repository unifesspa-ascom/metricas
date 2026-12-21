'use strict';
// Fonte única dos tokens de cache (?v=) dos scripts compartilhados entre index, análise, relatórios, RGI e status.
// Ao alterar app.js, areas.js, audiencia.js ou navegacao.js, mude o token AQUI e nas páginas; test_tokens_compartilhados.cjs confere.
module.exports = {
  'app.js': 'e4-3',
  'navegacao.js': 'e4-3',
  'areas.js': 'indicadores-1',
  'indicadores.js': 'indicadores-1',
  'audiencia.js': 'e4-3',
};
