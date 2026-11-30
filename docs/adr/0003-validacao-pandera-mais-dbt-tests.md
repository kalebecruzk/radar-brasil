# ADR 0003 — Qualidade de dados: Pandera + testes do dbt

- **Status:** aceito
- **Data:** 2026-11-30

## Contexto

O briefing permite Pandera **ou** Great Expectations, somado aos testes do dbt.
Queremos falhar cedo (formato da fonte mudou → erro claro na ingestão) e ter
garantias nos modelos analíticos.

## Decisão

- **Pandera** na ingestão: valida o schema dos dados normalizados antes de
  gravar o Parquet. A ingestão também verifica o frescor quando há limite
  configurado.
- **Testes dbt** nas camadas staging e marts: unicidade, não nulos, valores
  aceitos e testes específicos dos modelos de gastos.
- Resultados dos testes e datas de referência exportados para
  `dashboard/src/data/qualidade.json`.

## Alternativas consideradas

- **Great Expectations:** mais poderoso (suítes, data docs), porém mais pesado
  e verboso para 3 fontes — o custo de manutenção não se paga neste escopo.
- **Só dbt tests:** não pega mudança de schema na borda (ingestão).

## Consequências

- (+) Dupla barreira: borda (Pandera) e núcleo (dbt).
- (+) Pandera é leve e tipado, casa com mypy strict.
- (−) Dois "dialetos" de qualidade para manter.
