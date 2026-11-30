# ADR 0001 — Dashboard estático com Observable Framework

- **Status:** aceito
- **Data:** 2026-11-30

## Contexto

O projeto exige um dashboard **estático** publicável no GitHub Pages, com pelo
menos 4 páginas e visual de portfólio. Os candidatos eram Observable Framework
e Evidence.

## Decisão

Usar **Observable Framework** com arquivos de dados gerados antes do build.
`radar export` lê os marts no DuckDB e grava CSVs em `dashboard/src/data/`;
`radar quality-export` grava `qualidade.json` no mesmo diretório. As páginas
consomem esses arquivos com `FileAttachment`, sem consultar o DuckDB.

## Alternativas consideradas

- **Evidence:** consulta DuckDB nativamente e páginas em Markdown+SQL seriam
  mais curtas. Porém o visual é mais "BI interno", o controle fino de layout é
  menor e o build estático é mais pesado.
- **Streamlit/Gradio:** descartados — não geram site estático.

## Consequências

- (+) Visual comparável aos exemplos do observablehq.com; Observable Plot/D3.
- (+) Contrato explícito entre o warehouse e as páginas: CSVs e JSON estáticos.
- (−) Adiciona Node.js à toolchain local (já exigida só para o dashboard).
