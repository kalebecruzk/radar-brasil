select
    documento,
    cast(data_emissao as date) as data_emissao,
    orgao,
    valor
from {{ source("raw", "transparencia_despesas") }}
