# ADR 0001 — Dashboard estático com Observable Framework

- **Status:** aceito
- **Data:** 2026-11-30

## Contexto

O projeto exige um dashboard **estático** publicável no GitHub Pages, com pelo
menos 4 páginas e visual de portfólio. Os candidatos eram Observable Framework
e Evidence.

## Decisão

Usar **Observable Framework** com *data loaders* que leem os Parquet/marts via
DuckDB e materializam JSON/CSV em `dashboard/src/data/`.

## Alternativas consideradas

- **Evidence:** consulta DuckDB nativamente e páginas em Markdown+SQL seriam
  mais curtas. Porém o visual é mais "BI interno", o controle fino de layout é
  menor e o build estático é mais pesado.
- **Streamlit/Gradio:** descartados — não geram site estático.

## Consequências

- (+) Visual comparável aos exemplos do observablehq.com; Observable Plot/D3.
- (+) Contrato explícito warehouse → viz (loaders), fácil de testar e cachear.
- (−) Adiciona Node.js à toolchain local (já exigida só para o dashboard).
