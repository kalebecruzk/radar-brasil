-- Resumo mensal dos indicadores BCB: média do mês, valor de fim de mês
-- e última data observada (usada no painel "Panorama econômico").
select
    indicador,
    date_trunc('month', data) as mes,
    round(avg(valor), 4) as valor_medio,
    round(last(valor order by data), 4) as valor_fim_mes,
    max(data) as ultima_data
from {{ ref("stg_bcb_sgs") }}
group by indicador, date_trunc('month', data)
