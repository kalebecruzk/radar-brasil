-- Funções e subfunções de cada UF devem somar o TOTAL (III) do RREO
-- (tolerância de R$ 1 para arredondamento). Retorna as UFs que não fecham.
with niveis as (
    select uf, nivel, sum(valor_empenhado) as soma
    from {{ ref("mart_gastos_funcao_uf") }}
    group by 1, 2
),
totais as (
    select uf, valor_empenhado as total
    from {{ ref("mart_gastos_uf") }}
    where conta like 'TOTAL%'
)
select n.uf, n.nivel, n.soma, t.total
from niveis n
join totais t using (uf)
where abs(n.soma - t.total) > 1
