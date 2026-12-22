select
    mes,
    indicador,
    max(if(territorio = 'Brasil', valor, null)) as valor_br,
    max(if(territorio = 'Goiás', valor, null)) as valor_go,
    max(if(territorio = 'Brasil', variacao_12m, null)) as variacao_12m_br,
    max(if(territorio = 'Goiás', variacao_12m, null)) as variacao_12m_go
from {{ ref('int_variacoes_anuais') }}
where indicador in ('varejo', 'atividade', 'desocupacao')
group by mes, indicador
