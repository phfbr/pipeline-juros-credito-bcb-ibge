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


def linhas(series, rotulos_x, titulo, casas=1, ticks_x=None, destaque=None, zero=False, faixa=None, fim=False):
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
    if faixa:
        i0, i1 = faixa
        partes.append(f'<rect class="faixa" x="{x(i0):.1f}" y="{topo}" width="{x(i1) - x(i0):.1f}" height="{alt - topo - base}"/>')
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

    if fim:
        for _, valores, classe in reversed(series):
            i = max(i for i, v in enumerate(valores) if not pd.isna(v))
            partes.append(f'<circle class="fim {classe}" cx="{x(i):.1f}" cy="{y(valores[i]):.1f}" r="3.5"/>')

    dados = {"x": rotulos_x, "esq": esq, "dir": dir_, "larg": larg, "casas": casas,
             "s": [[nome, [None if pd.isna(v) else round(float(v), 4) for v in vs], classe]
                   for nome, vs, classe in series]}
    _graficos.append(dados)
    legenda = ""
    if len(series) > 1:
        legenda = '<div class="leg">' + "".join(f'<span class="{c}">{nome}</span>' for nome, _, c in series) + "</div>"
    return (f'<figure data-g="{len(_graficos) - 1}"><figcaption>{titulo}</figcaption>{legenda}'
            f'<svg viewBox="0 0 {larg} {alt}" tabindex="0" role="img" aria-label="{html.escape(titulo)}">{"".join(partes)}'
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
def estavel(indicador):
    """Mesma direção e pelo menos moderada (|r| >= 0,3) nas duas metades do período."""
    r1, r2 = pico("Brasil", indicador, "ate_2019")[1], pico("Brasil", indicador, "desde_2020")[1]
    return r1 * r2 > 0 and min(abs(r1), abs(r2)) >= 0.3


def barra(r):
    """Barra a partir do zero: para a direita se positiva, para a esquerda se negativa."""
    largura = abs(r) * 50
    esquerda = 50 if r >= 0 else 50 - largura
    return f'<span class="barra"><i style="left:{esquerda:.1f}%;width:{largura:.1f}%"></i></span>'


ORDEM = ["juros_pf", "inadimplencia_pf", "concessoes_reais", "varejo", "atividade", "desocupacao"]
linhas_resposta = ""
for ind_ in ORDEM:
    ok = estavel(ind_)
    k, _ = pico("Brasil", ind_)
    metades = ""
    for amostra, rotulo in [("ate_2019", "2012–2019"), ("desde_2020", "2020–2026")]:
        kk, rr = pico("Brasil", ind_, amostra)
        metades += (f'<div class="metade"><span class="rot">{rotulo}</span>{barra(rr)}'
                    f'<span class="v">{num(rr, 2, True)} <small>em {kk} m</small></span></div>')
    atraso = f'<b>{k}</b> {"mês" if k == 1 else "meses"}' if ok else '<span class="sem">sem atraso confiável</span>'
    linhas_resposta += (f'<li class="{"ok" if ok else "nao"}"><div class="nome">{NOMES[ind_]}'
                        f'<em>{"Mesma direção nos dois períodos" if ok else "Muda entre os períodos"}</em></div>'
                        f'<div class="atraso">{atraso}</div><div class="metades">{metades}</div></li>')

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
ind["concessoes_bi"] = ind.concessoes_pf_real / 1000


def pandemia(d):
    dentro = [i for i, x in enumerate(d) if pd.Timestamp("2020-03-01") <= x <= pd.Timestamp("2021-12-01")]
    return (dentro[0], dentro[-1])

g_tempo = "".join(
    linhas([(t, ind[c].tolist(), "a")], [mes(d) for d in datas], t, casas=casas, ticks_x=ticks_anos(datas),
           faixa=pandemia(datas), fim=True)
    for c, t, casas in [("selic_media", "Meta Selic, % ao ano", 2),
                        ("juros_pf", "Juros do crédito livre às famílias, % ao ano", 1),
                        ("inadimplencia_pf", "Inadimplência das famílias, %", 2),
                        ("concessoes_bi", f"Concessões às famílias por mês, R$ bilhões (preços de {mes(u_juros.mes)})", 0)])

g_go = ""
for ind_, titulo in [("varejo", "Varejo: volume, índice 2022 = 100"), ("atividade", "Atividade: IBC-Br e IBCR-GO"),
                     ("desocupacao", "Desemprego, % (trimestral)")]:
    f = comp[comp.indicador == ind_].sort_values("mes")
    d = list(f.mes)
    rot = [f"{(x.month - 1) // 3 + 1}º tri/{x.year}" for x in d] if ind_ == "desocupacao" else [mes(x) for x in d]
    g_go += linhas([("Goiás", f.valor_go.tolist(), "a"), ("Brasil", f.valor_br.tolist(), "b")],
                   rot, titulo, ticks_x=ticks_anos(d), faixa=pandemia(d), fim=True)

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
        f"<b>{c.direcao.capitalize()}{nota}</b><br><small>{mes(c.inicio)} a {mes(c.ultima_mudanca)}</small>",
        f"{num(c.taxa_inicial, 2)} → {num(c.taxa_final, 2)}",
        num(c.juros_pf_12m - c.juros_pf_inicio, 1, True), num(c.inadimplencia_12m - c.inadimplencia_inicio, 2, True),
        num(c.concessoes_reais_var_12m, 1, True), num(c.varejo_br_var_12m, 1, True), num(c.varejo_go_var_12m, 1, True)])

kj, rj = pico("Brasil", "juros_pf")
ki, ri = pico("Brasil", "inadimplencia_pf")
kc, rc = pico("Brasil", "concessoes_reais")
titulo_resposta = f"Nos juros, em cerca de {kj} meses. No varejo, os dados não sustentam um prazo."
resumo = (f"O juro do crédito às famílias acompanha a Selic de perto (correlação {num(rj, 2)}) e isso se repete "
          f"antes e depois de 2020. Inadimplência ({ki} meses) e novas concessões ({kc} meses) mantêm a direção, "
          "mas mudam de força e de prazo. Varejo, atividade e desemprego mudam de um período para o outro.")
assert estavel("juros_pf") and estavel("inadimplencia_pf") and estavel("concessoes_reais")
assert not any(estavel(i) for i in ["varejo", "atividade", "desocupacao"]), "O texto de resumo precisa ser revisto"

# ------------------------------------------------------------------ HTML
fonte = lambda n: base64.b64encode((RAIZ / "assets" / "fontes" / n).read_bytes()).decode()
sql_defasagem = html.escape((RAIZ / "dbt" / "models" / "marts" / "fct_defasagens.sql").read_text(encoding="utf-8"))

CSS = """
:root{--bg:#f6f5f0;--card:#fff;--bd:#d9d6cc;--tx:#172021;--tx2:#475153;--mu:#646c6e;--ac:#0d6561;--ac-bg:#e4efec;--g2:#8d9293;--grade:#e9e6dd;--faixa:#efece3;color-scheme:light}
:root[data-tema=escuro]{--bg:#121617;--card:#191f20;--bd:#313a3b;--tx:#e8e6df;--tx2:#bcc1c0;--mu:#949c9d;--ac:#4fb3ab;--ac-bg:#1d3331;--g2:#737b7d;--grade:#272f30;--faixa:#232a2b;color-scheme:dark}
.tema{margin-left:auto;flex:none;align-self:center;font:500 13px 'DM Sans',system-ui,sans-serif;color:var(--tx2);background:var(--card);border:1px solid var(--bd);border-radius:6px;padding:4px 12px;cursor:pointer}
.tema:hover{color:var(--tx);border-color:var(--ac)}.tema:focus-visible{outline:2px solid var(--ac);outline-offset:2px}
@media print{.tema{display:none}}
*{box-sizing:border-box}html{scroll-behavior:smooth}
body{margin:0;background:var(--bg);color:var(--tx);font:16px/1.65 'DM Sans',system-ui,sans-serif}
a:focus-visible,summary:focus-visible,svg:focus-visible{outline:2px solid var(--ac);outline-offset:3px}
.in{max-width:1160px;margin:0 auto;padding:0 32px}
header{background:var(--card);border-bottom:1px solid var(--bd)}
.meta{font-size:13px;color:var(--mu);margin:0;padding:18px 0;border-bottom:1px solid var(--grade);display:flex;justify-content:space-between;gap:16px;flex-wrap:wrap}
.abre{padding:56px 0 48px}
.pergunta{font-size:17px;color:var(--ac);font-weight:600;margin:0 0 16px}
h1{font:600 50px/1.1 'Source Serif 4',Georgia,serif;margin:0 0 24px;max-width:880px;letter-spacing:-.018em;text-wrap:balance}
.abre p.sub{font-size:19px;line-height:1.6;color:var(--tx2);max-width:760px;margin:0}
nav{position:sticky;top:0;background:var(--bg);border-bottom:1px solid var(--bd);z-index:2}
nav .in{display:flex;gap:16px}nav .links{display:flex;gap:28px;overflow-x:auto;white-space:nowrap;min-width:0}
nav a{color:var(--tx2);text-decoration:none;font-size:14px;padding:13px 0;border-bottom:2px solid transparent}
nav a:hover{color:var(--tx);border-bottom-color:var(--ac)}
.kpis{display:grid;grid-template-columns:repeat(4,1fr);gap:32px;padding-top:40px}
.kpi{border-top:2px solid var(--tx);padding-top:12px}
.kpi span{display:block;font-size:13px;color:var(--mu);line-height:1.45}
.kpi span:first-child{color:var(--tx);font-weight:600;font-size:14px}
.kpi b{display:block;font:600 40px/1.1 'Source Serif 4',serif;margin:8px 0 4px;font-variant-numeric:lining-nums tabular-nums}
section{display:grid;grid-template-columns:264px minmax(0,1fr);gap:48px;padding-top:80px;scroll-margin-top:0}
.lado h2{font:600 27px/1.2 'Source Serif 4',Georgia,serif;margin:0 0 12px}
.lado p{font-size:14.5px;line-height:1.6;color:var(--tx2);margin:0 0 12px}
ol.resp{list-style:none;margin:0;padding:0;background:var(--card);border:1px solid var(--bd);border-radius:8px}
ol.resp li{display:grid;grid-template-columns:minmax(0,1fr) 116px 290px;gap:20px;align-items:center;padding:18px 22px;border-bottom:1px solid var(--grade)}
ol.resp li:last-child{border-bottom:0}
.nome{font-weight:600;font-size:15px;line-height:1.35}
.nome em{display:block;width:fit-content;margin-top:8px;font-style:normal;font-weight:400;font-size:12px;padding:1px 8px;border-radius:4px;border:1px solid var(--bd);color:var(--mu)}
.ok .nome em{background:var(--ac-bg);border-color:var(--ac-bg);color:var(--ac)}
.atraso{font-size:13px;color:var(--mu)}
.atraso b{font:600 32px/1 'Source Serif 4',serif;color:var(--tx);margin-right:2px}
.atraso .sem{display:block;line-height:1.35}
.metade{display:grid;grid-template-columns:74px 1fr 96px;gap:10px;align-items:center;font-size:12.5px;line-height:1.9}
.rot{color:var(--mu);white-space:nowrap}.v{font-variant-numeric:tabular-nums;text-align:right;white-space:nowrap}.v small{color:var(--mu)}
.barra{position:relative;height:8px;background:var(--grade);border-radius:2px}
.barra::after{content:"";position:absolute;left:50%;top:-3px;bottom:-3px;width:1px;background:var(--tx2)}
.barra i{position:absolute;top:0;bottom:0;background:var(--g2)}.ok .barra i{background:var(--ac)}
.nota{font-size:13px;color:var(--mu);margin:12px 0 0}
.tw{overflow-x:auto;background:var(--card);border:1px solid var(--bd);border-radius:8px}
.tw+.tw,.grid+.tw{margin-top:16px}
table{border-collapse:collapse;width:100%;font-size:14px}
th,td{text-align:right;padding:11px 12px;border-bottom:1px solid var(--grade);font-variant-numeric:tabular-nums;vertical-align:top}
th:first-child,td:first-child{text-align:left}td small{color:var(--mu);white-space:nowrap}td:nth-child(2){white-space:nowrap}
th{font-size:12.5px;color:var(--mu);font-weight:600;vertical-align:bottom}tbody tr:last-child td{border-bottom:0}
.grid{display:grid;grid-template-columns:1fr 1fr;gap:16px}
figure{margin:0;background:var(--card);border:1px solid var(--bd);border-radius:8px;padding:16px 16px 8px;min-width:0}
figcaption{font-weight:600;font-size:14px;line-height:1.4}
svg{width:100%;height:auto;display:block;margin-top:8px;touch-action:pan-y}
.grade{stroke:var(--grade)}.zero{stroke:var(--tx2)}.eixo{fill:var(--mu);font-size:12.5px}.faixa{fill:var(--faixa)}
path.a,path.b{fill:none;stroke-linejoin:round;stroke-linecap:round;stroke-width:2}
path.a{stroke:var(--ac)}path.b{stroke:var(--g2);stroke-width:1.6}.pico{fill:var(--ac);stroke:var(--card);stroke-width:2}
.fim.a{fill:var(--ac)}.fim.b{fill:var(--g2)}
.guia{stroke:var(--tx);stroke-width:1;stroke-dasharray:3 3}
.leg{display:flex;gap:16px;font-size:12.5px;color:var(--tx2);margin-top:4px}
.leg span::before{content:"";display:inline-block;width:14px;height:3px;margin-right:6px;vertical-align:middle;background:var(--ac)}
.leg span.b::before{background:var(--g2)}
.val{font-size:12.5px;color:var(--tx2);font-variant-numeric:tabular-nums;min-height:21px}
ul.pts{list-style:none;margin:0;padding:0;border-top:1px solid var(--bd)}
ul.pts li{padding:14px 0;border-bottom:1px solid var(--bd);color:var(--tx2)}ul.pts b{color:var(--tx)}
ol.fluxo{list-style:none;counter-reset:e;margin:0 0 24px;padding:0}
ol.fluxo li{counter-increment:e;display:grid;grid-template-columns:32px 120px 1fr;gap:12px;padding:12px 0;border-bottom:1px solid var(--bd);color:var(--tx2)}
ol.fluxo li:first-child{border-top:1px solid var(--bd)}
ol.fluxo li::before{content:counter(e);font:600 18px 'Source Serif 4',serif;color:var(--ac)}ol.fluxo b{color:var(--tx)}
details{margin:20px 0}summary{cursor:pointer;color:var(--ac);font-weight:600}
pre{background:var(--card);border:1px solid var(--bd);border-radius:8px;padding:16px;overflow-x:auto;font-size:12.5px;line-height:1.55}
footer{margin:80px 0 0;background:var(--card);border-top:1px solid var(--bd);font-size:13px;color:var(--mu)}
footer .in{padding-top:24px;padding-bottom:32px}
@media(max-width:1000px){section{grid-template-columns:minmax(0,1fr);gap:20px;padding-top:56px}.lado{max-width:680px}.kpis{grid-template-columns:1fr 1fr;gap:24px}}
@media(max-width:760px){.in{padding:0 18px}h1{font-size:31px}.abre{padding:32px 0}.abre p.sub{font-size:17px}.grid{grid-template-columns:minmax(0,1fr)}
ol.resp li{grid-template-columns:1fr auto;gap:12px;padding:16px}.metades{grid-column:1/-1}.atraso{text-align:right;max-width:110px}
ol.fluxo li{grid-template-columns:24px 1fr}ol.fluxo li span{grid-column:2}.kpi b{font-size:32px}nav .links{gap:20px}}
@media(prefers-reduced-motion:reduce){html{scroll-behavior:auto}}
"""

JS = """
const G=__DADOS__;
const raiz=document.documentElement,botao=document.getElementById('tema');
const rotulo=()=>botao.textContent=raiz.dataset.tema==='escuro'?'Modo claro':'Modo escuro';
botao.addEventListener('click',()=>{raiz.dataset.tema=raiz.dataset.tema==='escuro'?'claro':'escuro';
  try{localStorage.setItem('tema',raiz.dataset.tema)}catch(e){}rotulo()});
rotulo();
document.querySelectorAll('figure[data-g]').forEach(f=>{
  const g=G[f.dataset.g],svg=f.querySelector('svg'),guia=svg.querySelector('.guia'),val=f.querySelector('.val');
  const n=g.x.length,passo=(g.larg-g.esq-g.dir)/(n-1);
  const fmt=v=>v===null?'–':v.toLocaleString('pt-BR',{minimumFractionDigits:g.casas,maximumFractionDigits:g.casas});
  const mostra=i=>{const x=g.esq+i*passo;guia.setAttribute('x1',x);guia.setAttribute('x2',x);
    val.textContent=g.x[i]+' · '+g.s.map(s=>(g.s.length>1?s[0]+': ':'')+fmt(s[1][i])).join(' · ')};
  svg.addEventListener('pointermove',e=>{const r=svg.getBoundingClientRect();
    const x=(e.clientX-r.left)*g.larg/r.width;mostra(Math.max(0,Math.min(n-1,Math.round((x-g.esq)/passo))))});
  svg.addEventListener('pointerdown',e=>svg.dispatchEvent(new PointerEvent('pointermove',e)));
  let atual=n-1;svg.addEventListener('keydown',e=>{if(e.key!=='ArrowLeft'&&e.key!=='ArrowRight')return;
    e.preventDefault();atual=Math.max(0,Math.min(n-1,atual+(e.key==='ArrowLeft'?-1:1)));mostra(atual)});
  svg.addEventListener('pointerleave',()=>{guia.setAttribute('x1',-9);guia.setAttribute('x2',-9);val.innerHTML='&nbsp;'});
});
"""

cartoes_html = "".join(f'<div class="kpi"><span>{a}</span><b>{b}</b><span>{c}</span></div>' for a, b, c in cartoes)
pagina = f"""<!DOCTYPE html>
<html lang="pt-BR"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Selic, crédito e varejo: Brasil e Goiás</title>
<script>(function(){{var t;try{{t=localStorage.getItem('tema')}}catch(e){{}}if(!t)t=matchMedia('(prefers-color-scheme: dark)').matches?'escuro':'claro';document.documentElement.dataset.tema=t}})()</script><style>
@font-face{{font-family:'DM Sans';font-weight:400 600;src:url(data:font/woff2;base64,{fonte('DMSans-latin-variavel.woff2')}) format('woff2')}}
@font-face{{font-family:'Source Serif 4';font-weight:400 600;src:url(data:font/woff2;base64,{fonte('SourceSerif4-latin-variavel.woff2')}) format('woff2')}}
{CSS}</style></head><body>
<header><div class="in">
<p class="meta"><span>Projeto de portfólio · Pedro Henrique Barbosa</span><span>Dados públicos do BCB e do IBGE · jan/2012 a {mes(u_real.mes)}</span></p>
<div class="abre">
<p class="pergunta">Quando a Selic muda, em quanto tempo isso chega ao crédito e ao varejo?</p>
<h1>{titulo_resposta}</h1>
<p class="sub">{resumo}</p>
</div></div></header>
<nav aria-label="Seções"><div class="in"><div class="links"><a href="#resposta">Resposta</a><a href="#defasagens">Defasagens</a><a href="#historico">Histórico</a><a href="#ciclos">Ciclos da Selic</a><a href="#goias">Goiás x Brasil</a><a href="#limites">Limitações</a><a href="#pipeline">Pipeline</a></div><button type="button" class="tema" id="tema">Modo escuro</button></div></nav>
<main class="in">
<div class="kpis">{cartoes_html}</div>

<section id="resposta"><div class="lado"><h2>O que se sustenta</h2>
<p>Para cada indicador, a maior correlação com a Selic em cada metade do período, testando atrasos de 0 a 24 meses.</p>
<p>Barra para a direita: sobem juntos. Para a esquerda: andam em direções opostas.</p>
<p>O número grande é o atraso no período todo, só quando a relação mantém a direção.</p></div>
<div><ol class="resp">{linhas_resposta}</ol>
<p class="nota">Correlação entre variações em 12 meses. É associação, não causa. Dados do Brasil.</p></div></section>

<section id="defasagens"><div class="lado"><h2>Quanto tempo leva</h2>
<p>Cada ponto da curva compara a variação da Selic com a do indicador alguns meses depois, de 0 a 24.</p>
<p>O ponto marca onde a relação é mais forte no período todo. A linha cinza retira mar/2020 a dez/2021.</p></div>
<div class="grid">{g_lag}</div></section>

<section id="historico"><div class="lado"><h2>Desde 2012</h2>
<p>A faixa mais escura marca a pandemia (mar/2020 a dez/2021).</p>
<p>Passe o cursor, toque ou use as setas do teclado para ler o valor de um mês.</p></div>
<div class="grid">{g_tempo}</div></section>

<section id="ciclos"><div class="lado"><h2>Doze meses depois de cada virada</h2>
<p>Um ciclo junta mudanças seguidas da Selic na mesma direção. As colunas comparam o mês de início com 12 meses depois.</p></div>
<div>{tabela(["Ciclo", "Selic, %", "Juros às famílias, p.p.", "Inadimplência, p.p.", "Concessões, %", "Varejo BR, %", "Varejo GO, %"], tab_ciclos)}
<p class="nota">* Começou antes de 2012, onde os dados começam. Traço: ainda não há 12 meses de dado. Outros fatores, como a pandemia, pesam em algumas linhas.</p></div></section>

<section id="goias"><div class="lado"><h2>Goiás x Brasil</h2>
<p>A relação com a Selic é fraca ou instável nos dois. Não concluo que Goiás reaja de forma diferente.</p>
<p>O que muda é a trajetória, sobretudo no varejo. Nos índices, compare o movimento de cada linha, não a distância entre elas.</p></div>
<div><div class="grid">{g_go}</div>
{tabela(["Maior correlação, período todo", "Brasil", "Goiás"], tab_go)}
<p class="nota">A correlação negativa do desemprego no período todo não significa que juro alto o reduz: ela é positiva até 2019 e negativa depois.</p></div></section>

<section id="limites"><div class="lado"><h2>Limitações</h2><p>O que este trabalho não permite afirmar.</p></div>
<ul class="pts">
<li><b>Associação não é causa.</b> Não há controle de renda, câmbio, política fiscal ou crédito direcionado.</li>
<li><b>Sem teste de significância.</b> As janelas de 12 meses se sobrepõem, as observações não são independentes e há poucos ciclos completos.</li>
<li><b>Muitas defasagens testadas.</b> Escolher o maior valor entre 25 favorece um resultado mais alto do que o real.</li>
<li><b>Cada metade tem poucos dados</b>, e no desemprego, trimestral, pouco mais de 20 pontos.</li>
<li><b>Crédito só em nível nacional.</b> Não encontrei série de crédito total a pessoas físicas por estado no catálogo do BCB.</li>
<li><b>Dados são revisados.</b> O BCB e o IBGE podem alterar valores já publicados.</li></ul></section>

<section id="pipeline"><div class="lado"><h2>Como foi feito</h2><p>Python para buscar e carregar, SQL no dbt para transformar e testar.</p></div>
<div><ol class="fluxo">
<li><b>APIs</b><span>BCB (SGS) e IBGE, lidas em Python com repetição em caso de erro.</span></li>
<li><b>bruto</b><span>Carga no BigQuery com tipos declarados.</span></li>
<li><b>staging</b><span>Padronização e corte de datas futuras (a meta Selic é publicada adiante).</span></li>
<li><b>intermediate</b><span>Meses alinhados, juro real e valores sem inflação.</span></li>
<li><b>marts</b><span>Defasagens, ciclos da Selic e comparativo Goiás x Brasil.</span></li></ol>
<p><b>Conferências:</b> testes no dbt (nulos, duplicidade, lacunas, datas futuras e IPCA de 12 meses contra o publicado pelo IBGE) e correlações recalculadas em pandas a partir do arquivo bruto.</p>
<details><summary>Ver o SQL das defasagens</summary><pre><code>{sql_defasagem}</code></pre></details>
<p><b>Uso de IA:</b> desenvolvi o projeto em parceria com o Claude, da Anthropic. Defini o tema e o escopo e aprovei a pergunta e as decisões de método. O código foi gerado com a IA a partir dos meus pedidos.</p></div></section>
</main>
<footer><div class="in">Fontes: Banco Central do Brasil (SGS) e IBGE (IPCA, PMC e PNAD Contínua). Último dado de crédito: {mes(u_juros.mes)}. Tipografia DM Sans e Source Serif 4 (licença OFL).</div></footer>
<script>{JS.replace('__DADOS__', json.dumps(_graficos, ensure_ascii=False, separators=(',', ':')))}</script>
</body></html>"""

(RAIZ / "docs").mkdir(exist_ok=True)
(RAIZ / "docs" / "index.html").write_text(pagina, encoding="utf-8")
print("docs/index.html:", round(len(pagina) / 1024), "KB,", len(_graficos), "gráficos")
