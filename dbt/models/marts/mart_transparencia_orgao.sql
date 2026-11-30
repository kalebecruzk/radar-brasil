-- Despesas do Portal da Transparência por órgão (amostra ou API real).
select
    orgao,
    count(*) as numero_documentos,
    sum(valor) as valor_total,
    min(data_emissao) as primeira_data,
    max(data_emissao) as ultima_data
from {{ ref("stg_transparencia_despesas") }}
group by orgao
order by valor_total desc
