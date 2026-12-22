select mes, mes_anterior
from (
    select mes, lag(mes) over (order by mes) as mes_anterior
    from {{ ref('int_indicadores_mensais') }}
)
where date_diff(mes, mes_anterior, month) != 1
