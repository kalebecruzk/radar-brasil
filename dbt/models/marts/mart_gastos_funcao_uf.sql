-- Gastos por função e por subfunção por UF: despesas empenhadas acumuladas no
-- exercício e bimestre mais recentes (intra + exceto intra-orçamentárias).
-- Cada nível fecha no TOTAL (III) da UF; a participação é calculada dentro
-- do nível, para não somar a função com as próprias subfunções.
with recente as (
    {{ siconfi_periodo_recente() }}
),
despesas as (
    select
        s.uf,
        s.exercicio,
        s.periodo,
        s.nivel,
        s.conta,
        sum(s.valor) as valor_empenhado
    from {{ ref("stg_siconfi_despesa") }} s
    join recente r on s.exercicio = r.exercicio and s.periodo = r.periodo
    where s.coluna = 'DESPESAS EMPENHADAS ATÉ O BIMESTRE (b)'
        and s.nivel in ('funcao', 'subfuncao')
    group by 1, 2, 3, 4, 5
)
select
    d.uf,
    m.uf_nome,
    m.regiao,
    d.exercicio,
    d.periodo,
    d.nivel,
    d.conta as funcao_subfuncao,
    d.valor_empenhado,
    round(
        d.valor_empenhado * 100.0
        / sum(d.valor_empenhado) over (partition by d.uf, d.nivel),
        2
    ) as share_uf_pct
from despesas d
left join (
    select distinct uf, uf_nome, regiao
    from {{ ref("stg_ibge_municipios") }}
) m using (uf)
