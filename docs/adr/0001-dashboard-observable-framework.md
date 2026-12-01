# ADR 0001 — Dashboard estático com Observable Framework

- **Status:** aceito
- **Data:** 2026-11-30

## Contexto

O projeto exige um dashboard **estático** publicável no GitHub Pages, com pelo
menos 4 páginas e visual de portfólio. Os candidatos eram Observable Framework
e Evidence.

## Decisão

Usar **Observable Framework** para ler os CSVs exportados dos marts por
`radar export` e o JSON gerado por `radar quality-export` em
`dashboard/src/data/`, sem consultar o DuckDB no dashboard.

## Alternativas consideradas

- **Evidence:** consulta DuckDB nativamente e páginas em Markdown+SQL seriam
  mais curtas. Porém o visual é mais "BI interno", o controle fino de layout é
  menor e o build estático é mais pesado.
- **Streamlit/Gradio:** descartados — não geram site estático.

## Consequências

- (+) Visual comparável aos exemplos do observablehq.com; Observable Plot/D3.
- (+) Contrato explícito entre o warehouse e o dashboard (CSV e JSON).
- (−) Adiciona Node.js à toolchain local (já exigida só para o dashboard).
