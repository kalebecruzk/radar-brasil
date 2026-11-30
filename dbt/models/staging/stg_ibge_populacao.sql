select
    cod_ibge,
    municipio,
    ano,
    populacao
from {{ source("raw", "ibge_populacao") }}
