"""Recalcula as correlações em pandas, a partir do CSV bruto, e compara com o resultado do SQL.

Não usa nada do dbt: se os dois caminhos divergirem, há erro em um deles.
Uso: python -m relatorio.conferir
"""
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd

RAIZ = Path(__file__).resolve().parents[1]


def main():
    bruto = pd.read_csv(RAIZ / "dados" / "bruto" / "series.csv", parse_dates=["data_referencia"])
    mes_atual = pd.Timestamp(date.today().replace(day=1))
    calendario = pd.date_range("2012-01-01", mes_atual, freq="MS")

    def serie(nome, territorio="Brasil"):
        f = bruto[(bruto.serie == nome) & (bruto.territorio == territorio)]
        return f.set_index("data_referencia").valor.sort_index()

    selic = serie("selic_meta").resample("MS").mean()
    selic = selic[selic.index < mes_atual].reindex(calendario)
    variacao_selic = selic - selic.shift(12)

    indice_precos = (1 + serie("ipca_mensal") / 100).cumprod().reindex(calendario)
    concessoes = serie("concessoes_pf").reindex(calendario) / indice_precos  # a base não muda a variação

    def pontos(s):
        s = s.reindex(calendario)
        return s - s.shift(12)

    def percentual(s):
        s = s.reindex(calendario)
        return (s / s.shift(12) - 1) * 100

    variacoes = {
        ("Brasil", "juros_pf"): pontos(serie("juros_pf_livre")),
        ("Brasil", "inadimplencia_pf"): pontos(serie("inadimplencia_pf")),
        ("Brasil", "concessoes_reais"): percentual(concessoes),
        ("Brasil", "varejo"): percentual(serie("varejo_volume")),
        ("Brasil", "atividade"): percentual(serie("atividade_br")),
        ("Goiás", "varejo"): percentual(serie("varejo_volume", "Goiás")),
        ("Goiás", "atividade"): percentual(serie("atividade_go", "Goiás")),
        ("Brasil", "desocupacao"): pontos(serie("desocupacao")),
        ("Goiás", "desocupacao"): pontos(serie("desocupacao", "Goiás")),
    }

    sql = pd.read_csv(RAIZ / "resultados" / "fct_defasagens.csv")
    pandemia = (calendario >= "2020-03-01") & (calendario <= "2021-12-01")
    maior_diferenca = 0.0
    for r in sql.itertuples():
        par = pd.DataFrame({"x": variacao_selic.shift(r.defasagem_meses),
                            "y": variacoes[(r.territorio, r.indicador)]})
        if r.amostra == "sem_pandemia":
            par = par[~pandemia]
        elif r.amostra == "ate_2019":
            par = par[calendario < "2020-01-01"]
        elif r.amostra == "desde_2020":
            par = par[calendario >= "2020-01-01"]
        par = par.dropna()
        if len(par) != r.observacoes:
            raise SystemExit(f"Observações diferentes em {r}: pandas={len(par)}")
        maior_diferenca = max(maior_diferenca, abs(np.corrcoef(par.x, par.y)[0, 1] - r.correlacao))
    print(f"{len(sql)} correlações conferidas; maior diferença SQL x pandas: {maior_diferenca:.2e}")
    if maior_diferenca > 1e-4:
        raise SystemExit("DIVERGÊNCIA entre SQL e pandas")


if __name__ == "__main__":
    main()
