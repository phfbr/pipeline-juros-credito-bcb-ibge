-- Toda correlação precisa de amostra razoável e ficar entre -1 e 1.
select * from {{ ref('fct_defasagens') }}
where observacoes < 24 or correlacao is null or abs(correlacao) > 1.000001
