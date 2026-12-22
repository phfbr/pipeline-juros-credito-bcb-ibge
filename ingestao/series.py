"""Catálogo das séries usadas no projeto. Uma linha por série, para revisar num lugar só."""

INICIO = "2012-01-01"

# Banco Central (SGS): id interno -> (código, periodicidade, unidade)
BCB = {
    "selic_meta": (432, "diaria", "% a.a."),
    "juros_pf_livre": (20740, "mensal", "% a.a."),
    "inadimplencia_pf": (21084, "mensal", "%"),
    "concessoes_pf": (20633, "mensal", "R$ milhões"),
    "saldo_credito_pf": (20541, "mensal", "R$ milhões"),
    "atividade_br": (24364, "mensal", "índice, com ajuste sazonal"),
    "atividade_go": (25384, "mensal", "índice, com ajuste sazonal"),
}

# IBGE (API de agregados): id interno -> parâmetros da consulta
IBGE = {
    "ipca_12m_oficial": {"tabela": 1737, "variavel": 2265, "localidades": "N1[all]",
                         "classificacao": None, "periodicidade": "mensal", "unidade": "%"},
    "ipca_mensal": {"tabela": 1737, "variavel": 63, "localidades": "N1[all]",
                    "classificacao": None, "periodicidade": "mensal", "unidade": "%"},
    "varejo_volume": {"tabela": 8880, "variavel": 7170, "localidades": "N1[all]|N3[52]",
                      "classificacao": "11046[56734]", "periodicidade": "mensal",
                      "unidade": "índice 2022=100, com ajuste sazonal"},
    "desocupacao": {"tabela": 4099, "variavel": 4099, "localidades": "N1[all]|N3[52]",
                    "classificacao": None, "periodicidade": "trimestral", "unidade": "%"},
}
