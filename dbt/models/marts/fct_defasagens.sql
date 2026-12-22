-- Para cada defasagem de 0 a 24 meses: correlação entre a variação da Selic em 12 meses
-- (k meses antes) e a variação do indicador em 12 meses. É associação, não causa.
with selic as (
    select
        atual.mes,
        atual.selic_media - anterior.selic_media as variacao_selic
    from {{ ref('int_selic_mensal') }} as atual
    inner join {{ ref('int_selic_mensal') }} as anterior
        on anterior.mes = date_sub(atual.mes, interval 1 year)
),

pares as (
    select
        v.territorio,
        v.indicador,
        k as defasagem_meses,
        v.mes,
        s.variacao_selic,
        v.variacao_12m
    from {{ ref('int_variacoes_anuais') }} as v
    cross join unnest(generate_array(0, 24)) as k
    inner join selic as s
        on s.mes = date_sub(v.mes, interval k month)
    where v.variacao_12m is not null
),

amostras as (
    select 'tudo' as amostra, * from pares
    union all
    -- Sensibilidade: sem os anos em que a pandemia distorce as comparações anuais.
    select 'sem_pandemia' as amostra, * from pares
    where mes not between date '2020-03-01' and date '2021-12-01'
    union all
    -- Estabilidade: a relação se mantém em cada metade do período?
    select 'ate_2019' as amostra, * from pares where mes < date '2020-01-01'
    union all
    select 'desde_2020' as amostra, * from pares where mes >= date '2020-01-01'
)

select
    amostra,
    territorio,
    indicador,
    defasagem_meses,
    corr(variacao_selic, variacao_12m) as correlacao,
    count(*) as observacoes
from amostras
group by amostra, territorio, indicador, defasagem_meses
