select serie, territorio, data_referencia, count(*) as linhas
from {{ ref('stg_series') }}
group by 1, 2, 3
having count(*) > 1
