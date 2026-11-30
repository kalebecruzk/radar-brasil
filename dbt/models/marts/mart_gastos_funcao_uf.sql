-- Gastos por função/subfunção por UF: despesas empenhadas acumuladas no
-- exercício e bimestre mais recentes, com participação no total da UF.
with recente as (
    select
        max(exercicio) as exercicio,
        max(periodo) as periodo
    from {{ ref("stg_siconfi_despesa") }}
    where coluna = 'DESPESAS EMPENHADAS ATÉ O BIMESTRE (b)'
),
despesas as (
    select
        s.uf,
        s.conta,
        sum(s.valor) as valor_empenhado
    from {{ ref("stg_siconfi_despesa") }} s
    join recente r on s.exercicio = r.exercicio and s.periodo = r.periodo
    where s.coluna = 'DESPESAS EMPENHADAS ATÉ O BIMESTRE (b)'
        and s.nivel = 'subfuncao'
    group by 1, 2
)
select
    d.uf,
    m.uf_nome,
    m.regiao,
    d.conta as funcao_subfuncao,
    d.valor_empenhado,
    round(
        d.valor_empenhado * 100.0 / sum(d.valor_empenhado) over (partition by d.uf),
        2
    ) as share_uf_pct
from despesas d
left join (
    select distinct uf, uf_nome, regiao
    from {{ ref("stg_ibge_municipios") }}
) m using (uf)
