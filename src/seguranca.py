import pandas as pd

from carga import ler_eventos

ETAPAS_DA_COMPRA = [
    "checkout_received", "checkout_started", "stock_reserved",
    "payment_authorized", "purchase_completed",
]


def classificar_ataque(ataques):
    tipo = pd.Series("Outro", index=ataques.index)
    tipo[ataques["rota_base"] == "/auth/login"] = "Força bruta no login"
    tipo[ataques["user_agent"].str.startswith("sqlmap")] = "SQL injection"
    tipo[ataques["rota_base"].str.contains("..", regex=False)] = "Path traversal"
    return tipo


def eventos_de_ataque(eventos):
    waf = eventos[eventos["service"] == "waf-edge"]
    return waf.assign(tipo_ataque=classificar_ataque(waf))


def perfil_dos_atacantes(eventos):
    ataques = eventos_de_ataque(eventos)
    perfil = ataques.assign(
        bloqueio=ataques["status"] == 403,
        falha_de_login=ataques["status"] == 401,
        limite_excedido=ataques["status"] == 429,
    ).groupby("client_ip").agg(
        pais=("country", "first"),
        tipo_ataque=("tipo_ataque", "first"),
        eventos=("status", "size"),
        bloqueios=("bloqueio", "sum"),
        falhas_de_login=("falha_de_login", "sum"),
        limite_excedido=("limite_excedido", "sum"),
        usuarios_visados=("user_id", "nunique"),
        janelas_ativas=("janela", "nunique"),
        primeiro_evento=("timestamp", "min"),
        ultimo_evento=("timestamp", "max"),
    )

    por_minuto = ataques.groupby(
        ["client_ip", ataques["timestamp"].dt.floor("1min")]
    ).size()
    perfil["pico_por_minuto"] = por_minuto.groupby(level="client_ip").max()

    outros = eventos[eventos["client_ip"].isin(perfil.index) & (eventos["service"] != "waf-edge")]
    perfil["eventos_fora_do_waf"] = outros.groupby("client_ip").size()
    logins = eventos[
        (eventos["event"] == "user_login_success")
        & eventos["client_ip"].isin(perfil.index)
    ]
    perfil["logins_com_sucesso"] = logins.groupby("client_ip").size()
    return perfil.fillna({"eventos_fora_do_waf": 0, "logins_com_sucesso": 0}).astype(
        {"eventos_fora_do_waf": "int64", "logins_com_sucesso": "int64"}
    ).sort_values("eventos", ascending=False)


def atividade_dos_atacantes(eventos):
    ataques = eventos_de_ataque(eventos)
    return ataques.groupby(["janela", "client_ip"]).size().unstack(fill_value=0)


def falhas_de_login_por_origem(eventos):
    falhas = eventos[eventos["event"] == "authentication_failed"]
    atacantes = perfil_dos_atacantes(eventos).index
    origem = falhas["client_ip"].isin(atacantes).map(
        {True: "IPs de ataque", False: "demais usuários"}
    )
    resumo = falhas.groupby(origem).agg(
        falhas=("status", "size"), ips_distintos=("client_ip", "nunique")
    )
    resumo["participacao"] = resumo["falhas"] / resumo["falhas"].sum()
    return resumo


def desfecho_dos_pedidos(eventos):
    pedidos = eventos.dropna(subset=["order_id"]).drop_duplicates(["order_id", "event"])
    colunas = [*ETAPAS_DA_COMPRA, "insufficient_stock", "checkout_payment_failed"]
    presentes = (pd.crosstab(pedidos["order_id"], pedidos["event"]) > 0).reindex(
        columns=colunas, fill_value=False
    )
    desfecho = pd.Series("sem desfecho", index=presentes.index, name="desfecho")
    desfecho[presentes["checkout_payment_failed"]] = "falha no pagamento"
    desfecho[presentes["insufficient_stock"]] = "recusado por falta de estoque"
    desfecho[presentes["purchase_completed"]] = "concluído"
    return desfecho


def funil_de_compras(eventos):
    pedidos = eventos.dropna(subset=["order_id"])
    etapas = pedidos[pedidos["event"].isin(ETAPAS_DA_COMPRA)]
    funil = etapas.groupby("event")["order_id"].nunique().reindex(ETAPAS_DA_COMPRA)
    return funil.rename("pedidos")


def percorrer_transacao(eventos, trace_id):
    passos = eventos[eventos["trace_id"] == trace_id].sort_values("timestamp")
    passos = passos.assign(
        ms_desde_o_passo_anterior=passos["timestamp"].diff().dt.total_seconds() * 1000
    )
    return passos[[
        "timestamp", "service", "event", "status", "duration_ms",
        "ms_desde_o_passo_anterior", "span_id", "parent_span_id", "order_id",
    ]].reset_index(drop=True)


def trace_com_falha_no_pagamento(eventos):
    falha = eventos[eventos["event"] == "checkout_payment_failed"]
    return falha["trace_id"].iloc[0]


def exibir(eventos):
    secoes = {
        "Perfil dos atacantes (IPs vistos pelo WAF)": perfil_dos_atacantes(eventos),
        "Falhas de login por origem": falhas_de_login_por_origem(eventos),
        "Funil de compras (pedidos)": funil_de_compras(eventos),
        "Desfecho dos pedidos": desfecho_dos_pedidos(eventos).value_counts(),
        "Exemplo de transação com falha no pagamento": percorrer_transacao(
            eventos, trace_com_falha_no_pagamento(eventos)
        ),
    }
    for titulo, tabela in secoes.items():
        print(f"\n{titulo}\n{tabela.to_string(float_format='{:.4f}'.format)}")


if __name__ == "__main__":
    exibir(ler_eventos())
