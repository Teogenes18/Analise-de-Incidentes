import sys
from collections import Counter

import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq

from extracao import PASTA_DADOS, ler_em_blocos, localizar_log
from transformacao import transformar

ARQUIVO_TRATADO = PASTA_DADOS / "eventos.parquet"


def carregar(arquivo, destino=ARQUIVO_TRATADO):
    temporario = destino.with_suffix(".tmp")
    rejeitados = Counter()
    gravador = None
    total = 0

    try:
        for dados in transformar(ler_em_blocos(arquivo), rejeitados):
            tabela = pa.Table.from_pandas(dados, preserve_index=False)
            if gravador is None:
                gravador = pq.ParquetWriter(temporario, tabela.schema)
            gravador.write_table(tabela.cast(gravador.schema))
            total += len(dados)
    finally:
        if gravador:
            gravador.close()

    temporario.replace(destino)
    return total, sum(rejeitados.values())


def ler_eventos(colunas=None, origem=ARQUIVO_TRATADO):
    if not origem.is_file():
        raise FileNotFoundError("Dados tratados não encontrados. Rode: python src/carga.py")
    return pd.read_parquet(origem, columns=colunas)


if __name__ == "__main__":
    arquivo = localizar_log(sys.argv[1] if len(sys.argv) > 1 else None)
    gravados, removidos = carregar(arquivo)
    tamanho_original = arquivo.stat().st_size / 1_000_000
    tamanho_tratado = ARQUIVO_TRATADO.stat().st_size / 1_000_000

    print(f"Origem:  {arquivo.name} ({tamanho_original:.1f} MB)")
    print(f"Destino: {ARQUIVO_TRATADO.name} ({tamanho_tratado:.1f} MB)")
    print(f"Registros gravados: {gravados:,}")
    print(f"Registros removidos: {removidos:,}")
