import pandas as pd

from carga import ler_eventos
from transformacao import JANELA

DURACAO_JANELA = pd.Timedelta(JANELA)
JANELAS_DO_ESPERADO = 13
LIMITE_PICO = 1.3
LIMITE_QUEDA = 0.7
FATOR_DEGRADACAO = 2
PERCENTIS = [0.50, 0.95, 0.99]


def resumo_por(eventos, coluna):
    resumo = eventos.groupby(coluna).agg(
        eventos=("status", "size"),
        erros_servidor=("erro_servidor", "sum"),
        erros_cliente=("erro_cliente", "sum"),
    )
    resumo["taxa_erro_servidor"] = resumo["erros_servidor"] / resumo["eventos"]
    return resumo.sort_values("eventos", ascending=False)


def trafego_por_janela(eventos):
    serie = resumo_por(eventos, "janela").sort_index()

    inicio = serie.index.to_series().clip(lower=eventos["timestamp"].min())
    fim = (serie.index.to_series() + DURACAO_JANELA).clip(upper=eventos["timestamp"].max())
    minutos = (fim - inicio).dt.total_seconds() / 60
    serie["eventos_por_minuto"] = serie["eventos"] / minutos.clip(lower=1 / 60)

    serie["esperado_por_minuto"] = serie["eventos_por_minuto"].rolling(
        JANELAS_DO_ESPERADO, center=True, min_periods=1
    ).median()
    serie["variacao"] = "normal"
    esperado = serie["esperado_por_minuto"]
    serie.loc[serie["eventos_por_minuto"] > esperado * LIMITE_PICO, "variacao"] = "pico"
    serie.loc[serie["eventos_por_minuto"] < esperado * LIMITE_QUEDA, "variacao"] = "queda"
    return serie


def taxa_de_erro_por_servico_e_janela(eventos):
    return eventos.groupby(["janela", "service"])["erro_servidor"].mean().unstack()


def calcular_percentis(eventos, agrupamento):
    medidos = eventos[eventos["mede_latencia"]]
    tabela = medidos.groupby(agrupamento)["duration_ms"].quantile(PERCENTIS).unstack()
    tabela.columns = ["p50", "p95", "p99"]
    return tabela


def janelas_degradadas(eventos):
    latencia = calcular_percentis(eventos, ["service", "janela"]).reset_index()
    latencia["p95_normal"] = latencia.groupby("service")["p95"].transform("median")
    return latencia[latencia["p95"] > latencia["p95_normal"] * FATOR_DEGRADACAO]


def episodios_de_degradacao(eventos):
    degradadas = janelas_degradadas(eventos).sort_values(["service", "janela"])
    novo_episodio = (
        degradadas.groupby("service")["janela"].diff() != DURACAO_JANELA
    )
    degradadas = degradadas.assign(episodio=novo_episodio.cumsum())

    episodios = []
    for _, grupo in degradadas.groupby("episodio"):
        servico = grupo["service"].iloc[0]
        inicio = grupo["janela"].min()
        fim = grupo["janela"].max() + DURACAO_JANELA
        erros = eventos[
            (eventos["service"] == servico)
            & eventos["janela"].isin(grupo["janela"])
            & eventos["erro_servidor"]
        ]
        episodios.append({
            "servico": servico,
            "inicio": inicio,
            "fim": fim,
            "pior_p95_ms": grupo["p95"].max(),
            "p95_normal_ms": grupo["p95_normal"].iloc[0],
            "erros_servidor": len(erros),
            "erro_principal": erros["event"].mode().iloc[0] if len(erros) else "nenhum",
        })
    return pd.DataFrame(episodios).sort_values("inicio", ignore_index=True)


def compras_concluidas(eventos):
    compras = eventos[eventos["event"] == "purchase_completed"]
    return compras.drop_duplicates("order_id")


def resumo_de_receita(eventos):
    compras = compras_concluidas(eventos)
    ticket_medio = compras["order_value"].mean()
    falhas = eventos.loc[eventos["event"] == "checkout_payment_failed", "order_id"]
    return {
        "pedidos_concluidos": len(compras),
        "receita": compras["order_value"].sum(),
        "ticket_medio": ticket_medio,
        "pedidos_com_falha_no_pagamento": falhas.nunique(),
        "receita_perdida_estimada": falhas.nunique() * ticket_medio,
    }


def receita_por_janela(eventos):
    return compras_concluidas(eventos).groupby("janela")["order_value"].sum()


def exibir(eventos):
    secoes = {
        "Eventos e erros por serviço": resumo_por(eventos, "service"),
        "Eventos por status": resumo_por(eventos, "status")["eventos"],
        "Picos e quedas de tráfego": trafego_por_janela(eventos).query(
            "variacao != 'normal'"
        )[["eventos", "eventos_por_minuto", "taxa_erro_servidor", "variacao"]],
        "Latência por serviço (ms)": calcular_percentis(eventos, "service"),
        "Episódios de degradação": episodios_de_degradacao(eventos),
    }
    for titulo, tabela in secoes.items():
        print(f"\n{titulo}\n{tabela.to_string(float_format='{:.4f}'.format)}")

    print("\nReceita (BRL)")
    for indicador, valor in resumo_de_receita(eventos).items():
        print(f"  {indicador:<32} {valor:>14,.2f}")


if __name__ == "__main__":
    exibir(ler_eventos())
