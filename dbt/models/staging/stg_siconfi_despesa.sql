-- O Anexo 02 lista cada função como subtotal seguido das suas subfunções,
-- todas com o mesmo cod_conta: o nível vem da classificação funcional
-- (Portaria MOG 42/1999, seed funcoes_orcamentarias).
with funcoes as (
    select lower(strip_accents(trim(funcao))) as conta_norm
    from {{ ref("funcoes_orcamentarias") }}
)
select
    s.cod_ibge,
    s.uf,
    s.exercicio,
    s.periodo,
    s.rotulo,
    s.conta,
    s.coluna,
    s.valor,
    case
        when s.conta like 'DESPESAS%' or s.conta like 'TOTAL%' then 'total'
        when f.conta_norm is not null then 'funcao'
        else 'subfuncao'
    end as nivel
from {{ source("raw", "siconfi_despesa_funcao") }} s
left join funcoes f on lower(strip_accents(trim(s.conta))) = f.conta_norm
