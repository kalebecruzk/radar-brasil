{#- Par (exercício, bimestre) mais recente entregue por todas as UFs coletadas.
    Escolhe um par existente — max(exercicio) e max(periodo) separados podem
    combinar o ano novo com um bimestre que só existe no ano anterior — e
    ignora bimestres que só parte dos estados entregou, para que os totais
    nacionais comparem o mesmo conjunto de UFs. -#}
{% macro siconfi_periodo_recente() %}
    with cobertura as (
        select exercicio, periodo, count(distinct uf) as ufs
        from {{ ref("stg_siconfi_despesa") }}
        where coluna = 'DESPESAS EMPENHADAS ATÉ O BIMESTRE (b)'
            and nivel = 'total'
        group by exercicio, periodo
    )
    select exercicio, periodo
    from cobertura
    where ufs = (select max(ufs) from cobertura)
    order by exercicio desc, periodo desc
    limit 1
{% endmacro %}
