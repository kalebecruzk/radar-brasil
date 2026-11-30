-- Detalhe municipal: PIB per capita no ano mais recente de cada fonte,
-- com posição no quartil estadual (contexto da página de desigualdade).
with pop as (
    select *
    from {{ ref("stg_ibge_populacao") }}
    where ano = (select max(ano) from {{ ref("stg_ibge_populacao") }})
),
pib as (
    select *
    from {{ ref("stg_ibge_pib") }}
    where ano = (select max(ano) from {{ ref("stg_ibge_pib") }})
)
select
    m.cod_ibge,
    m.municipio,
    m.uf,
    m.uf_nome,
    m.regiao,
    pop.ano as ano_populacao,
    pop.populacao,
    pib.ano as ano_pib,
    pib.pib_mil_reais,
    round(pib.pib_mil_reais * 1000 / pop.populacao, 0) as pib_per_capita_reais,
    ntile(4) over (
        partition by m.uf
        order by pib.pib_mil_reais * 1000 / pop.populacao desc
    ) as quartil_uf
from {{ ref("stg_ibge_municipios") }} m
join pop using (cod_ibge)
join pib using (cod_ibge)
