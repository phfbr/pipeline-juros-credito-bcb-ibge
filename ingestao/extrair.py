"""Baixa as séries do BCB e do IBGE e grava um CSV "bruto" no formato longo.

Uso: python -m ingestao.extrair
"""
import csv
import sys
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

from ingestao.series import BCB, IBGE, INICIO

URL_BCB = "https://api.bcb.gov.br/dados/serie/bcdata.sgs.{codigo}/dados"
URL_IBGE = "https://servicodados.ibge.gov.br/api/v3/agregados/{tabela}/periodos/all/variaveis/{variavel}"
COLUNAS = ["serie", "fonte", "codigo_fonte", "territorio", "data_referencia", "valor", "extraido_em"]
# Marcas que o IBGE usa quando não há número (sigilo, não disponível, zero não aplicável).
SEM_VALOR = {"", "-", "..", "...", "X"}


def janelas(inicio: date, fim: date, anos: int = 10):
    """Divide o período em blocos menores que `anos` (limite do SGS para séries diárias)."""
    atual = inicio
    while atual <= fim:
        proximo = atual.replace(year=atual.year + anos, day=min(atual.day, 28))
        limite = min(proximo - timedelta(days=1), fim)
        yield atual, limite
        atual = limite + timedelta(days=1)


def data_ibge(periodo: str, periodicidade: str) -> date:
    """Converte o período do IBGE. Em tabela trimestral, '202603' é o 3º trimestre, não março."""
    ano, numero = int(periodo[:4]), int(periodo[4:])
    if periodicidade == "trimestral":
        if not 1 <= numero <= 4:
            raise ValueError(f"Trimestre inválido: {periodo}")
        return date(ano, (numero - 1) * 3 + 1, 1)
    return date(ano, numero, 1)


def ler_bcb(registros, inicio: date, hoje: date):
    """Transforma a resposta do SGS em (data, valor). Descarta datas futuras."""
    for r in registros:
        data = datetime.strptime(r["data"], "%d/%m/%Y").date()
        # A série 432 (meta Selic) é publicada com datas à frente, até a próxima reunião do Copom.
        if inicio <= data <= hoje and r["valor"] not in SEM_VALOR:
            yield data, float(r["valor"])


def ler_ibge(resposta, periodicidade: str, inicio: date):
    """Transforma a resposta do IBGE em (território, data, valor)."""
    for resultado in resposta[0]["resultados"]:
        for serie in resultado["series"]:
            territorio = serie["localidade"]["nome"]
            for periodo, valor in serie["serie"].items():
                data = data_ibge(periodo, periodicidade)
                if data >= inicio and valor not in SEM_VALOR:
                    yield territorio, data, float(valor)


def nova_sessao() -> requests.Session:
    sessao = requests.Session()
    repetir = Retry(total=4, backoff_factor=1.5, status_forcelist=[429, 500, 502, 503, 504])
    sessao.mount("https://", HTTPAdapter(max_retries=repetir))
    sessao.headers["Accept"] = "application/json"
    return sessao


def baixar_bcb(sessao, codigo: int, inicio: date, hoje: date):
    registros = []
    for de, ate in janelas(inicio, hoje):
        resposta = sessao.get(
            URL_BCB.format(codigo=codigo),
            params={"formato": "json", "dataInicial": de.strftime("%d/%m/%Y"),
                    "dataFinal": ate.strftime("%d/%m/%Y")},
            timeout=60,
        )
        if resposta.status_code == 404:  # o SGS responde 404 quando o bloco não tem dados
            continue
        resposta.raise_for_status()
        registros.extend(resposta.json())
    return registros


def baixar_ibge(sessao, cfg: dict):
    params = {"localidades": cfg["localidades"]}
    if cfg["classificacao"]:
        params["classificacao"] = cfg["classificacao"]
    resposta = sessao.get(URL_IBGE.format(**cfg), params=params, timeout=90)
    resposta.raise_for_status()
    return resposta.json()


def extrair(hoje: date):
    inicio = date.fromisoformat(INICIO)
    extraido_em = datetime.now(timezone.utc).isoformat(timespec="seconds")
    sessao = nova_sessao()
    linhas = []

    def juntar(serie, fonte, codigo, registros):
        novos = [[serie, fonte, codigo, territorio, data.isoformat(), valor, extraido_em]
                 for territorio, data, valor in registros]
        if not novos:
            raise RuntimeError(f"Série {serie} voltou vazia")
        linhas.extend(novos)
        datas = sorted(n[4] for n in novos)
        print(f"{serie:<18} {len(novos):>6} linhas  {datas[0]} a {datas[-1]}")

    for serie, (codigo, _, _) in BCB.items():
        territorio = "Goiás" if serie.endswith("_go") else "Brasil"
        dados = ler_bcb(baixar_bcb(sessao, codigo, inicio, hoje), inicio, hoje)
        juntar(serie, "BCB", codigo, ((territorio, d, v) for d, v in dados))

    for serie, cfg in IBGE.items():
        dados = ler_ibge(baixar_ibge(sessao, cfg), cfg["periodicidade"], inicio)
        juntar(serie, "IBGE", cfg["tabela"], dados)

    return linhas


def main():
    destino = Path(__file__).resolve().parents[1] / "dados" / "bruto" / "series.csv"
    linhas = extrair(date.today())
    destino.parent.mkdir(parents=True, exist_ok=True)
    with destino.open("w", newline="", encoding="utf-8") as arquivo:
        escritor = csv.writer(arquivo)
        escritor.writerow(COLUNAS)
        escritor.writerows(linhas)
    print(f"Total: {len(linhas)} linhas em {destino}")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
