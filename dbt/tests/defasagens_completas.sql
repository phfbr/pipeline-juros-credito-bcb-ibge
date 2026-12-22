-- Toda correlação precisa de amostra mínima (o desemprego, trimestral, tem poucos pontos em cada metade) e ficar entre -1 e 1.
select * from {{ ref('fct_defasagens') }}
where observacoes < 16 or correlacao is null or abs(correlacao) > 1.000001
