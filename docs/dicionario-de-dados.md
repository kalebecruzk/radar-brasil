# Dicionário de dados

Este documento descreve os conjuntos de dados coletados pelo Radar Brasil e as tabelas produzidas pelo pipeline: origem, campos, tipos e regras de validação.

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

Docum