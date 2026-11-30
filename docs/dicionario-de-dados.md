# Dicionário de dados

Este documento descreve os dados coletados pelo Radar Brasil e os contratos
do pipeline: origem, granularidade, tipos e regras de validação. Os
[endpoints das fontes](../README.md#fontes-de-dados) estão no README; os
contratos da ingestão estão em [schemas.py](../src/radar_brasil/schemas.py)
e [ingest.py](../src/radar_brasil/ingest.py).

## Camada raw (`data/raw/*.parquet`)

Cada conjunto é mesclado pela chave natural indicada em seu grão, mantendo
a versão mais recente de cada linha. O SGS usa a última data persistida
por série para retomar a coleta no dia seguinte.

### `bcb_sgs`

Séries temporais do Banco Central (API SGS). Grão: série × data de
referência. Selic e câmbio são séries diárias; o IPCA é mensal, com
referência no primeiro dia do mês.

| Coluna | Tipo | Descrição |
|---|---|---|
| `serie` | string | `selic_meta` (432), `ipca_mensal` (433) ou `usd_brl` (1) |
| `data` | datetime | Data de referência, sem horário na fonte |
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

### `ibge_populacao`

População residente estimada (SIDRA 6579). Grão: município × ano.

| Coluna | Tipo | Descrição |
|---|---|---|
| `cod_ibge` | int | Código IBGE de 7 dígitos |
| `municipio` | string | Nome conforme SIDRA |
| `ano` | int | Ano de referência |
| `populacao` | int | População residente estimada |

### `ibge_pib`

PIB municipal a preços correntes (SIDRA 5938). Grão: município × ano.

| Coluna | Tipo | Descrição |
|---|---|---|
| `cod_ibge` | int | Código IBGE de 7 dígitos |
| `municipio` | string | Nome conforme SIDRA |
| `ano` | int | Ano de referência |
| `pib_mil_reais` | float | PIB a preços correntes, em mil reais |

### `siconfi_despesa_funcao`

Tesouro SICONFI, RREO Anexo 02. O conector consulta entes estaduais e o DF
no bimestre mais recente com dados para SP (sonda da coleta); nem toda UF
precisa ter entregado dados para esse bimestre. Grão: código IBGE da UF ×
exercício × bimestre × rótulo × conta × coluna.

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
Tesouro Nacional, de 30 dias atrás até hoje, inclusive). A coleta consulta
cada dia em até 10 páginas; dias que atingem esse limite podem ficar
incompletos. Sem `RADAR_TRANSPARENCIA_API_KEY`, o conector lê a
[amostra versionada](../data/samples/transparencia_despesas.csv)
(24 documentos de exemplo). O Parquet mantém documentos de coletas
anteriores: se já contiver dados da API, o mart agrega as duas origens sem
distingui-las. Grão: documento.

| Coluna | Tipo | Descrição |
|---|---|---|
| `documento` | string | Código do documento (UG + gestão + número) — campo `documento` da API |
| `data_emissao` | datetime | Data de emissão — campo `data` |
| `orgao` | string | Órgão superior — campo `orgaoSuperior` |
| `favorecido` | string | Nome do favorecido — campo `nomeFavorecido` |
| `valor` | float | Valor em reais (≥ 0) |

**Validação (Pandera):** dados normalizados precisam respeitar colunas,
tipos e domínios obrigatórios, sem colunas extras. A regra de valor não
negativo vale para despesas do Portal da Transparência, não para o SICONFI.

**Frescor na ingestão:** a última data de referência é comparada ao limite
do conjunto ou série. Para o IPCA, o atraso é contado a partir do fim do
mês de referência. O Portal da Transparência não tem limite configurado.

## Staging (`dbt/models/staging`)

Views sobre a camada raw, com tipos e nomes padronizados. Por exemplo,
`stg_bcb_sgs` renomeia `serie` para `indicador` e converte `data` para
`date`; `stg_transparencia_despesas` converte `data_emissao` para `date`.

`stg_siconfi_despesa.nivel` classifica as linhas como `total`
(`DESPESAS…`/`TOTAL…`), `funcao` (nome, sem acentos e sem distinção de
maiúsculas, presente no [seed `funcoes_orcamentarias`](../dbt/seeds/funcoes_orcamentarias.csv),
Portaria MOG 42/1999) ou `subfuncao` (demais linhas, incluindo
`FUxx - Demais Subfunções`).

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

Grão: município presente no cadastro de municípios e nas duas tabelas
SIDRA, no ano mais recente de cada fonte.

| Coluna | Tipo | Descrição |
|---|---|---|
| `cod_ibge` / `municipio` | int / string | Identificação do município |
| `uf` / `uf_nome` / `regiao` | string | Identificação da UF |
| `ano_populacao` / `populacao` | int | Ano e população estimada |
| `ano_pib` / `pib_mil_reais` | int / float | Ano e PIB, mil reais |
| `pib_per_capita_reais` | float | PIB per capita em reais |
| `quartil_uf` | int | Quartil do PIB per capita dentro da UF (1 = mais ricos) |

### `mart_gastos_uf`

Totais do RREO Anexo 02 por UF no par (exercício, bimestre) mais recente
com linhas de total empenhado. O par precisa existir nos dados; os máximos
do ano e do bimestre não são calculados separadamente. Grão: UF × linha de
total.

| Coluna | Tipo | Descrição |
|---|---|---|
| `uf` / `uf_nome` / `regiao` | string | Identificação da UF |
| `exercicio` / `periodo` | int | Ano e bimestre |
| `conta` | string | `DESPESAS (EXCETO INTRA…) (I)`, `DESPESAS (INTRA…) (II)` ou `TOTAL (III) = (I + II)` |
| `valor_empenhado` | float | Despesa empenhada acumulada até o bimestre, em reais |

### `mart_gastos_funcao_uf`

Despesa empenhada por função e por subfunção (intra + exceto intra), no mesmo
par (exercício, bimestre) de `mart_gastos_uf`. Grão: UF × nível × conta.
O [teste de fechamento](../dbt/tests/assert_gastos_funcao_fecham_no_total.sql)
compara a soma de cada nível com o `TOTAL (III)` da UF, com tolerância de
R$ 1. O dashboard mostra apenas um recorte: as 15 maiores subfunções da UF
selecionada e as 12 maiores funções na soma das UFs.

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
| `dbt.total` / `dbt.passaram` / `dbt.falharam` | int | Total de testes dbt, resultados com status `pass` e demais resultados |
| `dbt.testes[]` | lista | `nome`, `status`, `falhas` e `tempo_s` de cada teste |
| `frescor[]` | lista | `dataset` (chave da watermark, por série no SGS) e `ultima_referencia` (data ISO) |
