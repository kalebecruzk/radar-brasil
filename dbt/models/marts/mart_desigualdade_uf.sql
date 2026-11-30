-- Desigualdade por UF: PIB total, população e PIB per capita nos anos mais
-- recentes de cada fonte, com participação no PIB nacional e ranking.
with ufs as (
    select distinct
        cast(substr(cast(cod_ibge as varchar), 1, 2) as int) as uf_cod,
        uf,
        uf_nome,
        regiao
    from {{ ref("stg_ibge_municipios") }}
),
pib_uf as (
    select
        cast(substr(cast(cod_ibge as varchar), 1, 2) as int) as uf_cod,
        ano,
        sum(pib_mil_reais) as pib_mil_reais
    from {{ ref("stg_ibge_pib") }}
    group by 1, 2
),
pop_uf as (
    select
        cast(substr(cast(cod_ibge as varchar), 1, 2) as int) as uf_cod,
        ano,
        sum(populacao) as populacao
    from {{ ref("stg_ibge_populacao") }}
    group by 1, 2
),
anos_recentes as (
    select
        (select max(ano) from pib_uf) as ano_pib,
        (select max(ano) from pop_uf) as ano_pop
)
select
    m.uf,
    m.uf_nome,
    m.regiao,
    pib.ano as ano_pib,
    pop.ano as ano_populacao,
    pib.pib_mil_reais,
    pop.populacao,
    round(pib.pib_mil_reais * 1000 / pop.populacao, 0) as pib_per_capita_reais,
    round(
        pib.pib_mil_reais * 100.0 / sum(pib.pib_mil_reais) over (),
        2
    ) as share_pib_nacional_pct,
    rank() over (order by pib.pib_mil_reais desc) as rank_pib,
    ntile(4) over (
        order by pib.pib_mil_reais * 1000 / pop.populacao desc
    ) as quartil_pib_per_capita
from ufs m
join pib_uf pib on pib.uf_cod = m.uf_cod
join pop_uf pop on pop.uf_cod = m.uf_cod
join anos_recentes a on pib.ano = a.ano_pib and pop.ano = a.ano_pop
