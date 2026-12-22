"""Baixa as tabelas finais (marts) do BigQuery para resultados/*.csv.

Uso: python -m relatorio.exportar
"""
import os
from pathlib import Path

from google.cloud import bigquery

PROJETO = os.environ.get("GCP_PROJECT", "portfolio-juros-credito")
SAIDA = Path(__file__).resolve().parents[1] / "resultados"
TABELAS = {
    "fct_indicadores_mensais": "mes",
    "fct_comparativo_go_br": "indicador, mes",
    "fct_defasagens": "amostra, territorio, indicador, defasagem_meses",
    "fct_ciclos_selic": "ciclo",
}


def main():
    cliente = bigquery.Client(project=PROJETO, location="US")
    SAIDA.mkdir(exist_ok=True)
    for tabela, ordem in TABELAS.items():
        dados = cliente.query(f"select * from marts.{tabela} order by {ordem}").to_dataframe(
            create_bqstorage_client=False)
        dados.to_csv(SAIDA / f"{tabela}.csv", index=False, float_format="%.6f")
        print(f"{tabela}: {len(dados)} linhas")


if __name__ == "__main__":
    main()
