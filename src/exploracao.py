import sys
from collections import Counter

import pandas as pd

from extracao import ler_em_blocos, localizar_log

COLUNAS_CATEGORICAS = [
    "level", "service", "environment", "event", "method", "status", "country",
]
COLUNAS_NUMERICAS = ["duration_ms", "order_value"]


def explorar(arquivo):
    total = 0
    preenchidos = Counter()
    distribuicoes = {coluna: Counter() for coluna in COLUNAS_CATEGORICAS}
    extremos = {coluna: [] for coluna in ["timestamp", *COLUNAS_NUMERICAS]}
    assinaturas = []

    for bloco in ler_em_blocos(arquivo):
        total += len(bloco)
        preenchidos.update(bloco.count().to_dict())

        for coluna in COLUNAS_CATEGORICAS:
            distribuicoes[coluna].update(bloco[coluna].value_counts().to_dict())

        for coluna, valores in extremos.items():
            valores += [bloco[coluna].min(), bloco[coluna].max()]

        assinaturas.append(pd.util.hash_pandas_object(
            bloco.reindex(columns=sorted(bloco.columns)).astype(str), index=False
        ))

    return {
        "total": total,
        "preenchidos": preenchidos,
        "distribuicoes": distribuicoes,
        "extremos": {c: (min(v), max(v)) for c, v in extremos.items()},
        "duplicados": int(pd.concat(assinaturas).duplicated().sum()),
    }


def exibir(resumo):
    total = resumo["total"]
    print(f"Registros: {total:,}")
    print(f"Linhas totalmente repetidas: {resumo['duplicados']:,}")

    print("\nIntervalos (mínimo e máximo)")
    for coluna, (menor, maior) in resumo["extremos"].items():
        print(f"  {coluna:<14} {menor}  a  {maior}")

    print("\nCampos e quantidade de valores ausentes")
    for coluna, quantidade in resumo["preenchidos"].items():
        ausentes = total - quantidade
        print(f"  {coluna:<16} {ausentes:>9,}  ({ausentes / total:.1%})")

    for coluna, contagem in resumo["distribuicoes"].items():
        print(f"\nDistribuição de {coluna}")
        for valor, quantidade in contagem.most_common():
            print(f"  {str(valor):<28} {quantidade:>9,}  ({quantidade / total:.1%})")


if __name__ == "__main__":
    arquivo = localizar_log(sys.argv[1] if len(sys.argv) > 1 else None)
    print(f"Arquivo: {arquivo.name}\n")
    exibir(explorar(arquivo))
