import sys
from collections import Counter

import pandas as pd

from extracao import ler_em_blocos, localizar_log

CAMPOS_OBRIGATORIOS = [
    "timestamp", "level", "service", "environment", "host", "trace_id", "span_id",
    "client_ip", "country", "method", "route", "status", "duration_ms", "user_id",
    "event", "order_value", "user_agent", "dataset_id",
]
CAMPOS_OPCIONAIS = ["order_id", "parent_span_id"]
NIVEIS_VALIDOS = ["INFO", "WARN", "ERROR"]
EVENTOS_SEM_LATENCIA = ["checkout_received", "checkout_started"]
JANELA = "5min"


def converter_tipos(bloco):
    dados = bloco.reindex(columns=CAMPOS_OBRIGATORIOS + CAMPOS_OPCIONAIS)
    dados["timestamp"] = pd.to_datetime(
        dados["timestamp"], format="ISO8601", utc=True, errors="coerce"
    )
    for coluna in ["status", "duration_ms", "order_value"]:
        dados[coluna] = pd.to_numeric(dados[coluna], errors="coerce")
    for coluna in CAMPOS_OPCIONAIS:
        dados[coluna] = dados[coluna].astype("string")
    return dados


def regras_de_validacao(dados):
    valor_fora_de_compra = (dados["order_value"] > 0) & (
        dados["event"] != "purchase_completed"
    )
    return {
        "campo obrigatório ausente ou ilegível":
            dados[CAMPOS_OBRIGATORIOS].isna().any(axis=1),
        "nível desconhecido": ~dados["level"].isin(NIVEIS_VALIDOS),
        "status HTTP fora de 100 a 599": ~dados["status"].between(100, 599),
        "duração negativa": dados["duration_ms"] < 0,
        "valor de pedido negativo": dados["order_value"] < 0,
        "valor de pedido fora de uma compra": valor_fora_de_compra,
        "compra sem order_id":
            (dados["event"] == "purchase_completed") & dados["order_id"].isna(),
    }


def remover_invalidos(dados, rejeitados):
    invalidos = pd.Series(False, index=dados.index)
    for motivo, falhou in regras_de_validacao(dados).items():
        novos = falhou & ~invalidos
        rejeitados[motivo] += int(novos.sum())
        invalidos |= novos
    return dados[~invalidos]


def remover_repetidos(dados, ja_vistos, rejeitados):
    assinaturas = pd.util.hash_pandas_object(dados, index=False)
    repetidos = assinaturas.duplicated() | assinaturas.isin(ja_vistos)
    ja_vistos.update(assinaturas)
    rejeitados["registro repetido"] += int(repetidos.sum())
    return dados[~repetidos]


def criar_colunas(dados):
    return dados.astype(
        {"status": "int16", "duration_ms": "int32", "order_value": "float64"}
    ).assign(
        janela=dados["timestamp"].dt.floor(JANELA),
        rota_base=dados["route"].str.split("?").str[0],
        erro_servidor=dados["status"] >= 500,
        erro_cliente=dados["status"].between(400, 499),
        mede_latencia=~dados["event"].isin(EVENTOS_SEM_LATENCIA),
    )


def transformar(blocos, rejeitados):
    ja_vistos = set()
    for bloco in blocos:
        dados = converter_tipos(bloco)
        dados = remover_invalidos(dados, rejeitados)
        dados = remover_repetidos(dados, ja_vistos, rejeitados)
        yield criar_colunas(dados)


def exibir_qualidade(arquivo):
    rejeitados = Counter()
    lidos = Counter()

    def contar_lidos():
        for bloco in ler_em_blocos(arquivo):
            lidos["total"] += len(bloco)
            yield bloco

    validos = erros_servidor = erros_cliente = 0
    for dados in transformar(contar_lidos(), rejeitados):
        validos += len(dados)
        erros_servidor += int(dados["erro_servidor"].sum())
        erros_cliente += int(dados["erro_cliente"].sum())

    print(f"Arquivo: {arquivo.name}")
    print(f"Registros lidos:    {lidos['total']:,}")
    print(f"Registros válidos:  {validos:,}")
    print(f"Registros removidos: {sum(rejeitados.values()):,}")
    for motivo, quantidade in rejeitados.items():
        print(f"  {motivo:<40} {quantidade:>8,}")
    print(f"Erros de servidor (5xx): {erros_servidor:,} ({erros_servidor / validos:.2%})")
    print(f"Erros de cliente (4xx):  {erros_cliente:,} ({erros_cliente / validos:.2%})")


if __name__ == "__main__":
    exibir_qualidade(localizar_log(sys.argv[1] if len(sys.argv) > 1 else None))
