select
    serie,
    fonte,
    codigo_fonte,
    territorio,
    data_referencia,
    valor,
    extraido_em
from {{ source('bruto', 'series') }}
-- Segunda barreira contra datas futuras (a meta Selic é publicada adiante).
where data_referencia <= current_date('America/Sao_Paulo')
