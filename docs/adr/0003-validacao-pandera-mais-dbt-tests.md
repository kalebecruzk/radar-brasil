# ADR 0003 — Qualidade de dados: Pandera + testes do dbt

- **Status:** aceito
- **Data:** 2026-11-30

## Contexto

O briefing permite Pandera **ou** Great Expectations, somado aos testes do dbt.
Queremos falhar cedo (formato da fonte mudou → erro claro na ingestão) e ter
garantias nos modelos analíticos.

## Decisão

- **Pandera** nos conectores: valida schema (colunas, tipos, domínios) do
  payload antes de gravar o Parquet — quebra rápida e explícita se a API mudar.
- **dbt tests** (`unique`, `not_null`, `accepted_values`, `relationships` e
  `freshness` de sources) nas camadas staging/marts.
- Resultado dos testes exportado para `dashboard/src/data/qualidade.json`.

## Alternativas consideradas

- **Great Expectations:** mais poderoso (suítes, data docs), porém mais pesado
  e verboso para 3 fontes — o custo de manutenção não se paga neste escopo.
- **Só dbt tests:** não pega mudança de schema na borda (ingestão).

## Consequências

- (+) Dupla barreira: borda (Pandera) e núcleo (dbt).
- (+) Pandera é leve e tipado, casa com mypy strict.
- (−) Dois "dialetos" de qualidade para manter.
