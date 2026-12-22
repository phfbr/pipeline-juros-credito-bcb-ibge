-- Ciclos de alta e de queda da meta Selic (gaps and islands): mudanças seguidas na mesma
-- direção formam um ciclo, mesmo com pausas entre elas.
with mudancas as (
    select
        data_referencia as data_mudanca,
        valor as taxa_nova,
        lag(valor) over (order by data_referencia) as taxa_anterior
    from {{ ref('stg_series') }}
    where serie = 'selic_meta'
    qualify valor != taxa_anterior
),

direcoes as (
    select *, if(taxa_nova > taxa_anterior, 'alta', 'queda') as direcao
    from mudancas
),

quebras as (
    select
        *,
        if(direcao != lag(direcao) over (order by data_mudanca), 1, 0) as novo_ciclo
    from direcoes
),

numeradas as (
    select *, sum(novo_ciclo) over (order by data_mudanca) as ciclo
    from quebras
),

ciclos as (
    select
        ciclo + 1 as ciclo,
        any_value(direcao) as direcao,
        min(data_mudanca) as inicio,
        max(data_mudanca) as ultima_mudanca,
        array_agg(taxa_anterior order by data_mudanca limit 1)[offset(0)] as taxa_inicial,
        array_agg(taxa_nova order by data_mudanca desc limit 1)[offset(0)] as taxa_final,
        count(*) as decisoes
    from numeradas
    group by numeradas.ciclo
)

select
    c.*,
    c.taxa_final - c.taxa_inicial as variacao_pp,
    ini.juros_pf as juros_pf_inicio,
    m12.juros_pf as juros_pf_12m,
    ini.inadimplencia_pf as inadimplencia_inicio,
    m12.inadimplencia_pf as inadimplencia_12m,
    (safe_divide(m12.concessoes_pf_real, ini.concessoes_pf_real) - 1) * 100 as concessoes_reais_var_12m,
    (safe_divide(m12.varejo_br, ini.varejo_br) - 1) * 100 as varejo_br_var_12m,
    (safe_divide(m12.varejo_go, ini.varejo_go) - 1) * 100 as varejo_go_var_12m
from ciclos as c
left join {{ ref('int_indicadores_mensais') }} as ini
    on ini.mes = date_trunc(c.inicio, month)
left join {{ ref('int_indicadores_mensais') }} as m12
    on m12.mes = date_add(date_trunc(c.inicio, month), interval 12 month)
