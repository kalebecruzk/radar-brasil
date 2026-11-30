# Radar Brasil

[![CI](https://github.com/kalebecruzk/radar-brasil/actions/workflows/ci.yml/badge.svg)](https://github.com/kalebecruzk/radar-brasil/actions/workflows/ci.yml)
[![Atualização semanal](https://github.com/kalebecruzk/radar-brasil/actions/workflows/deploy.yml/badge.svg)](https://github.com/kalebecruzk/radar-brasil/actions/workflows/deploy.yml)
[![Licença: MIT](https://img.shields.io/badge/Licença-MIT-green.svg)](LICENSE)

Pipeline automatizado que coleta dados públicos do Banco Central, do IBGE e
do Tesouro Nacional, valida com Pandera, transforma com DuckDB + dbt e
publica um dashboard estático. O Portal da Transparência é uma fonte
opcional; sem chave, o conector lê uma amostra versionada.

**Dashboard:** https://kalebecruzk.github.io/radar-brasil/

![Panorama econômico](docs/screenshots/home.png)

Quatro páginas em PT-BR: panorama econômico, desigualdade regional, gastos
públicos e qualidade dos dados. A página de gastos separa as 15 maiores
subfunções da UF selecionada das 12 maiores funções no conjunto dos estados,
sem somar os dois níveis.

| | |
|---|---|
| ![Desigualdade regional](docs/screenshots/desigualdade.png) | ![Gastos públicos](docs/screenshots/gastos.png) |

## Como rodar localmente

Pré-requisitos: [uv](https://docs.astral.sh/uv/) (o pipeline usa Python 3.12)
e, só para o dashboard, Node.js 22 (versão usada no CI).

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

Sem `make`? Rode os comandos equivalentes no [Makefile](Makefile). O
`make docker-build` gera a imagem do pipeline Python/dbt; o dashboard é
construído separadamente com Node.js.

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
        RAW[(raw/*.parquet<br/>deduplicado por chave natural)]
        VAL[Pandera<br/>validação de schema]
        FRESH[Verificação de frescor<br/>na ingestão]
        WM[(Datas de referência<br/>.watermarks.json)]
    end

    subgraph DW["DuckDB + dbt"]
        STG[staging]
        MART[marts]
        TESTS[Testes dbt]
    end

    CSV[CLI radar<br/>CSVs e qualidade.json]
    DASH[Observable Framework<br/>site estático]
    PAGES[GitHub Pages<br/>deploy na main e semanal]

    BCB & IBGE & SIF & TRA --> CON --> VAL --> RAW --> STG --> MART
    RAW --> FRESH --> WM --> CSV
    STG & MART --> TESTS --> CSV
    MART --> CSV --> DASH --> PAGES
```

## Fontes de dados

| Fonte | Dados | Endpoint | Referência |
|---|---|---|---|
| Banco Central — SGS | Selic (432), IPCA (433), USD/BRL (1) | `api.bcb.gov.br/dados/serie/bcdata.sgs.{codigo}/dados` | [Dados abertos BCB](https://dadosabertos.bcb.gov.br) |
| IBGE — SIDRA | População e PIB municipal | `apisidra.ibge.gov.br/values/...` | [Tabela 6579](https://sidra.ibge.gov.br/tabela/6579) e [tabela 5938](https://sidra.ibge.gov.br/tabela/5938) |
| IBGE — Localidades | Municípios, com UF e região | `servicodados.ibge.gov.br/api/v1/localidades/municipios` | [Dicionário de municípios](docs/dicionario-de-dados.md#ibge_municipios) |
| Tesouro — SICONFI | Despesa por função e subfunção (RREO Anexo 02) dos entes estaduais e do DF | `apidatalake.tesouro.gov.br/ords/siconfi/tt/rreo` | Dados públicos do Tesouro Nacional |
| Portal da Transparência | Documentos de pagamento da gestão 00001 (opcional, requer chave) | `api.portaldatransparencia.gov.br/api-de-dados/despesas/documentos` | CGU — ver [dicionário de dados](docs/dicionario-de-dados.md#transparencia_despesas) |

[Dicionário de dados](docs/dicionario-de-dados.md): contratos de ingestão,
tabelas e arquivos exportados.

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

- **DuckDB + dbt-duckdb:** warehouse local que transforma os Parquets em
  views de staging e tabelas analíticas.
- **Observable Framework:** dashboard estático que lê CSVs e o JSON de
  qualidade exportados pela CLI. [ADR 0001](docs/adr/0001-dashboard-observable-framework.md).
- **SICONFI para gastos:** API sem chave → pipeline semanal autônomo.
  [ADR 0002](docs/adr/0002-gastos-siconfi-transparencia-opcional.md).
- **Pandera + dbt tests:** validação na borda e no núcleo.
  [ADR 0003](docs/adr/0003-validacao-pandera-mais-dbt-tests.md).
- **Ingestão idempotente:** deduplicação por chave natural; só o SGS usa
  watermarks para buscar dados incrementais, série por série.
- **Publicação:** GitHub Pages a cada push na `main`, aos domingos às
  06:00 UTC e por acionamento manual.

## Limitações conhecidas

- PIB municipal do IBGE tem defasagem de cerca de dois a três anos; a
  população e o PIB podem ter anos de referência diferentes.
- A coleta do SICONFI não inclui municípios. UFs sem entrega no bimestre
  selecionado podem ficar ausentes dos gráficos.
- A API do Portal da Transparência exige a chave `RADAR_TRANSPARENCIA_API_KEY`
  (secret `TRANSPARENCIA_API_KEY` no GitHub Actions). Se já houver
  pagamentos reais no Parquet, remover a chave não os apaga: a amostra
  pode aparecer junto com eles no painel.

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
