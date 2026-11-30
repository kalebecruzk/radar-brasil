{#- Par (exercício, bimestre) mais recente com totais de despesa empenhada.
    Escolhe um par existente — max(exercicio) e max(periodo) separados podem
    combinar o ano novo com um bimestre que só existe no ano anterior. -#}
{% macro siconfi_periodo_recente() %}
    select exercicio, periodo
    from {{ ref("stg_siconfi_despesa") }}
    where coluna = 'DESPESAS EMPENHADAS ATÉ O BIMESTRE (b)'
        and nivel = 'total'
    group by exercicio, periodo
    order by exercicio desc, periodo desc
    limit 1
{% endmacro %}
