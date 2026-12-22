-- Meta Selic por mês: média do mês e valor no último dia. O mês corrente fica de fora por estar incompleto.
select
    date_trunc(data_referencia, month) as mes,
    avg(valor) as selic_media,
    array_agg(valor order by data_referencia desc limit 1)[offset(0)] as selic_fim_mes
from {{ ref('stg_series') }}
where serie = 'selic_meta'
  and data_referencia < date_trunc(current_date('America/Sao_Paulo'), month)
group by mes
