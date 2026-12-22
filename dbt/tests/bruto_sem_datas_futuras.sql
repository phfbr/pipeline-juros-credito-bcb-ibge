select * from {{ source('bruto', 'series') }}
where data_referencia > current_date('America/Sao_Paulo')
