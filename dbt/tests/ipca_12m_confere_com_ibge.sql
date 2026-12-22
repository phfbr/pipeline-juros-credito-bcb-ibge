-- Reconciliação: o IPCA 12 meses calculado aqui deve bater com o publicado pelo IBGE.
-- Folga de 0,05 ponto porque o IBGE publica as variações mensais arredondadas.
select mes, ipca_12m, ipca_12m_oficial
from {{ ref('int_indicadores_mensais') }}
where abs(ipca_12m - ipca_12m_oficial) > 0.05
