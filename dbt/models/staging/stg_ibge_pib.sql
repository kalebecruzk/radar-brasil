select
    cod_ibge,
    municipio,
    ano,
    pib_mil_reais
from {{ source("raw", "ibge_pib") }}
