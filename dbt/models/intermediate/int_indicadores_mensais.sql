-- Uma linha por mês, uma coluna por indicador.
with mensais as (
    select
        data_referencia as mes,
        max(if(serie = 'ipca_mensal', valor, null)) as ipca_mensal,
        max(if(serie = 'ipca_12m_oficial', valor, null)) as ipca_12m_oficial,
        max(if(serie = 'juros_pf_livre', valor, null)) as juros_pf,
        max(if(serie = 'inadimplencia_pf', valor, null)) as inadimplencia_pf,
        max(if(serie = 'concessoes_pf', valor, null)) as concessoes_pf_nominal,
        max(if(serie = 'saldo_credito_pf', valor, null)) as saldo_pf_nominal,
        max(if(serie = 'atividade_br', valor, null)) as atividade_br,
        max(if(serie = 'atividade_go', valor, null)) as atividade_go,
        max(if(serie = 'varejo_volume' and territorio = 'Brasil', valor, null)) as varejo_br,
        max(if(serie = 'varejo_volume' and territorio = 'Goiás', valor, null)) as varejo_go
    from {{ ref('stg_series') }}
    where serie not in ('selic_meta', 'desocupacao')
    group by mes
),

com_ipca as (
    select
        *,
        -- IPCA acumulado em 12 meses = produto das 12 variações mensais (soma de logaritmos).
        if(count(ipca_mensal) over doze = 12,
           (exp(sum(ln(1 + ipca_mensal / 100)) over doze) - 1) * 100,
           null) as ipca_12m,
        -- Índice de preços encadeado, para deflacionar valores em reais.
        exp(sum(ln(1 + ipca_mensal / 100)) over (order by mes)) as indice_precos
    from mensais
    window doze as (order by mes rows between 11 preceding and current row)
),

-- Preços de referência: o último mês que tem dado de crédito.
base as (
    select indice_precos as indice_base
    from com_ipca
    where concessoes_pf_nominal is not null
    qualify row_number() over (order by mes desc) = 1
)

select
    c.mes,
    s.selic_media,
    s.selic_fim_mes,
    c.ipca_mensal,
    c.ipca_12m,
    c.ipca_12m_oficial,
    -- Juro real "ex-post" (fórmula de Fisher): Selic descontada da inflação dos 12 meses anteriores.
    ((1 + s.selic_media / 100) / (1 + c.ipca_12m / 100) - 1) * 100 as juro_real,
    c.juros_pf,
    c.inadimplencia_pf,
    c.concessoes_pf_nominal,
    c.concessoes_pf_nominal * b.indice_base / c.indice_precos as concessoes_pf_real,
    c.saldo_pf_nominal * b.indice_base / c.indice_precos as saldo_pf_real,
    c.atividade_br,
    c.atividade_go,
    c.varejo_br,
    c.varejo_go
from com_ipca as c
cross join base as b
left join {{ ref('int_selic_mensal') }} as s using (mes)
where s.selic_media is not null
