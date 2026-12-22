"""Carrega dados/bruto/series.csv no BigQuery (dataset `bruto`, tabela `series`).

Uso: python -m ingestao.carregar
"""
import os
import sys
from pathlib import Path

from google.cloud import bigquery

PROJETO = os.environ.get("GCP_PROJECT", "portfolio-juros-credito")
DATASET = "bruto"
TABELA = "series"
REGIAO = "US"
ARQUIVO = Path(__file__).resolve().parents[1] / "dados" / "bruto" / "series.csv"

# Mesma ordem das colunas do CSV. Schema explícito: nada de tipo adivinhado pelo BigQuery.
SCHEMA = [
    bigquery.SchemaField("serie", "STRING", mode="REQUIRED"),
    bigquery.SchemaField("fonte", "STRING", mode="REQUIRED"),
    bigquery.SchemaField("codigo_fonte", "INTEGER", mode="REQUIRED"),
    bigquery.SchemaField("territorio", "STRING", mode="REQUIRED"),
    bigquery.SchemaField("data_referencia", "DATE", mode="REQUIRED"),
    bigquery.SchemaField("valor", "FLOAT", mode="REQUIRED"),
    bigquery.SchemaField("extraido_em", "TIMESTAMP", mode="REQUIRED"),
]


def main():
    cliente = bigquery.Client(project=PROJETO, location=REGIAO)
    cliente.create_dataset(f"{PROJETO}.{DATASET}", exists_ok=True)
    destino = f"{PROJETO}.{DATASET}.{TABELA}"
    # Recriar a tabela reinicia o prazo de expiração de 60 dias do sandbox.
    cliente.delete_table(destino, not_found_ok=True)
    config = bigquery.LoadJobConfig(
        schema=SCHEMA, source_format=bigquery.SourceFormat.CSV, skip_leading_rows=1)
    with ARQUIVO.open("rb") as arquivo:
        cliente.load_table_from_file(arquivo, destino, job_config=config).result()
    tabela = cliente.get_table(destino)
    print(f"{destino}: {tabela.num_rows} linhas; expira em {tabela.expires}")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
