import numpy as np
import plotly.graph_objects as go
from plotly.subplots import make_subplots

TEMA_CLARO = dict(
    SUPERFICIE="#ffffff", TEXTO="#191919", TEXTO_SECUNDARIO="#666666",
    GRADE="#e7e7e7", NEUTRO="#efefef", CINZA="#c2c2c2",
    RAMPA_AZUL=["#cce3fd", "#84b9f3", "#338ced", "#1b64be", "#0e3d7e"],
)
TEMA_ESCURO = dict(
    SUPERFICIE="#0e1117", TEXTO="#fafafa", TEXTO_SECUNDARIO="#b4b8c0",
    GRADE="#2a2e37", NEUTRO="#262a33", CINZA="#6b7280",
    RAMPA_AZUL=["#1b3a5f", "#1f5a9c", "#338ced", "#84b9f3", "#cce3fd"],
)

SUPERFICIE = TEMA_CLARO["SUPERFICIE"]
TEXTO = TEMA_CLARO["TEXTO"]
TEXTO_SECUNDARIO = TEMA_CLARO["TEXTO_SECUNDARIO"]
GRADE = TEMA_CLARO["GRADE"]
NEUTRO = TEMA_CLARO["NEUTRO"]

AZUL = "#257de0"
LARANJA = "#f47230"
AQUA = "#00b894"
CRITICO = "#dc3c3d"
SERIO = "#f18a59"
CINZA = TEMA_CLARO["CINZA"]
RAMPA_AZUL = TEMA_CLARO["RAMPA_AZUL"]

CORES_DAS_CATEGORIAS = {
    "Pagamento": AZUL, "Banco do catálogo": LARANJA, "Segurança": AQUA,
}
CORES_DOS_ATAQUES = {
    "SQL injection": AZUL, "Path traversal": LARANJA,
    "Força bruta no login": AQUA, "Password spraying": AQUA,
}


def definir_tema(escuro):
    globals().update(TEMA_ESCURO if escuro else TEMA_CLARO)


def aplicar_estilo(figura, altura):
    figura.update_layout(
        height=altura, paper_bgcolor=SUPERFICIE, plot_bgcolor=SUPERFICIE,
        font=dict(color=TEXTO_SECUNDARIO, size=12),
        margin=dict(l=10, r=10, t=30, b=10),
        legend=dict(orientation="h", y=1.08, x=0, font=dict(color=TEXTO_SECUNDARIO)),
        hoverlabel=dict(bgcolor=SUPERFICIE, font=dict(color=TEXTO)),
    )
    figura.update_xaxes(gridcolor=GRADE, linecolor=CINZA, zeroline=False)
    figura.update_yaxes(gridcolor=GRADE, linecolor=CINZA, zeroline=False)
    return figura


def faixa_de_saude(servicos_degradados):
    figura = go.Figure(go.Heatmap(
        x=servicos_degradados.index, y=["Serviços<br>degradados"],
        z=[servicos_degradados.values],
        colorscale=[[0, NEUTRO], [1, RAMPA_AZUL[-1]]],
        zmin=0, zmax=max(1, servicos_degradados.max()),
        xgap=1, showscale=False,
        hovertemplate="%{x|%d/%m %H:%M} UTC<br>%{z} serviço(s) degradado(s)<extra></extra>",
    ))
    figura.update_yaxes(showgrid=False)
    return aplicar_estilo(figura, 150)


def mapa_de_erros(taxas):
    ordem = taxas.max().sort_values().index
    figura = go.Figure(go.Heatmap(
        x=taxas.index, y=ordem, z=(taxas[ordem] * 100).T.values,
        colorscale=[[i / (len(RAMPA_AZUL) - 1), cor] for i, cor in enumerate(RAMPA_AZUL)],
        xgap=1, ygap=1, colorbar=dict(title="% de erros 5xx", thickness=12),
        hovertemplate="%{y}<br>%{x|%d/%m %H:%M} UTC<br>%{z:.1f}% de erros 5xx<extra></extra>",
    ))
    figura.update_yaxes(showgrid=False)
    figura.update_xaxes(showgrid=False)
    return aplicar_estilo(figura, 330)


def trafego(serie):
    quedas = serie[serie["variacao"] == "queda"]
    picos = serie[serie["variacao"] == "pico"]
    figura = go.Figure()
    figura.add_trace(go.Scatter(
        x=serie.index, y=serie["eventos_por_minuto"], name="Eventos por minuto",
        mode="lines", line=dict(color=AZUL, width=2),
        hovertemplate="%{x|%d/%m %H:%M} UTC<br>%{y:.0f} eventos/min<extra></extra>",
    ))
    figura.add_trace(go.Scatter(
        x=serie.index, y=serie["esperado_por_minuto"], name="Esperado (mediana de ~1 hora)",
        mode="lines", line=dict(color=CINZA, width=2, dash="dash"), hoverinfo="skip",
    ))
    for tabela, nome, cor in [(quedas, "Queda de tráfego", LARANJA), (picos, "Pico de tráfego", AQUA)]:
        if len(tabela):
            figura.add_trace(go.Scatter(
                x=tabela.index, y=tabela["eventos_por_minuto"], name=nome, mode="markers",
                marker=dict(color=cor, size=10, line=dict(color=SUPERFICIE, width=2)),
                hovertemplate=f"{nome}<br>%{{x|%d/%m %H:%M}} UTC<br>%{{y:.0f}} eventos/min<extra></extra>",
            ))
    figura.update_yaxes(title_text="eventos por minuto", rangemode="tozero")
    return aplicar_estilo(figura, 300)


def latencia(percentis, servicos):
    figura = make_subplots(
        rows=len(servicos), cols=1, shared_xaxes=True, vertical_spacing=0.035,
        subplot_titles=list(servicos),
    )
    for linha, servico in enumerate(servicos, start=1):
        dados = percentis.xs(servico, level="service").sort_index()
        mostrar = linha == 1
        figura.add_trace(go.Scatter(
            x=dados.index, y=dados["p99"], mode="lines", line=dict(width=0),
            showlegend=False, hoverinfo="skip",
        ), row=linha, col=1)
        figura.add_trace(go.Scatter(
            x=dados.index, y=dados["p50"], mode="lines", line=dict(width=0),
            fill="tonexty", fillcolor="rgba(37,125,224,0.18)", name="faixa de p50 a p99",
            showlegend=mostrar, hoverinfo="skip",
        ), row=linha, col=1)
        figura.add_trace(go.Scatter(
            x=dados.index, y=dados["p95"], mode="lines", line=dict(color=AZUL, width=2),
            name="p95", showlegend=mostrar, customdata=dados[["p50", "p99"]].values,
            hovertemplate="%{x|%d/%m %H:%M} UTC<br>p50 %{customdata[0]:.0f} ms"
                          "<br>p95 %{y:.0f} ms<br>p99 %{customdata[1]:.0f} ms<extra></extra>",
        ), row=linha, col=1)
    for anotacao in figura.layout.annotations:
        anotacao.update(x=0, xanchor="left", font=dict(color=TEXTO, size=13))
    figura.update_yaxes(title_text="ms", rangemode="tozero", title_font_size=11)
    figura.update_layout(hovermode="x unified")
    return aplicar_estilo(figura, 125 * len(servicos))


def funil_de_compras(funil, desfechos):
    recebidos, iniciados, reservados, autorizados, concluidos = funil.values
    sem_estoque = int(desfechos.get("recusado por falta de estoque", 0))
    falha_no_pagamento = int(desfechos.get("falha no pagamento", 0))
    sem_desfecho = int(recebidos - iniciados)

    nos = [
        ("Recebidos", recebidos, AZUL), ("Iniciados", iniciados, AZUL),
        ("Estoque reservado", reservados, AZUL), ("Autorizados", autorizados, AZUL),
        ("Concluídos", concluidos, AZUL),
        ("Sem estoque", sem_estoque, SERIO), ("Falha no pagamento", falha_no_pagamento, CRITICO),
        ("Sem desfecho", sem_desfecho, CINZA),
    ]
    ligacoes = [
        (0, 1, iniciados, AZUL), (0, 7, sem_desfecho, CINZA),
        (1, 2, reservados, AZUL), (1, 5, sem_estoque, SERIO),
        (2, 3, autorizados, AZUL), (2, 6, falha_no_pagamento, CRITICO),
        (3, 4, concluidos, AZUL),
    ]
    ligacoes = [l for l in ligacoes if l[2] > 0]
    figura = go.Figure(go.Sankey(
        arrangement="snap",
        node=dict(
            label=[f"{nome}<br>{valor:,}".replace(",", ".") for nome, valor, _ in nos],
            color=[cor for _, _, cor in nos],
            pad=24, thickness=18, line=dict(color=SUPERFICIE, width=2),
        ),
        link=dict(
            source=[l[0] for l in ligacoes], target=[l[1] for l in ligacoes],
            value=[l[2] for l in ligacoes],
            color=[_com_transparencia(l[3]) for l in ligacoes],
        ),
    ))
    figura.update_layout(font=dict(size=13, color=TEXTO), margin=dict(l=10, r=10, t=30, b=40))
    return aplicar_estilo(figura, 400)


def _com_transparencia(hexadecimal, alfa=0.28):
    r, g, b = (int(hexadecimal[i:i + 2], 16) for i in (1, 3, 5))
    return f"rgba({r},{g},{b},{alfa})"


def receita_e_falhas(receita, falhas):
    figura = make_subplots(
        rows=2, cols=1, shared_xaxes=True, vertical_spacing=0.08,
        subplot_titles=["Receita por janela de 5 minutos (R$)", "Pedidos com falha no pagamento"],
    )
    figura.add_trace(go.Bar(
        x=receita.index, y=receita.values, marker_color=AZUL, name="Receita",
        hovertemplate="%{x|%d/%m %H:%M} UTC<br>R$ %{y:,.0f}<extra></extra>",
    ), row=1, col=1)
    figura.add_trace(go.Bar(
        x=falhas.index, y=falhas.values, marker_color=LARANJA, name="Falhas no pagamento",
        hovertemplate="%{x|%d/%m %H:%M} UTC<br>%{y} pedidos<extra></extra>",
    ), row=2, col=1)
    for anotacao in figura.layout.annotations:
        anotacao.update(x=0, xanchor="left", font=dict(color=TEXTO, size=13))
    figura.update_layout(showlegend=False, bargap=0.15)
    return aplicar_estilo(figura, 420)


def cascata(transacao):
    passos = transacao.reset_index(drop=True)
    inicio = (passos["timestamp"] - passos["timestamp"].iloc[0]).dt.total_seconds() * 1000
    duracao = passos["duration_ms"].clip(lower=8)
    rotulos = passos["service"] + " · " + passos["event"]
    falhou = passos["status"] >= 500
    figura = go.Figure(go.Bar(
        y=rotulos, x=duracao, base=inicio, orientation="h",
        marker=dict(color=[CRITICO if f else AZUL for f in falhou]),
        text=[f"{status} · {ms} ms" for status, ms in zip(passos["status"], passos["duration_ms"])],
        textposition="outside", cliponaxis=False,
        hovertemplate="%{y}<br>começa em +%{base:.0f} ms<br>duração %{x:.0f} ms<extra></extra>",
    ))
    figura.update_yaxes(autorange="reversed", showgrid=False)
    figura.update_xaxes(
        title_text="milissegundos desde o primeiro evento",
        range=[0, (inicio + duracao).max() * 1.25],
    )
    figura.update_layout(showlegend=False)
    return aplicar_estilo(figura, 70 + 48 * len(passos))


def linha_do_tempo_de_ataques(atividade, perfil):
    figura = go.Figure()
    mostrados = set()
    for ip in perfil.index:
        tipo = perfil.loc[ip, "tipo_ataque"]
        contagem = atividade[ip]
        contagem = contagem[contagem > 0]
        rotulo = f"{ip} · {perfil.loc[ip, 'pais']}"
        figura.add_trace(go.Scatter(
            x=contagem.index, y=[rotulo] * len(contagem), mode="markers", name=tipo,
            legendgroup=tipo, showlegend=tipo not in mostrados,
            marker=dict(
                color=CORES_DOS_ATAQUES[tipo], size=np.sqrt(contagem.values) * 2.2 + 6,
                line=dict(color=SUPERFICIE, width=2), opacity=0.9,
            ),
            customdata=contagem.values,
            hovertemplate=f"{rotulo}<br>{tipo}<br>%{{x|%d/%m %H:%M}} UTC"
                          "<br>%{customdata} requisições<extra></extra>",
        ))
        mostrados.add(tipo)
    figura.update_xaxes(showgrid=True)
    figura.update_yaxes(showgrid=False, autorange="reversed")
    return aplicar_estilo(figura, 300)


def cronograma(incidentes):
    ordem = list(incidentes["tipo"].drop_duplicates())
    figura = go.Figure()
    for categoria, cor in CORES_DAS_CATEGORIAS.items():
        grupo = incidentes[incidentes["categoria"] == categoria]
        if grupo.empty:
            continue
        x, y, texto = [], [], []
        for _, inc in grupo.iterrows():
            inicio, fim = (t.tz_convert("UTC").tz_localize(None) for t in (inc["inicio"], inc["fim"]))
            descricao = f"{inc['titulo']}<br>{inicio:%d/%m %H:%M} a {fim:%d/%m %H:%M} UTC<br>{inc['impacto']}"
            x += [inicio, fim, None]
            y += [inc["tipo"]] * 3
            texto += [descricao, descricao, None]
        figura.add_trace(go.Scatter(
            x=x, y=y, mode="lines+markers", name=categoria, text=texto,
            hovertemplate="%{text}<extra></extra>",
            line=dict(color=cor, width=9), marker=dict(color=cor, size=9, symbol="square"),
            connectgaps=False,
        ))
    figura.update_yaxes(categoryorder="array", categoryarray=ordem, autorange="reversed", showgrid=True)
    return aplicar_estilo(figura, 120 + 45 * len(ordem))
