import pandas as pd

from analises import episodios_de_degradacao, resumo_de_receita
from seguranca import perfil_dos_atacantes

ORIGENS_DE_DEGRADACAO = {
    "payment-gateway": {
        "tipo": "Pagamento",
        "titulo": "Lentidão e timeouts no gateway de pagamento",
        "gravidade": "Crítica",
        "acao": "Acionar o provedor de pagamento, revisar timeout e circuit breaker do "
                "checkout e ter um provedor de contingência.",
    },
    "catalog-api": {
        "tipo": "Banco do catálogo",
        "titulo": "Perda de conexão com o banco de dados do catálogo",
        "gravidade": "Alta",
        "acao": "Verificar o pool de conexões e a capacidade do banco; usar cache nas "
                "consultas de leitura do catálogo.",
    },
}
SERVICO_AFETADO_POR_PAGAMENTO = "checkout-service"


def milhar(numero):
    return f"{numero:,.0f}".replace(",", ".")

LIMITE_DE_PASSWORD_SPRAYING = 10

ACOES_DE_SEGURANCA = {
    "SQL injection": "Manter a regra do WAF, bloquear o IP na borda e revisar o uso "
                     "de consultas parametrizadas na busca.",
    "Path traversal": "Bloquear o IP e confirmar que a rota de arquivos estáticos "
                      "não aceita '..'.",
    "Password spraying": "Bloquear o IP, exigir MFA, limitar tentativas por IP e avisar "
                         "as contas visadas.",
    "Força bruta no login": "Bloquear o IP, avisar o usuário visado e aplicar bloqueio "
                            "temporário após falhas seguidas.",
}


def totais_por_janela(eventos):
    falhas = eventos[eventos["event"] == "checkout_payment_failed"]
    indisponivel = eventos[
        (eventos["service"] == "catalog-api") & (eventos["status"] == 503)
    ]
    return (
        falhas.groupby("janela")["order_id"].nunique().sort_index(),
        indisponivel.groupby("janela").size().sort_index(),
    )


def soma_no_periodo(serie, inicio, fim):
    return int(serie[(serie.index >= inicio) & (serie.index < fim)].sum())


def incidentes_de_disponibilidade(eventos):
    episodios = episodios_de_degradacao(eventos)
    ticket_medio = resumo_de_receita(eventos)["ticket_medio"]
    pedidos_com_falha, respostas_503 = totais_por_janela(eventos)
    afetados = episodios[episodios["servico"] == SERVICO_AFETADO_POR_PAGAMENTO]

    incidentes = []
    for _, ep in episodios[episodios["servico"].isin(ORIGENS_DE_DEGRADACAO)].iterrows():
        origem = ORIGENS_DE_DEGRADACAO[ep["servico"]]
        evidencia = (
            f"p95 de {milhar(ep['pior_p95_ms'])} ms (normal: {milhar(ep['p95_normal_ms'])} ms); "
            f"{ep['erros_servidor']} erros de servidor, principalmente {ep['erro_principal']}"
        )
        if ep["servico"] == "payment-gateway":
            n = soma_no_periodo(pedidos_com_falha, ep["inicio"], ep["fim"])
            impacto_valor = n * ticket_medio
            impacto = f"{n} pedidos com falha no pagamento (≈ R$ {milhar(impacto_valor)})"
            propagado = afetados[
                (afetados["inicio"] < ep["fim"]) & (afetados["fim"] > ep["inicio"])
            ]
            if len(propagado):
                evidencia += (
                    f"; o checkout também degradou (p95 de "
                    f"{milhar(propagado['pior_p95_ms'].max())} ms)"
                )
        else:
            n = soma_no_periodo(respostas_503, ep["inicio"], ep["fim"])
            impacto_valor = 0.0
            impacto = f"{n} respostas 503 no catálogo"
        incidentes.append({
            "tipo": origem["tipo"], "categoria": origem["tipo"],
            "titulo": origem["titulo"], "servico": ep["servico"],
            "inicio": ep["inicio"], "fim": ep["fim"], "gravidade": origem["gravidade"],
            "evidencia": evidencia, "impacto": impacto,
            "impacto_valor": impacto_valor, "acao": origem["acao"],
        })
    return incidentes


def incidentes_de_seguranca(eventos):
    incidentes = []
    for ip, atacante in perfil_dos_atacantes(eventos).iterrows():
        tipo = atacante["tipo_ataque"]
        if tipo == "Força bruta no login" and atacante["usuarios_visados"] > LIMITE_DE_PASSWORD_SPRAYING:
            tipo = "Password spraying"
        houve_acesso = atacante["logins_com_sucesso"] > 0 or atacante["eventos_fora_do_waf"] > 0
        incidentes.append({
            "tipo": tipo, "categoria": "Segurança",
            "titulo": f"{tipo} a partir de {ip} ({atacante['pais']})",
            "servico": "waf-edge",
            "inicio": atacante["primeiro_evento"], "fim": atacante["ultimo_evento"],
            "gravidade": "Alta" if houve_acesso else "Média",
            "evidencia": (
                f"{milhar(atacante['eventos'])} requisições em {atacante['janelas_ativas']} "
                f"janelas, pico de {atacante['pico_por_minuto']} por minuto; "
                f"{milhar(atacante['bloqueios'])} bloqueios, {milhar(atacante['falhas_de_login'])} "
                f"falhas de login, {milhar(atacante['usuarios_visados'])} usuário(s) visado(s)"
            ),
            "impacto": (
                "Possível acesso indevido: investigar" if houve_acesso
                else "Nenhum login com sucesso nem acesso fora do WAF"
            ),
            "impacto_valor": 0.0,
            "acao": ACOES_DE_SEGURANCA[tipo],
        })
    return incidentes


def listar_incidentes(eventos):
    incidentes = pd.DataFrame(
        incidentes_de_disponibilidade(eventos) + incidentes_de_seguranca(eventos)
    )
    return incidentes.sort_values("inicio", ignore_index=True)


def prioridades(incidentes):
    resumo = incidentes.groupby("tipo").agg(
        categoria=("categoria", "first"),
        gravidade=("gravidade", "first"),
        ocorrencias=("titulo", "size"),
        impacto_estimado=("impacto_valor", "sum"),
        acao=("acao", "first"),
    )
    duracao = (incidentes["fim"] - incidentes["inicio"]).dt.total_seconds() / 60
    resumo["minutos_afetados"] = duracao.groupby(incidentes["tipo"]).sum().round()
    ordem_gravidade = {"Crítica": 0, "Alta": 1, "Média": 2}
    resumo["ordem"] = resumo["gravidade"].map(ordem_gravidade)
    return resumo.sort_values(["ordem", "impacto_estimado"], ascending=[True, False]).drop(
        columns="ordem"
    )
