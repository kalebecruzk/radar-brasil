# ADR 0003 — Qualidade de dados: Pandera + testes do dbt

- **Status:** aceito
- **Data:** 2026-11-30

## Contexto

O briefing permite Pandera **ou** Great Expectations, somado aos testes do dbt.
Queremos falhar cedo (formato da fonte mudou → erro claro na ingestão) e ter
garantias nos modelos analíticos.

## Decisão

- **Pandera** na ingestão: valida colunas, tipos e domínios dos dados já
  normalizados, antes de gravá-los no Parquet.
- **Frescor** na ingestão: compara a última referência da fonte com o
  limite definido para o conjunto ou a série, depois de gravar o Parquet.
  Se o limite for excedido, a execução falha antes de salvar as novas datas.
- **Testes dbt** em staging e marts: unicidade (incluindo chaves compostas),
  não nulos, valores aceitos e testes dos modelos de gastos, inclusive a
  comparação das somas por nível com o total empenhado da UF.
- `radar quality-export` reúne os resultados dos testes dbt e as datas de
  referência persistidas em `.watermarks.json`, não o resultado da
  checagem de frescor, em `dashboard/src/data/qualidade.json`.

## Alternativas consideradas

- **Great Expectations:** mais poderoso (suítes, data docs), porém mais pesado
  e verboso para 3 fontes — o custo de manutenção não se paga neste escopo.
- **Só dbt tests:** não pega mudança de schema na borda (ingestão).

## Consequências

- (+) Dupla barreira: borda (Pandera) e núcleo (dbt).
- (+) Pandera é leve e tipado, casa com mypy strict.
- (−) Dois "dialetos" de qualidade para manter.
