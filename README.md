# Radar Brasil

[![CI](https://github.com/kalebecruzk/radar-brasil/actions/workflows/ci.yml/badge.svg)](https://github.com/kalebecruzk/radar-brasil/actions/workflows/ci.yml)
[![Atualização semanal](https://github.com/kalebecruzk/radar-brasil/actions/workflows/deploy.yml/badge.svg)](https://github.com/kalebecruzk/radar-brasil/actions/workflows/deploy.yml)
[![Licença: MIT](https://img.shields.io/badge/Licença-MIT-green.svg)](LICENSE)

Pipeline automatizado que coleta dados públicos brasileiros (Banco Central,
IBGE e Tesouro Nacional), valida, transforma com DuckDB + dbt e publica um
dashboard estático que se atualiza sozinho toda semana.

**Dashboard:** https://kalebecruzk.github.io/radar-brasil/

![Panorama econômico](docs/screenshots/home.png)

Quatro páginas em PT-BR — panorama econômico, desigualdade regional, gastos
públicos e qualidade dos dados — cada gráfico com fonte, data de atualização
e nota metodológica.

| | |
|---|---|
| ![Desigualdade regional](docs/screenshots/desigualdade.png) | ![Gastos públicos](docs/screenshots/gastos.png) |

## Como rodar em 5 minutos

Pré-requisitos: [uv](https://docs.astral.sh/uv/) e, só para o dashboard,
Node.js ≥ 20.

```bash
git clone https://github.com/kalebecruzk/radar-brasil.git
cd radar-brasil
make setup          # uv sync + pre-commit
make ingest         # coleta as fontes -> data/raw/*.parquet
make transform      # dbt deps + build: raw -> staging -> marts (DuckDB)
uv run radar export # marts -> dashboard/src/data/*.csv
make quality        # resultado dos testes dbt -> dashboard/src/data/qualidade.json
make test           # testes sem rede, com cobertura
make serve          # dashboard em http://localhost:3000
```

Sem `make`? Rode os comandos internos direto (`uv run radar ingest`, etc.).
Tudo também funciona via Docker: `make docker-build`.

## Arquitetura

```mermaid
flowchart LR
    subgraph Fontes
        BCB[Banco Central<br/>SGS: Selic, IPCA, USD]
        IBGE[IBGE<br/>SIDRA + Localidades]
        SIF[SICONFI / Tesouro<br/>RREO despesa por função]
        TRA[Portal da Transparência<br/>opcional, com chave]
    end

    subgraph Pipeline["Pipeline (Python 3.12 + uv)"]
        CON[Conectores<br/>retry + timeout + cache]
        RAW[(raw/*.parquet<br/>idempotente + incremental)]
        VAL[Pandera<br/>validação de schema]
    end

    subgraph DW["DuckDB + dbt"]
        STG[staging]
        MART[marts]
        TESTS[dbt tests + freshness]
    end

    DASH[Observable Framework<br/>site estático]
    PAGES[GitHub Pages<br/>deploy semanal]

    BCB & IBGE & SIF & TRA --> CON --> VAL --> RAW --> STG --> MART --> DASH --> PAGES
    STG & MART --> TESTS --> DASH
```

## Fontes de dados

| Fonte | Dados | Endpoint | Licença |
|---|---|---|---|
| Banco Central — SGS | Selic (432), IPCA (433), USD/BRL (1) | `api.bcb.gov.br/dados/serie/bcdata.sgs.*` | [Dados abertos BCB](https://dadosabertos.bcb.gov.br) — uso livre com atribuição |
| IBGE — SIDRA | População (t. 6579), PIB municipal (t. 5938) | `apisidra.ibge.gov.br/values/...` | [IBGE](https://www.ibge.gov.br) — uso livre com atribuição |
| IBGE — Localidades | UFs e municípios | `servicodados.ibge.gov.br/api/v1/localidades` | idem |
| Tesouro — SICONFI | Despesa por função (RREO) por UF/município | `apidatalake.tesouro.gov.br/ords/siconfi/tt` | Dados públicos do Tesouro Nacional |
| Portal da Transparência | Gastos federais (opcional, requer chave) | `api.portaldatransparencia.gov.br` | CGU — ver [dicionário de dados](docs/dicionario-de-dados.md) |

Dicionário completo das tabelas raw e marts: [docs/dicionario-de-dados.md](docs/dicionario-de-dados.md).

## Estrutura

```
src/radar_brasil/   # conectores, ingestão, qualidade (Python 3.12, mypy strict)
dbt/                # projeto dbt-duckdb (staging -> marts + testes)
dashboard/          # Observable Framework (4 páginas, PT-BR)
data/samples/       # amostras versionadas (fallback sem chave de API)
docs/adr/           # decisões de arquitetura
docs/               # dicionário de dados, metodologia
tests/              # pytest, sem rede (MockTransport + fixtures gravadas)
```

## Decisões técnicas

- **DuckDB + dbt-duckdb:** warehouse embarcado, zero infra, SQL de verdade;
  Parquet como camada física. [ADR 0001](docs/adr/0001-dashboard-observable-framework.md).
- **Observable Framework:** dashboard estático bonito com loaders desacoplados.
- **SICONFI para gastos:** API sem chave → pipeline semanal autônomo.
  [ADR 0002](docs/adr/0002-gastos-siconfi-transparencia-opcional.md).
- **Pandera + dbt tests:** validação na borda e no núcleo.
  [ADR 0003](docs/adr/0003-validacao-pandera-mais-dbt-tests.md).
- **Ingestão incremental:** watermark por fonte; re-rodar não duplica
  (dedupe por chave natural).

## Limitações conhecidas

- PIB municipal do IBGE tem defasagem (~2 anos); Selic/câmbio são diários —
  as páginas mostram a data de referência de cada série.
- SICONFI depende dos entes submeterem o RREO; municípios pequenos podem
  atrasar — sinalizado na página de qualidade.
- Portal da Transparência é geo-bloqueado em algumas redes e exige chave —
  por isso é opcional e roda com amostras sem a chave.

## Como foi construído

Este projeto foi desenvolvido majoritariamente por mim, com o suporte do **Devin AI (Cognition)** como ferramenta de assistência durante o processo de engenharia. Fui responsável pela definição do escopo, direcionamento do desenvolvimento, aprovação das etapas e decisões técnicas, além da revisão e validação dos resultados. O Devin AI foi utilizado como apoio na implementação da arquitetura, desenvolvimento do código, criação de testes, configuração do dbt e construção do dashboard. Todo o processo ocorreu de forma supervisionada, com revisões e ajustes ao longo do desenvolvimento. As fontes de dados e os endpoints utilizados foram verificados antes da implementação, e os testes foram estruturados para funcionar sem conexão com a internet, utilizando respostas previamente registradas das APIs.

## Documentação

- [Dicionário de dados](docs/dicionario-de-dados.md): tabelas, campos, tipos e origem de cada dado.
- [Decisões de arquitetura (ADRs)](docs/adr/): o que foi decidido, quando e por quê.
- [Changelog](CHANGELOG.md): mudanças relevantes de cada versão.

Ao abrir um PR que altere uma fonte de dados, uma tabela ou o dashboard,
atualize também a documentação correspondente.

## Licença

MIT — veja [LICENSE](LICENSE). Os dados pertencem às respectivas fontes
públicas (atribuição exigida conforme a tabela acima).
