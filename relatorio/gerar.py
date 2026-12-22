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


ORDEM = ["juros_pf", "inadimplencia_pf", "concessoes_reais", "varejo", "atividade", "desocupacao"]


def celula(indicador, amostra):
    k, r = pico("Brasil", indicador, amostra)
    return f"{num(r, 2, True)} <small>({k} {'mês' if k == 1 else 'meses'})</small>"


tab_resposta = tabela(
    ["Indicador", "2012 a 2019", "2020 a 2026", "Período todo", "Mesma direção?"],
    [[NOMES[i], celula(i, "ate_2019"), celula(i, "desde_2020"), celula(i, "tudo"),
      "sim" if estavel(i) else "não"] for i in ORDEM])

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
assert estavel("juros_pf") and estavel("inadimplencia_pf") and estavel("concessoes_reais")
assert not any(estavel(i) for i in ["varejo", "atividade", "desocupacao"]), "O texto de resumo precisa ser revisto"

# ------------------------------------------------------------------ HTML
fonte = lambda n: base64.b64encode((RAIZ / "assets" / "fontes" / n).read_bytes()).decode()
sql_defasagem = html.escape((RAIZ / "dbt" / "models" / "marts" / "fct_defasagens.sql").read_text(encoding="utf-8"))

CSS = """
:root{--bg:#fdfcf9;--bd:#d6d3ca;--tx:#1f2324;--tx2:#44494b;--mu:#6a7072;--ac:#0d6561;--g2:#8d9293;--grade:#e8e5dd;--faixa:#f0ede4;color-scheme:light}
:root[data-tema=escuro]{--bg:#151819;--bd:#353b3d;--tx:#e6e4de;--tx2:#c2c5c4;--mu:#939a9b;--ac:#5cb8b0;--g2:#737b7d;--grade:#282d2f;--faixa:#202526;color-scheme:dark}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--tx);font:17px/1.65 'DM Sans',system-ui,sans-serif}
a{color:var(--ac)}a:focus-visible,summary:focus-visible,svg:focus-visible,button:focus-visible{outline:2px solid var(--ac);outline-offset:3px}
.in{max-width:820px;margin:0 auto;padding:0 24px}
.topo{display:flex;justify-content:space-between;align-items:center;gap:16px;padding-top:20px;font-size:14px;color:var(--mu)}
.tema{flex:none;font:14px 'DM Sans',system-ui,sans-serif;color:var(--tx2);background:none;border:1px solid var(--bd);border-radius:4px;padding:4px 10px;cursor:pointer}
h1{font:600 36px/1.2 'Source Serif 4',Georgia,serif;margin:48px 0 8px;text-wrap:balance}
.data{font-size:14px;color:var(--mu);margin:0 0 28px}
h2{font:600 24px/1.3 'Source Serif 4',Georgia,serif;margin:56px 0 12px}
p{margin:0 0 16px}
.sumario{font-size:15px;border-top:1px solid var(--bd);border-bottom:1px solid var(--bd);padding:10px 0;margin:28px 0 0}
.sumario a{margin-right:16px;display:inline-block}
.tw{overflow-x:auto;margin:20px 0 8px}
table{border-collapse:collapse;width:100%;font-size:14.5px}
th,td{text-align:right;padding:8px 0 8px 14px;border-bottom:1px solid var(--grade);font-variant-numeric:tabular-nums;vertical-align:top}
th:first-child,td:first-child{text-align:left;padding-left:0}
th{font-weight:600;font-size:13px;color:var(--tx2);border-bottom:1px solid var(--tx);vertical-align:bottom}
td small{color:var(--mu);white-space:nowrap}
.nota{font-size:14px;color:var(--mu)}
.grid{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1fr);gap:28px 32px;margin:24px 0 8px}
figure{margin:0;min-width:0}figcaption{font-weight:600;font-size:14px;line-height:1.4}
svg{width:100%;height:auto;display:block;margin-top:6px;touch-action:pan-y}
.grade{stroke:var(--grade)}.zero{stroke:var(--tx2)}.eixo{fill:var(--mu);font-size:13px}.faixa{fill:var(--faixa)}
path.a,path.b{fill:none;stroke-linejoin:round;stroke-width:1.8}
path.a{stroke:var(--ac)}path.b{stroke:var(--g2);stroke-width:1.4}.pico,.fim.a{fill:var(--ac)}.fim.b{fill:var(--g2)}
.guia{stroke:var(--tx);stroke-width:1;stroke-dasharray:3 3}
.leg{display:flex;gap:16px;font-size:13px;color:var(--tx2)}
.leg span::before{content:"";display:inline-block;width:14px;height:2px;margin-right:6px;vertical-align:middle;background:var(--ac)}
.leg span.b::before{background:var(--g2)}
.val{font-size:13px;color:var(--tx2);min-height:21px;font-variant-numeric:tabular-nums}
li{margin:0 0 8px}ul{padding-left:20px}
summary{cursor:pointer;color:var(--ac)}
pre{border:1px solid var(--bd);padding:14px;overflow-x:auto;font-size:12.5px;line-height:1.55}
footer{margin:56px 0 40px;border-top:1px solid var(--bd);padding-top:14px;font-size:14px;color:var(--mu)}
@media(max-width:700px){body{font-size:16px}.grid{grid-template-columns:minmax(0,1fr)}h1{font-size:28px;margin-top:32px}.in{padding:0 18px}}
@media print{.tema{display:none}}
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
<main class="in">
<div class="topo"><span>Pedro Henrique Barbosa</span><button type="button" class="tema" id="tema">Modo escuro</button></div>
<h1>Quanto tempo a Selic leva para chegar ao crédito e ao varejo?</h1>
<p class="data">Dados do Banco Central e do IBGE, de janeiro de 2012 a {mes(u_real.mes)}</p>

<p>A pergunta que guiou este projeto é simples: quando a taxa básica muda, em quanto tempo isso aparece no crédito das famílias e nas vendas do comércio? Também quis saber se Goiás, onde moro, se comporta como o resto do país.</p>
<p>No juro do crédito a resposta é clara. Ele acompanha a Selic com uns {kj} meses de diferença (correlação de {num(rj, 2)}), tanto antes quanto depois de 2020. Inadimplência e novas concessões seguem na mesma direção nos dois períodos, só que com força e prazo diferentes. Já para o varejo, a atividade e o desemprego, o resultado muda de um período para o outro, e por isso não dou um prazo.</p>
<p>Hoje a Selic está em {cartoes[0][1]} ao ano e o juro real em {cartoes[1][1]}. O juro médio do crédito livre às famílias é de {cartoes[2][1]} ao ano, e a inadimplência, de {cartoes[3][1]} em {mes(u_inad.mes)}{", o maior valor desde 2012" if recorde else ""}.</p>
<p class="sumario"><a href="#resposta">Resultados</a><a href="#defasagens">Defasagens</a><a href="#historico">Histórico</a><a href="#ciclos">Ciclos</a><a href="#goias">Goiás</a><a href="#limites">Limitações</a><a href="#pipeline">Como foi feito</a></p>

<h2 id="resposta">Resultados</h2>
<p>A tabela mostra a correlação entre a variação da Selic em 12 meses e a variação de cada indicador, no atraso em que ela é mais forte. Os atrasos testados vão de 0 a 24 meses. Valor positivo quer dizer que os dois sobem juntos; negativo, que andam em sentidos opostos.</p>
{tab_resposta}
<p class="nota">Dados do Brasil. “Mesma direção” exige o mesmo sinal e pelo menos 0,30 nos dois períodos. Correlação não mostra causa.</p>

<h2 id="defasagens">Defasagens</h2>
<p>Aqui está a curva inteira, atraso por atraso. A linha cinza repete a conta sem os meses de março de 2020 a dezembro de 2021.</p>
<div class="grid">{g_lag}</div>

<h2 id="historico">O que aconteceu desde 2012</h2>
<p>A área sombreada é o período da pandemia. Dá para ler o valor de cada mês passando o mouse, tocando no gráfico ou usando as setas do teclado.</p>
<div class="grid">{g_tempo}</div>

<h2 id="ciclos">Um ano depois de cada virada</h2>
<p>Cada ciclo reúne as mudanças seguidas da Selic na mesma direção. A tabela compara o mês em que cada ciclo começou com o mesmo mês do ano seguinte.</p>
{tabela(["Ciclo", "Selic, %", "Juros às famílias, p.p.", "Inadimplência, p.p.", "Concessões, %", "Varejo BR, %", "Varejo GO, %"], tab_ciclos)}
<p class="nota">* Este ciclo começou antes de 2012. O traço indica que ainda não passaram 12 meses. Os números de 2020 e 2021 também carregam o efeito da pandemia.</p>

<h2 id="goias">Goiás e Brasil</h2>
<p>A relação com a Selic é fraca ou instável nos dois. O que chama atenção é o caminho do varejo goiano, que partiu de um nível bem mais alto e caiu muito entre 2014 e 2017. Nos índices, vale comparar o movimento das linhas e não a distância entre elas.</p>
<div class="grid">{g_go}</div>
{tabela(["Maior correlação no período todo", "Brasil", "Goiás"], tab_go)}
<p class="nota">No desemprego o número do período todo engana: a correlação é positiva até 2019 e negativa depois.</p>

<h2 id="limites">Limitações</h2>
<ul>
<li>O cálculo não controla renda, câmbio, política fiscal nem crédito direcionado, então não dá para falar em causa.</li>
<li>Não há teste de significância. As janelas de 12 meses se sobrepõem e há poucos ciclos completos.</li>
<li>Escolher o maior valor entre 25 atrasos tende a exagerar a relação.</li>
<li>Cada metade do período tem poucos dados, principalmente no desemprego, que é trimestral.</li>
<li>O crédito entra só no total do país: não achei no catálogo do Banco Central o total a pessoas físicas por estado.</li>
<li>O Banco Central e o IBGE revisam números já publicados.</li></ul>

<h2 id="pipeline">Como foi feito</h2>
<p>Um script em Python busca as séries nas APIs e carrega tudo no BigQuery sem alterar nada. As transformações são em SQL com dbt, em três etapas: limpeza, cálculo dos indicadores mensais (juro real e valores sem inflação) e as tabelas finais que alimentam esta página.</p>
<p>Para conferir, o dbt testa duplicidade, meses faltando, datas futuras e compara o IPCA de 12 meses calculado aqui com o do IBGE. As correlações também foram refeitas em pandas, a partir do arquivo original. Um detalhe: a meta Selic é publicada com datas futuras, até a próxima reunião do Copom, e precisa ser filtrada.</p>
<details><summary>Ver o SQL das defasagens</summary><pre><code>{sql_defasagem}</code></pre></details>
<p class="nota">Projeto desenvolvido em parceria com o Claude, da Anthropic. Defini o tema e o escopo e aprovei a pergunta e as decisões de método; o código foi gerado com a IA.</p>

<footer><a href="https://github.com/phfbr/pipeline-juros-credito-bcb-ibge">Código no GitHub</a> · <a href="dbt.html">Documentação e linhagem dos modelos (dbt)</a><br>Fontes: Banco Central do Brasil (SGS) e IBGE (IPCA, Pesquisa Mensal de Comércio e PNAD Contínua). Último dado de crédito: {mes(u_juros.mes)}.</footer>
</main>
<script>{JS.replace('__DADOS__', json.dumps(_graficos, ensure_ascii=False, separators=(',', ':')))}</script>
</body></html>"""

(RAIZ / "docs").mkdir(exist_ok=True)
(RAIZ / "docs" / "index.html").write_text(pagina, encoding="utf-8")
print("docs/index.html:", round(len(pagina) / 1024), "KB,", len(_graficos), "gráficos")
