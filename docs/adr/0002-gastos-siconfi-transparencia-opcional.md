# ADR 0002 — Gastos públicos: SICONFI como fonte principal

- **Status:** aceito
- **Data:** 2026-11-30

## Contexto

O briefing pedia um conjunto de gastos públicos via Portal da Transparência
ou dados.gov.br. Verificação ao vivo (2026-11-30) mostrou:

- `api.portaldatransparencia.gov.br` exige chave (`chave-api-dados`) e não
  resolveu DNS no ambiente de desenvolvimento;
- o download em massa (`dadosabertos-download.cgu.gov.br`) retornou HTTP 403
  (restrição geográfica);
- a API **SICONFI** do Tesouro (`apidatalake.tesouro.gov.br/ords/siconfi/tt/`)
  respondeu 200 **sem chave** e expõe receitas/despesas por ente (UF e
  município), demonstrativo, anexo, conta e valor — com código IBGE.

## Decisão

- **Fonte principal:** SICONFI/Tesouro (RREO — despesa por função), sem chave,
  o que mantém o pipeline semanal realmente autônomo.
- **Portal da Transparência:** conector opcional que usa `RADAR_TRANSPARENCIA_API_KEY`
  quando presente (secret no CI) e, sem a chave, lê amostras versionadas em
  `data/samples/` — demonstrando o padrão "fonte com chave" pedido no briefing.

## Consequências

- (+) CI e o agendamento semanal não dependem de segredos.
- (+) Despesa por função por município conecta diretamente com a página de
  desigualdade regional.
- (−) SICONFI reporta dados contábeis oficiais (entes submetem RREO), com
  defasagem de até ~2 bimestres — documentado como limitação.
