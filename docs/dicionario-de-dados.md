# Dicionário de dados

## Camada raw (`data/raw/*.parquet`)

### `bcb_sgs`

Séries temporais do Banco Central (API SGS). Grão: série × dia.

| Coluna | Tipo | Descrição |
|---|---|---|
| `serie` | string | `selic_meta` (432), `ipca_mensal` (433) ou `usd_brl` (1) |
| `data` | date | Dia da observação |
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
| `populacao` | int | População residente estimada |
| `pib_mil_reais` | float | PIB a preços correntes, em mil reais |

### `siconfi_despesa_funcao`

Tesouro SICONFI, RREO Anexo 02. Grão: UF × exercício × bimestre × rótulo × conta × coluna.

| Coluna | Tipo | Descrição |
|---|---|---|
| `cod_ibge` | int | Código UF de 2 dígitos (entes estaduais, esfera E) |
| `uf` / `instituicao` | string | Sigla e nome do ente |
| `exercicio` / `periodo` | int | Ano e bimestre (1–6) |
| `rotulo` | string | Grupo: despesas intra- ou exceto intra-orçamentárias |
| `cod_conta` / `conta` | string | Código e nome da subfunção ou linha de total |
| `coluna` | string | Medida (dotação, empenhada, liquidada…) |
| `valor` | float | Valor em reais |

### `transparencia_despesas`

Documentos de despesa federal — API do Portal da Transparência ou amostra local.

| Coluna | Tipo | Descrição |
|---|---|---|
| `documento` | string | Número do documento |
| `data_emissao` | date | Data de emissão |
| `orgao` | string | Órgão emissor |
| `favorecido` | string | Favorecido |
| `valor` | float | Valor em reais |

## Marts (DuckDB → `dashboard/src/data/*.csv`)

| Tabela | Grão | Conteúdo |
|---|---|---|
| `mart_economia_mensal` | indicador × mês | Média e valor de fim de mês das séries BCB |
| `mart_desigualdade_uf` | UF | PIB, população, PIB per capita, share nacional, ranking e quartil |
| `mart_municipios_desigualdade` | município | PIB per capita e quartil dentro da UF |
| `mart_gastos_uf` | UF × linha de total | Empenhado total, intra e exceto intra-orçamentário (exercício/bimestre mais recente) |
| `mart_gastos_funcao_uf` | UF × subfunção | Empenhado por subfunção e share na UF |
| `mart_transparencia_orgao` | órgão | Totais de documentos e valores |

## `qualidade.json`

| Campo | Descrição |
|---|---|
| `gerado_em` | Timestamp da exportação |
| `dbt.testes[]` | Nome, status, falhas e tempo de cada teste dbt |
| `frescor[]` | Dataset e referência mais recente (watermark) |
