from pathlib import Path

import pandas as pd

PASTA_DADOS = Path(__file__).resolve().parent.parent / "dados"
TAMANHO_BLOCO = 100_000


def localizar_log(caminho=None):
    if caminho:
        arquivo = Path(caminho)
        if not arquivo.is_file():
            raise FileNotFoundError(f"Arquivo não encontrado: {arquivo}")
        return arquivo

    logs = sorted([*PASTA_DADOS.glob("*.jsonl"), *PASTA_DADOS.glob("*.jsonl.gz")])
    if not logs:
        raise FileNotFoundError(f"Nenhum arquivo .jsonl ou .jsonl.gz em {PASTA_DADOS}")
    if len(logs) > 1:
        nomes = ", ".join(log.name for log in logs)
        raise ValueError(f"Há mais de um log em dados/ ({nomes}). Informe qual usar.")
    return logs[0]


def ler_em_blocos(arquivo, tamanho=TAMANHO_BLOCO):
    with pd.read_json(
        arquivo, lines=True, chunksize=tamanho, dtype=False, convert_dates=False
    ) as leitor:
        yield from leitor
