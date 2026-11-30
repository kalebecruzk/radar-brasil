select
    cod_ibge,
    uf,
    exercicio,
    periodo,
    rotulo,
    conta,
    coluna,
    valor,
    case
        when conta like 'DESPESAS%' or conta like 'TOTAL%' then 'total'
        else 'subfuncao'
    end as nivel
from {{ source("raw", "siconfi_despesa_funcao") }}
