# ADR 0004 — Registrar decisões de arquitetura

- **Status:** Aceito
- **Data:** 2026-11-30

## Contexto

O radar-brasil vai integrar várias fontes de dados públicos (IBGE, Banco Central, Portal da Transparência) em um pipeline de coleta, validação, transformação e publicação. Ao longo do projeto serão tomadas decisões sobre tecnologias, formatos de armazenamento, agendamento e hospedagem do dashboard. Sem um registro, o motivo de cada escolha se perde e fica difícil revisá-la depois.

## Decisão

Registraremos as decisões de arquitetura relevantes como ADRs em Markdown na pasta `docs/adr/`, numerados em sequência (`NNNN-titulo-curto.md`) e baseados no [modelo](modelo.md). Cada ADR entra no repositório por PR, junto com a mudança que motivou a decisão sempre que possível.

## Consequências

- O histórico das decisões fica versionado junto com o código e pode ser revisado em PR.
- Novas pessoas no projeto entendem o porquê das escolhas sem depender de conversas anteriores.
- Há um pequeno custo de escrita a cada decisão relevante.

## Alternativas consideradas

- **Não registrar decisões:** mais rápido no início, mas o contexto se perde.
- **Wiki externa:** fica separada do código e das revisões de PR.
