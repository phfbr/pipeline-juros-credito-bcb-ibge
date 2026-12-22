"""Gera docs/index.html a partir de resultados/*.csv. SVG e fontes embutidos: abre sem internet.

Os números do texto são calculados aqui a partir dos CSVs; nenhum é digitado.
Uso: python -m relatorio.gerar
"""
import base64
import html
import json
from pathlib import Path

import pandas as pd

RAIZ = Path(__file__).resolve().parents[1]
RES = RAIZ / "resultados"
MESES = "jan fev mar abr mai jun jul ago set out nov dez".split()


def num(v, casas=1, sinal=False):
    if pd.isna(v):
        return "–"
    return f"{v:{'+' if sinal else ''},.{casas}f}".replace(",", "§").replace(".", ",").replace("§", ".")


def mes(d):
    return f"{MESES[d.month - 1]}/{d.year}"


def forca(r):
    r = abs(r)
    return "forte" if r >= 0.7 else "clara" if r >= 0.5 else "moderada" if r >= 0.3 else "fraca"


# ------------------------------------------------------------------ gráficos em SVG
_graficos = []


def linhas(series, rotulos_x, titulo, casas=1, ticks_x=None, destaque=None, zero=False):
    """series = [(nome, valores, classe)]. Uma escala só; o valor sob o cursor aparece no título."""
    larg, alt, esq, dir_, topo, base = 480, 210, 40, 10, 10, 24
    validos = [v for _, vs, _ in series for v in vs if not pd.isna(v)]
    vmin, vmax = min(validos), max(validos)
    if zero:
        vmin, vmax = min(vmin, 0), max(vmax, 0)
    folga = (vmax - vmin) * 0.06 or 1
    vmin, vmax = vmin - folga, vmax + folga
    n = len(rotulos_x)
    x = lambda i: esq + i * (larg - esq - dir_) / (n - 1)
    y = lambda v: topo + (vmax - v) * (alt - topo - base) / (vmax - vmin)

    bruto = (vmax - vmin) / 4
    potencia = 10 ** len(str(int(bruto))) / 10 if bruto >= 1 else 0.1 if bruto >= 0.1 else 0.01
    passo = next(m * potencia for m in (1, 2, 2.5, 5, 10, 20) if m * potencia >= bruto)
    casas_eixo = 0 if passo >= 1 and passo == int(passo) else 1 if passo >= 0.1 else 2
    partes = []
    t = (vmin // passo + 1) * passo
    while t <= vmax:
        classe = "zero" if zero and abs(t) < 1e-9 else "grade"
        partes.append(f'<line class="{classe}" x1="{esq}" x2="{larg - dir_}" y1="{y(t):.1f}" y2="{y(t):.1f}"/>'
                      f'<text class="eixo" x="{esq - 6}" y="{y(t) + 4:.1f}" text-anchor="end">{num(t, casas_eixo)}</text>')
        t += passo
    for i, rotulo in ticks_x:
        partes.append(f'<text class="eixo" x="{x(i):.1f}" y="{alt - 6}" text-anchor="middle">{rotulo}</text>')
    for _, valores, classe in series:
        d, caneta = "", "M"
        for i, v in enumerate(valores):
            if pd.isna(v):
                caneta = "M"
                continue
            d += f"{caneta}{x(i):.1f} {y(v):.1f}"
            caneta = "L"
        partes.append(f'<path class="{classe}" d="{d}"/>')
    if destaque is not None:
        v = series[0][1][destaque]
        partes.append(f'<circle class="pico" cx="{x(destaque):.1f}" cy="{y(v):.1f}" r="4.5"/>')

    dados = {"x": rotulos_x, "esq": esq, "dir": dir_, "larg": larg, "casas": casas,
             "s": [[nome, [None if pd.isna(v) else round(float(v), 4) for v in vs], classe]
                   for nome, vs, classe in series]}
    _graficos.append(dados)
    legenda = ""
    if len(series) > 1:
        legenda = '<div class="leg">' + "".join(f'<span class="{c}">{nome}</span>' for nome, _, c in series) + "</div>"
    return (f'<figure data-g="{len(_graficos) - 1}"><figcaption>{titulo}</figcaption>{legenda}'
            f'<svg viewBox="0 0 {larg} {alt}" role="img" aria-label="{html.escape(titulo)}">{"".join(partes)}'
            f'<line class="guia" y1="{topo}" y2="{alt - base}" x1="-9" x2="-9"/></svg>'
            f'<div class="val" aria-live="polite">&nbsp;</div></figure>')


def tabela(cabecalho, linhas_):
    h = "".join(f"<th>{c}</th>" for c in cabecalho)
    corpo = "".join("<tr>" + "".join(f"<td>{c}</td>" for c in linha) + "</tr>" for linha in linhas_)
    return f'<div class="tw"><table><thead><tr>{h}</tr></thead><tbody>{corpo}</tbody></table></div>'


# ------------------------------------------------------------------ dados
ind = pd.read_csv(RES / "fct_indicadores_mensais.csv", parse_dates=["mes"])
comp = pd.read_csv(RES / "fct_comparativo_go_br.csv", parse_dates=["mes"])
lag = pd.read_csv(RES / "fct_defasagens.csv")
ciclos = pd.read_csv(RES / "fct_ciclos_selic.csv", parse_dates=["inicio", "ultima_mudanca"])

NOMES = {"juros_pf": "Juros do crédito livre às famílias", "inadimplencia_pf": "Inadimplência das famílias",
         "concessoes_reais": "Novas concessões às famílias (sem inflação)", "varejo": "Volume de vendas no varejo",
         "atividade": "Atividade econômica", "desocupacao": "Desemprego"}


def curva(territorio, indicador, amostra):
    f = lag[(lag.territorio == territorio) & (lag.indicador == indicador) & (lag.amostra == amostra)]
    return f.sort_values("defasagem_meses").correlacao.tolist()


def pico(territorio, indicador, amostra="tudo"):
    c = curva(territorio, indicador, amostra)
    k = max(range(len(c)), key=lambda i: abs(c[i]))
    return k, c[k]


def com_dado(coluna):
    return ind.dropna(subset=[coluna]).iloc[-1]


# ------------------------------------------------------------------ cartões
u_juros, u_inad, u_real = com_dado("juros_pf"), com_dado("inadimplencia_pf"), com_dado("juro_real")
recorde = u_inad.inadimplencia_pf >= ind.inadimplencia_pf.max()
cartoes = [
    ("Meta Selic", num(u_real.selic_fim_mes, 2) + "%", f"ao ano, fim de {mes(u_real.mes)}"),
    ("Juro real", num(u_real.juro_real) + "%", f"Selic descontada do IPCA de 12 meses, {mes(u_real.mes)}"),
    ("Juros às famílias", num(u_juros.juros_pf) + "%", f"ao ano, crédito livre, {mes(u_juros.mes)}"),
    ("Inadimplência das famílias", num(u_inad.inadimplencia_pf, 2) + "%",
     f"atraso acima de 90 dias, {mes(u_inad.mes)}" + (": maior valor desde 2012" if recorde else "")),
]

# ------------------------------------------------------------------ respostas
respostas = []
for ind_ in ["juros_pf", "inadimplencia_pf", "concessoes_reais", "varejo", "atividade"]:
    k, r = pico("Brasil", ind_)
    k2, r2 = pico("Brasil", ind_, "sem_pandemia")
    leitura = forca(r) if abs(r) >= 0.2 else "sem padrão"
    respostas.append([NOMES[ind_], f"{k} meses" if abs(r) >= 0.2 else "–", num(r, 2, True),
                      f"{num(r2, 2, True)} em {k2} m", leitura])

# ------------------------------------------------------------------ gráficos
ticks_lag = [(k, str(k)) for k in range(0, 25, 6)]
g_lag = ""
for ind_ in ["juros_pf", "inadimplencia_pf", "concessoes_reais", "varejo"]:
    k, r = pico("Brasil", ind_)
    g_lag += linhas([("Período todo", curva("Brasil", ind_, "tudo"), "a"),
                     ("Sem a pandemia", curva("Brasil", ind_, "sem_pandemia"), "b")],
                    [f"{i} meses" for i in range(25)], NOMES[ind_], casas=2, ticks_x=ticks_lag,
                    destaque=k, zero=True)


def ticks_anos(datas, a_cada=3):
    return [(i, str(d.year)) for i, d in enumerate(datas) if d.month == 1 and (d.year - 2012) % a_cada == 0]


datas = list(ind.mes)
g_tempo = "".join(
    linhas([(t, ind[c].tolist(), "a")], [mes(d) for d in datas], t, casas=casas, ticks_x=ticks_anos(datas))
    for c, t, casas in [("selic_media", "Meta Selic, % ao ano", 2),
                        ("juros_pf", "Juros do crédito livre às famílias, % ao ano", 1),
                        ("inadimplencia_pf", "Inadimplência das famílias, %", 2),
                        ("concessoes_pf_real", "Concessões às famílias, R$ milhões a preços de hoje", 0)])

g_go = ""
for ind_, titulo in [("varejo", "Varejo: volume, índice 2022 = 100"), ("atividade", "Atividade: IBC-Br e IBCR-GO"),
                     ("desocupacao", "Desemprego, % (trimestral)")]:
    f = comp[comp.indicador == ind_].sort_values("mes")
    d = list(f.mes)
    rot = [f"{(x.month - 1) // 3 + 1}º tri/{x.year}" for x in d] if ind_ == "desocupacao" else [mes(x) for x in d]
    g_go += linhas([("Goiás", f.valor_go.tolist(), "a"), ("Brasil", f.valor_br.tolist(), "b")],
                   rot, titulo, ticks_x=ticks_anos(d))

tab_go = []
for ind_ in ["varejo", "desocupacao", "atividade"]:
    cel = [NOMES[ind_]]
    for t in ["Brasil", "Goiás"]:
        k, r = pico(t, ind_)
        cel.append(f"{num(r, 2, True)} em {k} m")
    tab_go.append(cel)

tab_ciclos = []
for c in ciclos.itertuples():
    nota = "*" if c.ciclo == 1 else ""
    tab_ciclos.append([
        f"{c.direcao.capitalize()}{nota}", f"{mes(c.inicio)} a {mes(c.ultima_mudanca)}",
        f"{num(c.taxa_inicial, 2)} → {num(c.taxa_final, 2)}",
        num(c.juros_pf_12m - c.juros_pf_inicio, 1, True), num(c.inadimplencia_12m - c.inadimplencia_inicio, 2, True),
        num(c.concessoes_reais_var_12m, 1, True), num(c.varejo_br_var_12m, 1, True), num(c.varejo_go_var_12m, 1, True)])

kj, rj = pico("Brasil", "juros_pf")
ki, ri = pico("Brasil", "inadimplencia_pf")
kc, rc = pico("Brasil", "concessoes_reais")
kv, rv = pico("Brasil", "varejo")
resumo = (f"Os juros do crédito acompanham a Selic em cerca de {kj} meses (correlação {num(rj, 2)}). "
          f"A relação com a inadimplência é mais forte {ki} meses depois ({num(ri, 2)}), e com as novas concessões, "
          f"{kc} meses depois ({num(rc, 2)}). No varejo a relação é {forca(rv)} ({num(rv, 2)}).")

# ------------------------------------------------------------------ HTML
fonte = lambda n: base64.b64encode((RAIZ / "assets" / "fontes" / n).read_bytes()).decode()
sql_defasagem = html.escape((RAIZ / "dbt" / "models" / "marts" / "fct_defasagens.sql").read_text(encoding="utf-8"))

CSS = """
:root{--bg:#f7f6f2;--card:#fff;--bd:#dedbd2;--tx:#1d2324;--tx2:#4d5557;--mu:#6b7375;--ac:#0f6e6a;--g2:#a3a7a8;--grade:#e8e5dd}
*{box-sizing:border-box}html{scroll-behavior:smooth}
body{margin:0;background:var(--bg);color:var(--tx);font:16px/1.65 'DM Sans',system-ui,sans-serif}
.in{max-width:1040px;margin:0 auto;padding:0 28px}
header{border-top:4px solid var(--ac);border-bottom:1px solid var(--bd);padding:34px 0 24px}
.meta{font-size:13px;color:var(--mu);margin:0}
h1{font:600 36px/1.15 'Source Serif 4',Georgia,serif;margin:10px 0 10px;max-width:760px;letter-spacing:-.01em}
header p.sub{color:var(--tx2);max-width:720px;margin:0}
nav{position:sticky;top:0;background:var(--bg);border-bottom:1px solid var(--bd);z-index:2}
nav .in{display:flex;gap:22px;overflow-x:auto;white-space:nowrap}
nav a{color:var(--tx2);text-decoration:none;font-size:14px;padding:11px 0}nav a:hover{color:var(--ac)}
section{padding-top:52px;scroll-margin-top:30px}
h2{font:600 25px/1.25 'Source Serif 4',Georgia,serif;margin:0 0 8px}
p{margin:.6em 0;max-width:760px}.lead{color:var(--tx2)}
.kpis{display:grid;grid-template-columns:repeat(4,1fr);margin-top:28px;border-top:1px solid var(--tx);border-bottom:1px solid var(--bd)}
.kpi{padding:16px 18px 18px 0}.kpi+.kpi{padding-left:18px;border-left:1px solid var(--bd)}
.kpi span{display:block;font-size:13px;color:var(--tx2);line-height:1.4}
.kpi b{display:block;font:600 34px/1.1 'Source Serif 4',serif;margin:8px 0 6px;font-variant-numeric:lining-nums tabular-nums}
.resposta{border-left:3px solid var(--ac);padding:2px 0 2px 18px;margin:18px 0;font:400 20px/1.5 'Source Serif 4',serif;max-width:780px}
.tw{overflow-x:auto;background:var(--card);border:1px solid var(--bd);border-radius:6px;margin-top:16px}
table{border-collapse:collapse;width:100%;font-size:14px}
th,td{text-align:left;padding:10px 14px;border-bottom:1px solid var(--grade);font-variant-numeric:tabular-nums}
th{font-size:12.5px;color:var(--mu);font-weight:600}tbody tr:last-child td{border-bottom:0}
.grid{display:grid;grid-template-columns:1fr 1fr;gap:16px;margin-top:16px}
figure{margin:0;background:var(--card);border:1px solid var(--bd);border-radius:6px;padding:14px 14px 8px;min-width:0}
figcaption{font-weight:600;font-size:14px}
svg{width:100%;height:auto;display:block;margin-top:8px;touch-action:pan-y}
.grade{stroke:var(--grade)}.zero{stroke:#8f9596}.eixo{fill:var(--mu);font-size:12.5px}
path.a,path.b{fill:none;stroke-linejoin:round;stroke-linecap:round;stroke-width:2}
path.a{stroke:var(--ac)}path.b{stroke:var(--g2)}.pico{fill:var(--ac);stroke:#fff;stroke-width:2}
.guia{stroke:var(--tx);stroke-width:1;stroke-dasharray:3 3}
.leg{display:flex;gap:16px;font-size:12.5px;color:var(--tx2);margin-top:4px}
.leg span::before{content:"";display:inline-block;width:14px;height:3px;margin-right:6px;vertical-align:middle;background:var(--ac)}
.leg span.b::before{background:var(--g2)}
.val{font-size:12.5px;color:var(--tx2);font-variant-numeric:tabular-nums;min-height:21px}
ul{padding-left:18px;max-width:780px}li{margin:.5em 0;color:var(--tx2)}li b{color:var(--tx)}
.fluxo{display:grid;grid-template-columns:repeat(5,1fr);gap:8px;margin-top:16px}
.fluxo div{background:var(--card);border:1px solid var(--bd);border-top:3px solid var(--ac);border-radius:4px;padding:10px 12px;font-size:13px;color:var(--tx2)}
.fluxo b{display:block;color:var(--tx)}
details{margin-top:16px}summary{cursor:pointer;color:var(--ac);font-weight:600}
pre{background:var(--card);border:1px solid var(--bd);border-radius:6px;padding:16px;overflow-x:auto;font-size:12.5px;line-height:1.55}
code{font-size:.9em}
footer{margin:56px 0 40px;border-top:1px solid var(--bd);padding-top:16px;font-size:13px;color:var(--mu)}
@media(max-width:820px){.grid{grid-template-columns:1fr}.kpis{grid-template-columns:1fr 1fr}.kpi:nth-child(3){border-left:0;padding-left:0}.kpi:nth-child(n+3){border-top:1px solid var(--bd)}.fluxo{grid-template-columns:1fr}h1{font-size:28px}.in{padding:0 16px}}
"""

JS = """
const G=__DADOS__;
document.querySelectorAll('figure[data-g]').forEach(f=>{
  const g=G[f.dataset.g],svg=f.querySelector('svg'),guia=svg.querySelector('.guia'),val=f.querySelector('.val');
  const n=g.x.length,passo=(g.larg-g.esq-g.dir)/(n-1);
  const fmt=v=>v===null?'–':v.toLocaleString('pt-BR',{minimumFractionDigits:g.casas,maximumFractionDigits:g.casas});
  const mostra=i=>{const x=g.esq+i*passo;guia.setAttribute('x1',x);guia.setAttribute('x2',x);
    val.textContent=g.x[i]+' · '+g.s.map(s=>(g.s.length>1?s[0]+': ':'')+fmt(s[1][i])).join(' · ')};
  svg.addEventListener('pointermove',e=>{const r=svg.getBoundingClientRect();
    const x=(e.clientX-r.left)*g.larg/r.width;mostra(Math.max(0,Math.min(n-1,Math.round((x-g.esq)/passo))))});
  svg.addEventListener('pointerdown',e=>svg.dispatchEvent(new PointerEvent('pointermove',e)));
  svg.addEventListener('pointerleave',()=>{guia.setAttribute('x1',-9);guia.setAttribute('x2',-9);val.innerHTML='&nbsp;'});
});
"""

cartoes_html = "".join(f'<div class="kpi"><span>{a}</span><b>{b}</b><span>{c}</span></div>' for a, b, c in cartoes)
pagina = f"""<!DOCTYPE html>
<html lang="pt-BR"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Selic, crédito e varejo: Brasil e Goiás</title><style>
@font-face{{font-family:'DM Sans';font-weight:400 600;src:url(data:font/woff2;base64,{fonte('DMSans-latin-variavel.woff2')}) format('woff2')}}
@font-face{{font-family:'Source Serif 4';font-weight:400 600;src:url(data:font/woff2;base64,{fonte('SourceSerif4-latin-variavel.woff2')}) format('woff2')}}
{CSS}</style></head><body>
<header><div class="in">
<p class="meta">Projeto de portfólio · Pedro Henrique Barbosa · dados públicos do BCB e do IBGE, desde jan/2012</p>
<h1>Quando a Selic muda, em quanto tempo isso chega ao crédito e ao varejo?</h1>
<p class="sub">Um pipeline em Python, BigQuery e dbt, com a comparação entre Goiás e o Brasil.</p>
</div></header>
<nav><div class="in"><a href="#resposta">Resposta</a><a href="#defasagens">Defasagens</a><a href="#historico">Histórico</a><a href="#ciclos">Ciclos da Selic</a><a href="#goias">Goiás x Brasil</a><a href="#limites">Limitações</a><a href="#pipeline">Pipeline</a></div></nav>
<main class="in">
<div class="kpis">{cartoes_html}</div>

<section id="resposta"><h2>A resposta curta</h2>
<p class="resposta">{resumo}</p>
<p class="lead">São associações entre variações em 12 meses. Não provam que a Selic causou cada movimento.</p>
{tabela(["O que acompanha a Selic", "Atraso com relação mais forte", "Correlação", "Sem a pandemia", "Força"], respostas)}
</section>

<section id="defasagens"><h2>Quanto tempo leva</h2>
<p class="lead">Cada ponto compara a variação da Selic em 12 meses com a variação do indicador em 12 meses, alguns meses depois (eixo horizontal, de 0 a 24). Quanto mais longe do zero, mais os dois andam juntos; abaixo de zero, em direções opostas. O ponto marca o maior valor.</p>
<div class="grid">{g_lag}</div></section>

<section id="historico"><h2>Desde 2012, em quatro linhas</h2>
<p class="lead">Passe o cursor ou toque em um gráfico para ler o valor do mês.</p>
<div class="grid">{g_tempo}</div></section>

<section id="ciclos"><h2>O que aconteceu 12 meses depois de cada virada</h2>
<p class="lead">Um ciclo junta mudanças seguidas da Selic na mesma direção. As colunas à direita comparam o mês em que o ciclo começou com 12 meses depois.</p>
{tabela(["Ciclo", "Período", "Selic, %", "Juros às famílias (p.p.)", "Inadimplência (p.p.)", "Concessões (%)", "Varejo Brasil (%)", "Varejo Goiás (%)"], tab_ciclos)}
<p class="lead" style="font-size:13px">* Começou antes de 2012, onde os dados começam. Traço: ainda não há 12 meses de dado. Outros fatores, como a pandemia em 2020, pesam em algumas linhas.</p></section>

<section id="goias"><h2>Goiás x Brasil</h2>
<p class="lead">As relações com a Selic em Goiás vão de fracas a moderadas e ficam abaixo das do Brasil no varejo e no desemprego. Com essa amostra, não concluo que o estado reaja de forma diferente. O que os dados mostram são trajetórias distintas, sobretudo no varejo. Nos índices, compare o movimento de cada linha, não a distância entre elas.</p>
<div class="grid">{g_go}</div>
{tabela(["Maior correlação com a Selic", "Brasil", "Goiás"], tab_go)}
<p class="lead" style="font-size:14px">No desemprego, a correlação negativa sem atraso não significa que juro alto reduz o desemprego. Uma explicação plausível, que não testei, é a causalidade inversa: o Banco Central reage ao ritmo da economia.</p></section>

<section id="limites"><h2>Limitações</h2><ul>
<li><b>Associação não é causa.</b> Não há controle de renda, câmbio, política fiscal ou crédito direcionado.</li>
<li><b>Sem teste de significância.</b> As janelas de 12 meses se sobrepõem, as observações não são independentes e o período contém poucos ciclos completos.</li>
<li><b>Muitas defasagens testadas.</b> Escolher o maior valor entre 25 favorece um resultado mais alto do que o real.</li>
<li><b>Crédito só em nível nacional.</b> Não encontrei série de crédito total a pessoas físicas por estado no catálogo do BCB.</li>
<li><b>Desemprego é trimestral</b> e foi comparado com a Selic do primeiro mês do trimestre.</li>
<li><b>Dados são revisados.</b> O BCB e o IBGE podem alterar valores já publicados.</li></ul></section>

<section id="pipeline"><h2>Como foi feito</h2>
<div class="fluxo"><div><b>APIs</b>BCB (SGS) e IBGE, lidas em Python com repetição em caso de erro</div>
<div><b>bruto</b>Carga no BigQuery com tipos declarados</div><div><b>staging</b>Padronização e corte de datas futuras</div>
<div><b>intermediate</b>Meses alinhados, juro real, valores sem inflação</div><div><b>marts</b>Defasagens, ciclos e comparativo</div></div>
<ul>
<li><b>Testes no dbt:</b> nulos, duplicidade, meses sem lacuna, datas futuras e o IPCA de 12 meses calculado contra o publicado pelo IBGE.</li>
<li><b>Conferência cruzada:</b> as correlações foram recalculadas em pandas, a partir do arquivo bruto, e bateram com o SQL.</li>
<li><b>Uma armadilha real:</b> a meta Selic (série 432) é publicada com datas futuras, até a próxima reunião do Copom.</li></ul>
<details><summary>Ver o SQL das defasagens</summary><pre><code>{sql_defasagem}</code></pre></details>
<p style="margin-top:22px"><b>Uso de IA:</b> desenvolvi o projeto em parceria com o Claude, da Anthropic. Defini o tema e o escopo e aprovei a pergunta e as decisões de método. O código foi gerado com a IA a partir dos meus pedidos.</p></section>

<footer>Fontes: Banco Central do Brasil (SGS) e IBGE (IPCA, PMC e PNAD Contínua). Último dado de crédito: {mes(u_juros.mes)}. Tipografia DM Sans e Source Serif 4 (licença OFL).</footer>
</main>
<script>{JS.replace('__DADOS__', json.dumps(_graficos, ensure_ascii=False, separators=(',', ':')))}</script>
</body></html>"""

(RAIZ / "docs").mkdir(exist_ok=True)
(RAIZ / "docs" / "index.html").write_text(pagina, encoding="utf-8")
print("docs/index.html:", round(len(pagina) / 1024), "KB,", len(_graficos), "gráficos")
