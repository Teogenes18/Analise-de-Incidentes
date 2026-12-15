from types import SimpleNamespace

import streamlit as st

import analises
import graficos
import incidentes
import seguranca
from carga import ARQUIVO_TRATADO, ler_eventos
from incidentes import milhar

st.set_page_config(page_title="Análise de Incidentes", layout="wide")


@st.cache_resource(show_spinner="Calculando os indicadores...")
def preparar(versao):
    eventos = ler_eventos()
    trafego = analises.trafego_por_janela(eventos)
    degradadas = analises.janelas_degradadas(eventos)
    pedidos_com_falha, _ = incidentes.totais_por_janela(eventos)
    lista = incidentes.listar_incidentes(eventos)
    perfil = seguranca.perfil_dos_atacantes(eventos)
    return SimpleNamespace(
        eventos=eventos,
        trafego=trafego,
        por_servico=analises.resumo_por(eventos, "service"),
        taxas_de_erro=analises.taxa_de_erro_por_servico_e_janela(eventos),
        percentis_por_janela=analises.calcular_percentis(eventos, ["service", "janela"]),
        percentis_por_servico=analises.calcular_percentis(eventos, "service"),
        servicos_degradados=degradadas.groupby("janela").size().reindex(
            trafego.index, fill_value=0
        ),
        receita=analises.resumo_de_receita(eventos),
        receita_por_janela=analises.receita_por_janela(eventos).reindex(
            trafego.index, fill_value=0
        ),
        falhas_por_janela=pedidos_com_falha.reindex(trafego.index, fill_value=0),
        funil=seguranca.funil_de_compras(eventos),
        desfecho_dos_pedidos=seguranca.desfecho_dos_pedidos(eventos),
        perfil=perfil,
        atividade=seguranca.atividade_dos_atacantes(eventos),
        falhas_de_login=seguranca.falhas_de_login_por_origem(eventos),
        incidentes=lista,
        prioridades=incidentes.prioridades(lista),
    )


def mostrar_visao_geral(dados):
    total = len(dados.eventos)
    erros = dados.eventos["erro_servidor"].mean()
    perdido = dados.incidentes["impacto_valor"].sum()
    colunas = st.columns(5)
    colunas[0].metric("Eventos analisados", milhar(total))
    colunas[1].metric("Taxa de erro 5xx", f"{erros:.2%}".replace(".", ","))
    colunas[2].metric("Receita", f"R$ {milhar(dados.receita['receita'])}")
    colunas[3].metric("Perdida nos incidentes (estimativa)", f"R$ {milhar(perdido)}")
    colunas[4].metric("Incidentes detectados", len(dados.incidentes))

    st.subheader("Saúde do sistema ao longo do tempo")
    st.plotly_chart(graficos.faixa_de_saude(dados.servicos_degradados), width="stretch")
    st.caption(
        "Cada faixa é uma janela de 5 minutos. Quanto mais escura, mais serviços "
        "estavam com latência acima do dobro do normal. Horários em UTC."
    )

    st.subheader("O que resolver primeiro")
    st.dataframe(
        dados.prioridades.rename(columns={
            "categoria": "Categoria", "gravidade": "Gravidade",
            "ocorrencias": "Ocorrências", "minutos_afetados": "Minutos afetados",
            "impacto_estimado": "Perda estimada (R$)", "acao": "Ação recomendada",
        }),
        width="stretch",
    )


def mostrar_trafego_e_erros(dados):
    st.subheader("Onde e quando o sistema falhou")
    st.plotly_chart(graficos.mapa_de_erros(dados.taxas_de_erro), width="stretch")
    st.caption("Cada célula é um serviço em uma janela de 5 minutos; mais escuro, maior a taxa de erros 5xx.")

    st.subheader("Volume de tráfego")
    st.plotly_chart(graficos.trafego(dados.trafego), width="stretch")
    quedas = (dados.trafego["variacao"] == "queda").sum()
    picos = (dados.trafego["variacao"] == "pico").sum()
    st.caption(
        f"{quedas} janela(s) com queda e {picos} com pico de tráfego (30% fora do esperado, "
        "que é a mediana de cerca de 1 hora ao redor). A última janela pode estar incompleta; "
        "o cálculo já considera isso."
    )

    st.subheader("Resumo por serviço")
    st.dataframe(
        dados.por_servico.rename(columns={
            "eventos": "Eventos", "erros_servidor": "Erros 5xx",
            "erros_cliente": "Erros 4xx", "taxa_erro_servidor": "Taxa de erro 5xx",
        }).style.format({"Taxa de erro 5xx": "{:.2%}"}),
        width="stretch",
    )


def mostrar_latencia(dados):
    st.subheader("Latência de cada serviço no tempo")
    servicos = list(dados.percentis_por_servico["p95"].sort_values(ascending=False).index)
    st.plotly_chart(
        graficos.latencia(dados.percentis_por_janela, servicos), width="stretch"
    )
    st.caption(
        "A linha é o p95 e a faixa clara vai do p50 ao p99. Quando a faixa se abre, "
        "uma parte das requisições ficou muito mais lenta. Cada serviço tem a própria escala."
    )
    st.dataframe(dados.percentis_por_servico.round(0).rename_axis("Serviço"), width="stretch")


def mostrar_compras(dados):
    receita = dados.receita
    colunas = st.columns(4)
    colunas[0].metric("Pedidos concluídos", milhar(receita["pedidos_concluidos"]))
    colunas[1].metric("Receita", f"R$ {milhar(receita['receita'])}")
    colunas[2].metric("Ticket médio", f"R$ {milhar(receita['ticket_medio'])}")
    colunas[3].metric("Pedidos com falha no pagamento", milhar(receita["pedidos_com_falha_no_pagamento"]))

    st.subheader("Por onde os pedidos se perdem")
    desfechos = dados.desfecho_dos_pedidos.value_counts()
    st.plotly_chart(graficos.funil_de_compras(dados.funil, desfechos), width="stretch")

    st.subheader("Receita e falhas no mesmo eixo de tempo")
    st.plotly_chart(
        graficos.receita_e_falhas(dados.receita_por_janela, dados.falhas_por_janela),
        width="stretch",
    )
    st.caption(
        "A receita cai nas mesmas janelas em que as falhas de pagamento sobem. "
        "A perda estimada multiplica os pedidos com falha pelo ticket médio."
    )


def mostrar_transacao(dados):
    st.subheader("Siga uma compra pelo trace_id")
    desfechos = dados.desfecho_dos_pedidos
    opcoes = list(desfechos.value_counts().index)
    padrao = opcoes.index("falha no pagamento") if "falha no pagamento" in opcoes else 0
    escolhido = st.selectbox("Desfecho do pedido", opcoes, index=padrao)
    pedidos = list(desfechos[desfechos == escolhido].index[:300])
    pedido = st.selectbox("Pedido", pedidos)

    trace_id = dados.eventos.loc[dados.eventos["order_id"] == pedido, "trace_id"].iloc[0]
    passos = seguranca.percorrer_transacao(dados.eventos, trace_id)
    st.caption(f"trace_id: {trace_id}")
    st.plotly_chart(graficos.cascata(passos), width="stretch")
    st.caption("Cada barra é um passo, começando quando o evento ocorreu. Vermelho indica erro de servidor.")
    st.dataframe(passos, width="stretch")


def mostrar_seguranca(dados):
    st.subheader("Quem atacou e quando")
    st.plotly_chart(
        graficos.linha_do_tempo_de_ataques(dados.atividade, dados.perfil), width="stretch"
    )
    st.caption("Cada bolha é um IP em uma janela de 5 minutos; o tamanho é o número de requisições.")

    falhas = dados.falhas_de_login
    if "IPs de ataque" in falhas.index:
        ataque = falhas.loc["IPs de ataque"]
        st.info(
            f"{ataque['participacao']:.0%} das falhas de login vêm de {ataque['ips_distintos']} "
            "IP(s) de ataque. As demais vêm de usuários comuns."
        )

    st.subheader("Perfil dos atacantes")
    st.dataframe(
        dados.perfil.rename(columns={
            "pais": "País", "tipo_ataque": "Tipo de ataque", "eventos": "Requisições",
            "bloqueios": "Bloqueios", "falhas_de_login": "Falhas de login",
            "limite_excedido": "Limite excedido", "usuarios_visados": "Usuários visados",
            "janelas_ativas": "Janelas ativas", "primeiro_evento": "Primeiro evento",
            "ultimo_evento": "Último evento", "pico_por_minuto": "Pico por minuto",
            "eventos_fora_do_waf": "Eventos fora do WAF",
            "logins_com_sucesso": "Logins com sucesso",
        }),
        width="stretch",
    )


def mostrar_incidentes(dados):
    lista = dados.incidentes
    st.subheader("Cronograma dos incidentes")
    st.plotly_chart(graficos.cronograma(lista), width="stretch")
    st.caption("Cada marca é um incidente; as barras mostram a duração. Horários em UTC.")

    st.subheader("Ficha do incidente")
    rotulos = [
        f"{inc['inicio']:%d/%m %H:%M} · {inc['titulo']}" for _, inc in lista.iterrows()
    ]
    escolhido = lista.iloc[rotulos.index(st.selectbox("Incidente", rotulos))]
    esquerda, direita = st.columns(2)
    esquerda.markdown(f"**Gravidade:** {escolhido['gravidade']}")
    esquerda.markdown(f"**Serviço de origem:** {escolhido['servico']}")
    esquerda.markdown(f"**Início:** {escolhido['inicio']:%d/%m/%Y %H:%M} UTC")
    esquerda.markdown(f"**Fim:** {escolhido['fim']:%d/%m/%Y %H:%M} UTC")
    direita.markdown(f"**Evidência:** {escolhido['evidencia']}")
    direita.markdown(f"**Impacto:** {escolhido['impacto']}")
    direita.markdown(f"**Ação recomendada:** {escolhido['acao']}")


def main():
    if not ARQUIVO_TRATADO.is_file():
        st.error("Dados tratados não encontrados. Rode: python src/carga.py")
        st.stop()
    graficos.definir_tema(st.context.theme.type == "dark")
    dados = preparar(ARQUIVO_TRATADO.stat().st_mtime)

    st.title("Análise de Incidentes")
    periodo = dados.eventos["timestamp"]
    st.caption(
        f"{milhar(len(dados.eventos))} eventos de {periodo.min():%d/%m/%Y %H:%M} "
        f"a {periodo.max():%d/%m/%Y %H:%M} UTC · e-commerce simulado"
    )

    abas = st.tabs([
        "Visão geral", "Tráfego e erros", "Latência", "Compras e receita",
        "Transação", "Segurança", "Incidentes",
    ])
    telas = [
        mostrar_visao_geral, mostrar_trafego_e_erros, mostrar_latencia,
        mostrar_compras, mostrar_transacao, mostrar_seguranca, mostrar_incidentes,
    ]
    for aba, tela in zip(abas, telas):
        with aba:
            tela(dados)


main()
