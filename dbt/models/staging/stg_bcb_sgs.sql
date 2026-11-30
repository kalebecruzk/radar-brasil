select
    serie as indicador,
    cast(data as date) as data,
    cast(valor as double) as valor,
    extraido_em
from {{ source("raw", "bcb_sgs") }}
