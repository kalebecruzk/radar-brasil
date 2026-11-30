# Registros de decisões de arquitetura (ADRs)

Esta pasta guarda os ADRs (*Architecture Decision Records*) do radar-brasil: documentos curtos que registram uma decisão importante, o contexto em que foi tomada e suas consequências.

## Como criar um ADR

1. Copie [`modelo.md`](modelo.md) para um novo arquivo `NNNN-titulo-curto.md`, usando o próximo número da sequência.
2. Preencha as seções e comece com o status **Proposto**.
3. Abra um PR com o ADR; ao ser aceito, mude o status para **Aceito**.
4. Adicione o ADR ao índice abaixo.

ADRs não são apagados: quando uma decisão muda, crie um novo ADR e marque o antigo como **Substituído por NNNN**.

## Índice

| Nº | Título | Status | Data |
| --- | --- | --- | --- |
| [0001](0001-dashboard-observable-framework.md) | Dashboard estático com Observable Framework | Aceito | 2026-11-30 |
| [0002](0002-gastos-siconfi-transparencia-opcional.md) | Gastos públicos: SICONFI como fonte principal | Aceito | 2026-11-30 |
| [0003](0003-validacao-pandera-mais-dbt-tests.md) | Qualidade de dados: Pandera + testes do dbt | Aceito | 2026-11-30 |
| [0004](0004-registrar-decisoes-de-arquitetura.md) | Registrar decisões de arquitetura | Aceito | 2026-11-30 |
