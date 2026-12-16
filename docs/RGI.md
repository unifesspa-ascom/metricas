# RGI – ASCOM-I02 / IN.PDI.82
A página rgi.html consulta public.metricas_rgi_resumos no projeto Supabase compartilhado. A tabela contém exclusivamente agregados derivados de dados já públicos no GitHub, com RLS e SELECT anônimo; nenhuma credencial privilegiada é publicada. As tabelas do clipping permanecem separadas e inalteradas. A estrutura preliminar de campanhas permanece vazia e sem interface, pois o indicador de alcance de campanha foi retirado do escopo.

## Apuração
`python3 scripts/rgi_snapshot.py` gera os resumos a partir do histórico consolidado, cargas trimestrais Metricool, inventário direto Meta de publicações (quando a rede/trimestre não tem registros Metricool, a partir de Q4/2026) e observações de stories. As listas Metricool e Meta de feed não são combinadas dentro da mesma rede/trimestre; a alternativa é parcial e identificada como `meta_posts`. O histórico consolidado prevalece em cada trimestre. Cada ID distinto na mesma rede é contado uma vez. A coleta de stories é observacional, não comprova cobertura completa; não há inferência de zeros. O resultado institucional G7 é deixado em branco até validação da ficha e demais canais.

`python3 scripts/rgi_snapshot.py --sql` gera um UPSERT restrito à tabela de resumos. Execute somente após checkout atualizado de main e validação; em erro, preserve a versão anterior e informe. Nenhum outro dado é alterado. A sincronização é uma etapa independente da automação diária do Metricool; o painel principal continua consumindo seus arquivos JSON históricos. As métricas não foram migradas integralmente para o banco.

A exportação CSV contém contagens observadas discriminadas por trimestre, rede, formato e fonte. O usuário pode imprimir o relatório e copiar campos sugeridos da planilha oficial.

