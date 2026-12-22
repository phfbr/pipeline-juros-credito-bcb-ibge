-- Formato longo, com a variação contra o mesmo período do ano anterior.
-- Taxas: diferença em pontos percentuais. Índices e valores: variação percentual.
with longo as (
    select mes, 'Brasil' as territorio, indicador, valor
    from {{ ref('int_indicadores_mensais') }}
    unpivot (valor for indicador in (
        juros_pf as 'juros_pf', inadimplencia_pf as 'inadimplencia_pf',
        concessoes_pf_real as 'concessoes_reais', varejo_br as 'varejo', atividade_br as 'atividade'))

    union all

    select mes, 'Goiás' as territorio, indicador, valor
    from {{ ref('int_indicadores_mensais') }}
    unpivot (valor for indicador in (varejo_go as 'varejo', atividade_go as 'atividade'))

    union all

    select data_referencia as mes, territorio, 'desocupacao' as indicador, valor
    from {{ ref('stg_series') }}
    where serie = 'desocupacao'
)

select
    atual.mes,
    atual.territorio,
    atual.indicador,
    atual.valor,
    case
        when atual.indicador in ('juros_pf', 'inadimplencia_pf', 'desocupacao') then atual.valor - anterior.valor
        else (safe_divide(atual.valor, anterior.valor) - 1) * 100
    end as variacao_12m
from longo as atual
left join longo as anterior
    on anterior.territorio = atual.territorio
    and anterior.indicador = atual.indicador
    and anterior.mes = date_sub(atual.mes, interval 1 year)
