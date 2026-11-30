-- Totais de despesa empenhada por UF (exercício/período mais recentes).
-- O rótulo "Exceto Intra-Orçamentárias" carrega os três totais do RREO:
-- (I) exceto intra, (II) intra e (III) = I + II.
with recente as (
    select
        max(exercicio) as exercicio,
        max(periodo) as periodo
    from {{ ref("stg_siconfi_despesa") }}
    where coluna = 'DESPESAS EMPENHADAS ATÉ O BIMESTRE (b)'
        and nivel = 'total'
)
select
    s.uf,
    m.uf_nome,
    m.regiao,
    s.exercicio,
    s.periodo,
    s.conta,
    s.valor as valor_empenhado
from {{ ref("stg_siconfi_despesa") }} s
join recente r on s.exercicio = r.exercicio and s.periodo = r.periodo
left join (
    select distinct uf, uf_nome, regiao
    from {{ ref("stg_ibge_municipios") }}
) m using (uf)
where s.coluna = 'DESPESAS EMPENHADAS ATÉ O BIMESTRE (b)'
    and s.nivel = 'total'
    and s.rotulo like '%Exceto%'
