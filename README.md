# Selic, crédito e varejo: pipeline com BCB, IBGE, BigQuery e dbt

Projeto de portfólio de engenharia de analytics com dados públicos reais. A pergunta: **quando a Selic muda, em quanto tempo isso chega ao crédito das famílias e ao varejo, no Brasil e em Goiás?**

- **Relatório (abre direto no navegador):** https://phfbr.github.io/pipeline-juros-credito-bcb-ibge/
- **Documentação e linhagem do dbt:** https://phfbr.github.io/pipeline-juros-credito-bcb-ibge/dbt.html

## O que encontrei (dados até o fim de 2026)

Maior correlação entre variações em 12 meses, testando atrasos de 0 a 24 meses:

| Indicador (Brasil) | 2012 a 2019 | 2020 a 2026 | Se mantém? |
|---|---|---|---|
| Juros do crédito livre às famílias | +0,91 (3 meses) | +0,92 (2 meses) | sim |
| Inadimplência das famílias | +0,46 (9 meses) | +0,72 (6 meses) | mesma direção |
| Novas concessões, sem inflação | -0,67 (17 meses) | -0,39 (12 meses) | mesma direção |
| Volume de vendas no varejo | -0,59 (11 meses) | +0,27 (24 meses) | não |

Atividade econômica e desemprego também mudam entre os períodos. Em Goiás a relação é fraca ou instável.

## Como funciona

```
APIs do BCB e do IBGE  ->  Python  ->  BigQuery (bruto)  ->  dbt (staging, intermediate, marts)  ->  relatório HTML
```

| Camada | O que faz |
|---|---|
| `bruto` | dados como vieram das APIs, com tipos declarados |
| `staging` | padronização e corte de datas futuras |
| `intermediate` | meses alinhados, IPCA em 12 meses, juro real, valores sem inflação, variações anuais |
| `marts` | indicadores mensais, defasagens, ciclos da Selic e comparativo Goiás x Brasil |

## Decisões (e por quê)

| Decisão | Motivo |
|---|---|
| BigQuery sandbox | Sem cartão e sem cobrança. Não aceita DML, e as tabelas expiram em 60 dias |
| Modelos `view` e `table`, sem incrementais | O volume é pequeno (menos de 10 mil linhas), então reconstruir tudo é simples e suficiente |
| IPCA e desemprego pelo IBGE | É a fonte original, e o desemprego tem recorte por estado |
| Separar 2012–2019 e 2020–2026 | O número do período todo escondia relações que se invertem |
| Conferência em pandas | Um segundo caminho, fora do SQL, para as correlações |

## Testes e conferências

- `dbt build`: nulos, duplicidade, meses sem lacuna, datas futuras, valores aceitos e o IPCA de 12 meses contra o publicado pelo IBGE.
- `python -m unittest`: janelas de consulta, datas trimestrais do IBGE, leitura das APIs e schema da carga.
- `python -m relatorio.conferir`: refaz as correlações em pandas e compara com o SQL.

## Limitações

- Correlação não é causa. Não há controle de renda, câmbio, política fiscal ou crédito direcionado.
- Sem teste de significância: as janelas de 12 meses se sobrepõem e há poucos ciclos completos.
- Escolher o maior valor entre 25 atrasos tende a exagerar a relação.
- O crédito entra só no total do país.
- Os órgãos revisam números já publicados. A atualização ainda é manual.

## Como reproduzir

Testado com Python 3.12.10 no Windows 11. Precisa de um projeto no BigQuery (o sandbox serve) e do Google Cloud CLI.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
gcloud.cmd auth application-default login
$env:GCP_PROJECT = "id-do-seu-projeto"
.\.venv\Scripts\python.exe -m ingestao.extrair
.\.venv\Scripts\python.exe -m ingestao.carregar
cd dbt
..\.venv\Scripts\dbt.exe build --profiles-dir .
cd ..
.\.venv\Scripts\python.exe -m relatorio.exportar
.\.venv\Scripts\python.exe -m relatorio.conferir
.\.venv\Scripts\python.exe -m relatorio.gerar
```

## Estrutura

```
ingestao/     leitura das APIs e carga no BigQuery
dbt/          modelos, testes e documentação
relatorio/    exportação dos marts, conferência em pandas e geração do HTML
tests/        testes em Python
dados/bruto/  dados baixados
resultados/   tabelas finais em CSV
docs/         relatório e documentação do dbt (GitHub Pages)
```

## Uso de IA

Desenvolvi o projeto em parceria com o Claude, da Anthropic. Defini o tema e o escopo e aprovei a pergunta e as decisões de método. O código foi gerado com a IA a partir dos meus pedidos.

## Autor

Pedro Henrique Barbosa, Goiânia/GO. [github.com/phfbr](https://github.com/phfbr)
