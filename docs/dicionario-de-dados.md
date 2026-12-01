# Dicionário de dados

Este documento descreve os conjuntos de dados coletados pelo Radar Brasil e as tabelas produzidas pelo pipeline: origem, campos, tipos e regras de validação.

## Camada raw (`data/raw/*.parquet`)

### `bcb_sgs`

Séries temporais do Banco Central (API SGS). Grão: série × data de referência.

| Coluna | Tipo | Descrição |
|---|---|---|
| `serie` | string | `selic_meta` (432), `ipca_mensal` (433) ou `usd_brl` (1) |
| `data` | datetime | Dia da observação, ou primeiro dia do mês de referência para o IPCA |
| `valor` | float | % a.a. (Selic), % a.m. (IPCA) ou R$/US$ (câmbio); IPCA pode ser negativo |
| `extraido_em` | datetime | Timestamp da coleta |

### `ibge_municipios`

Dimensão de municípios (API Localidades do IBGE). Grão: município.

| Coluna | Tipo | Descrição |
|---|---|---|
| `cod_ibge` | int | Código IBGE de 7 dígitos |
| `nome` | string | Nome do município |
| `uf_sigla` | string | Sigla da UF (AC–TO) |
| `uf_nome` | string | Nome da UF |
| `regiao` | string | Macrorregião (Norte…Sul) |

### `ibge_populacao` / `ibge_pib`

SIDRA, tabelas 6579 e 5938. Grão: município × ano.

| Coluna | Tipo | Descrição |
|---|---|---|
| `cod_ibge` | int | Código IBGE de 7 dígitos |
| `municipio` | string | Nome conforme SIDRA |
| `ano` | int | Ano de referência |
| `populacao` | int | População residente estimada (só em `ibge_populacao`) |
| `pib_mil_reais` | float | PIB a preços correntes, em mil reais (só em `ibge_pib`) |

### `siconfi_despesa_funcao`

Tesouro SICONFI, RREO Anexo 02. Grão: UF × exercício × bimestre × rótulo × conta × coluna.

| Coluna | Tipo | Descrição |
|---|---|---|
| `cod_ibge` | int | Código UF de 2 dígitos (entes estaduais, esfera E) |
| `uf` / `instituicao` | string | Sigla e nome do ente |
| `exercicio` / `periodo` | int | Ano e bimestre (1–6) |
| `anexo` | string | Anexo do demonstrativo (`RREO-Anexo 02`) |
| `rotulo` | string | Grupo: despesas intra- ou exceto intra-orçamentárias |
| `cod_conta` / `conta` | string | Código da linha e nome da função, subfunção ou total (função e subfunções compartilham o `cod_conta`) |
| `coluna` | string | Medida (dotação, empenhada, liquidada…) |
| `valor` | float | Valor em reais |

### `transparencia_despesas`

Documentos de pagamento do Poder Executivo Federal (Portal da Transparência,
`/api-de-dados/despesas/documentos`, fase 3 — pagamento — da gestão 00001,
Tesouro Nacional, de 30 dias atrás até hoje, inclusive). A consulta lê até
10 páginas por dia; dias com mais resultados ficam incompletos. Sem
`RADAR_TRANSPARENCIA_API_KEY`, o conector lê a amostra
`data/samples/transparencia_despesas.csv` (24 documentos de exemplo).
Grão: documento. Cada ingestão substitui o
arquivo (janela móvel), para a amostra nunca se misturar aos dados reais. O
favorecido não é armazenado, pois pode ser pessoa física (ver `SECURITY.md`).

| Coluna | Tipo | Descrição |
|---|---|---|
| `documento` | string | Código do documento (UG + gestão + número) — campo `documento` da API |
| `data_emissao` | datetime | Data de emissão — campo `data` |
| `orgao` | string | Órgão superior — campo `orgaoSuperior` |
| `valor` | float | Valor em reais (≥ 0) |

**Regras de validação (Pandera):** schemas estritos por dataset em
`src/radar_brasil/schemas.py` — colunas e tipos obrigatórios, sem colunas
extras; valores de despesa do Portal da Transparência não negativos.
Dados normalizados fora do schema interrompem a ingestão.

## Staging (`dbt/models/staging`)

Views 1:1 sobre a camada raw, com tipos e nomes padronizados. Destaque:

- `stg_siconfi_despesa.nivel` — `total` (linhas `DESPESAS…`/`TOTAL…`),
  `funcao` (nome presente no seed `funcoes_orcamentarias`, Portaria MOG
  42/1999) ou `subfuncao` (demais linhas, incluindo `FUxx - Demais Subfunções`).

## Marts (`dbt/models/marts`, exportados para `dashboard/src/data/*.csv`)

### `mart_economia_mensal`

Grão: indicador × mês.

| Coluna | Tipo | Descrição |
|---|---|---|
| `indicador` | string | Série SGS |
| `mes` | date | Primeiro dia do mês |
| `valor_medio` | float | Média das observações do mês |
| `valor_fim_mes` | float | Última observação do mês |
| `ultima_data` | date | Data da última observação do mês |

### `mart_desigualdade_uf`

Grão: UF, no ano mais recente de PIB e de população.

| Coluna | Tipo | Descrição |
|---|---|---|
| `uf` / `uf_nome` / `regiao` | string | Identificação da UF |
| `ano_pib` / `ano_populacao` | int | Anos de referência de cada fonte |
| `pib_mil_reais` | float | PIB da UF (soma dos municípios), mil reais |
| `populacao` | int | População estimada |
| `pib_per_capita_reais` | float | PIB per capita em reais |
| `share_pib_nacional_pct` | float | Participação no PIB nacional (%) |
| `rank_pib` | int | Posição pelo PIB total |
| `quartil_pib_per_capita` | int | Quartil nacional do PIB per capita (1 = mais ricos) |

### `mart_municipios_desigualdade`

Grão: município presente no cadastro do IBGE e nas duas tabelas SIDRA,
no ano mais recente de cada fonte.

| Coluna | Tipo | Descrição |
|---|---|---|
| `cod_ibge` / `municipio` | int / string | Identificação do município |
| `uf` / `uf_nome` / `regiao` | string | Identificação da UF |
| `ano_populacao` / `populacao` | int | Ano e população estimada |
| `ano_pib` / `pib_mil_reais` | int / float | Ano e PIB, mil reais |
| `pib_per_capita_reais` | float | PIB per capita em reais |
| `quartil_uf` | int | Quartil do PIB per capita dentro da UF (1 = mais ricos) |

### `mart_gastos_uf`

Totais do RREO Anexo 02 por UF no bimestre com linhas de total empenhado
para o maior número de UFs (o mais recente em caso de empate).
Grão: UF × linha de total.

| Coluna | Tipo | Descrição |
|---|---|---|
| `uf` / `uf_nome` / `regiao` | string | Identificação da UF |
| `exercicio` / `periodo` | int | Ano e bimestre |
| `conta` | string | `DESPESAS (EXCETO INTRA…) (I)`, `DESPESAS (INTRA…) (II)` ou `TOTAL (III) = (I + II)` |
| `valor_empenhado` | float | Despesa empenhada acumulada até o bimestre, em reais |

### `mart_gastos_funcao_uf`

Despesa empenhada por função e por subfunção (intra + exceto intra), no mesmo
par (exercício, bimestre) de `mart_gastos_uf`. Grão: UF × nível × conta. Cada
nível soma o `TOTAL (III)` da UF (teste `assert_gastos_funcao_fecham_no_total`).

| Coluna | Tipo | Descrição |
|---|---|---|
| `uf` / `uf_nome` / `regiao` | string | Identificação da UF |
| `exercicio` / `periodo` | int | Ano e bimestre |
| `nivel` | string | `funcao` ou `subfuncao` — nunca somar os dois |
| `funcao_subfuncao` | string | Nome da função ou subfunção |
| `valor_empenhado` | float | Despesa empenhada acumulada, em reais |
| `share_uf_pct` | float | Participação no total da UF dentro do nível (%) |

### `mart_transparencia_orgao`

Grão: órgão superior.

| Coluna | Tipo | Descrição |
|---|---|---|
| `orgao` | string | Órgão superior |
| `numero_documentos` | int | Quantidade de documentos |
| `valor_total` | float | Soma dos valores, em reais |
| `primeira_data` / `ultima_data` | date | Intervalo de emissão |

## `qualidade.json`

Gerado por `radar quality-export` a partir de `dbt/target/run_results.json` e
das watermarks da ingestão.

| Campo | Tipo | Descrição |
|---|---|---|
| `gerado_em` | string (ISO 8601, UTC) | Momento da exportação |
| `dbt.total` / `dbt.passaram` / `dbt.falharam` | int | Contagem dos testes dbt |
| `dbt.testes[]` | lista | `nome`, `status`, `falhas`, `tempo_s` de cada teste |
| `frescor[]` | lista | `dataset` (chave da watermark) e `ultima_referencia` (data ISO) |
