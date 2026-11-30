"""Schemas Pandera dos datasets da camada raw.

``strict=True`` faz a validação falhar se a fonte adicionar, remover ou
renomear colunas — é a barreira de "a fonte mudou de formato".
"""

from __future__ import annotations

import pandera.pandas as pa
from pandera import Check

UF_SIGLAS = frozenset(
    {
        "AC",
        "AL",
        "AP",
        "AM",
        "BA",
        "CE",
        "DF",
        "ES",
        "GO",
        "MA",
        "MT",
        "MS",
        "MG",
        "PA",
        "PB",
        "PR",
        "PE",
        "PI",
        "RJ",
        "RN",
        "RS",
        "RO",
        "RR",
        "SC",
        "SP",
        "SE",
        "TO",
    }
)

COD_IBGE_MIN, COD_IBGE_MAX = 1100015, 5399999

CODIGOS_UF = frozenset(
    {
        11,
        12,
        13,
        14,
        15,
        16,
        17,
        21,
        22,
        23,
        24,
        25,
        26,
        27,
        28,
        29,
        31,
        32,
        33,
        35,
        41,
        42,
        43,
        50,
        51,
        52,
        53,
    }
)

_CHECK_COD_IBGE_OU_UF = Check(
    lambda s: s.isin(sorted(CODIGOS_UF)) | s.between(COD_IBGE_MIN, COD_IBGE_MAX)
)

SCHEMA_SGS = pa.DataFrameSchema(
    {
        "serie": pa.Column(str, Check.isin(["selic_meta", "ipca_mensal", "usd_brl"])),
        "data": pa.Column(pa.DateTime),
        "valor": pa.Column(float),  # IPCA pode ser negativo (deflação)
        "extraido_em": pa.Column(pa.DateTime),
    },
    strict=True,
)

SCHEMA_MUNICIPIOS = pa.DataFrameSchema(
    {
        "cod_ibge": pa.Column(int, Check.in_range(COD_IBGE_MIN, COD_IBGE_MAX)),
        "nome": pa.Column(str, Check.str_length(min_value=2)),
        "uf_sigla": pa.Column(str, Check.isin(sorted(UF_SIGLAS))),
        "uf_nome": pa.Column(str),
        "regiao": pa.Column(str),
    },
    strict=True,
)

SCHEMA_POPULACAO = pa.DataFrameSchema(
    {
        "cod_ibge": pa.Column(int, Check.in_range(COD_IBGE_MIN, COD_IBGE_MAX)),
        "municipio": pa.Column(str),
        "ano": pa.Column(int, Check.in_range(1990, 2100)),
        "populacao": pa.Column(int, Check.ge(0)),
    },
    strict=True,
)

SCHEMA_PIB = pa.DataFrameSchema(
    {
        "cod_ibge": pa.Column(int, Check.in_range(COD_IBGE_MIN, COD_IBGE_MAX)),
        "municipio": pa.Column(str),
        "ano": pa.Column(int, Check.in_range(1990, 2100)),
        "pib_mil_reais": pa.Column(float, Check.ge(0)),
    },
    strict=True,
)

SCHEMA_SICONFI_DESPESA = pa.DataFrameSchema(
    {
        # UF-level: código de 2 dígitos; municipal: 7 dígitos
        "cod_ibge": pa.Column(int, _CHECK_COD_IBGE_OU_UF),
        "uf": pa.Column(str, Check.isin(sorted(UF_SIGLAS))),
        "instituicao": pa.Column(str),
        "exercicio": pa.Column(int, Check.in_range(2000, 2100)),
        "periodo": pa.Column(int, Check.in_range(1, 6)),
        "anexo": pa.Column(str, Check.str_startswith("RREO-Anexo")),
        "rotulo": pa.Column(str),
        "cod_conta": pa.Column(str),
        "conta": pa.Column(str),
        "coluna": pa.Column(str),
        "valor": pa.Column(float),
    },
    strict=True,
)

SCHEMA_TRANSPARENCIA = pa.DataFrameSchema(
    {
        "documento": pa.Column(str),
        "data_emissao": pa.Column(pa.DateTime),
        "orgao": pa.Column(str),
        "favorecido": pa.Column(str),
        "valor": pa.Column(float, Check.ge(0)),
    },
    strict=True,
)
