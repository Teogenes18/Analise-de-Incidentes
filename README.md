# Análise de Incidentes

Sistema de Apoio à Decisão (SAD) para identificar incidentes nos logs de um
e-commerce simulado e apresentar as evidências encontradas.

Os logs são gerados no [LogLab](https://assi.joseolinda.com.br).
A chave que utilizei para gerar o log foi a minha matrícula.

## Perguntas que o sistema responde

| Tema | Pergunta |
|---|---|
| Tráfego e erros | Quando e em quais serviços houve picos e falhas? |
| Latência | Quais serviços degradaram, e em que janelas? (p50, p95, p99) |
| Transações | O que aconteceu em cada compra, seguindo o `trace_id`? Qual foi a receita? |
| Segurança | Houve tentativas de ataque? De quais IPs e em quais rotas? |
| Incidentes | O que aconteceu, qual a evidência e o que fazer? |

## Etapas

- [x] Estrutura do projeto
- [x] Extração e exploração dos logs
- [ ] Transformação (limpeza e validação)
- [ ] Carga em arquivos Parquet
- [ ] Análises de tráfego, erros, latência e receita
- [ ] Análises de segurança e transações
- [ ] Painel interativo
- [ ] Teste com 2 milhões de registros e relatório de incidentes

## Tecnologias

Python, pandas (ETL e análises), Parquet (armazenamento, sem banco de dados),
Streamlit e Plotly (painel).

## Como preparar o ambiente

```bash
pip install -r requirements.txt
```

No LogLab, gere os logs no formato **JSON Lines** com compressão **Gzip** e
salve o arquivo na pasta `dados/`. Os logs não são enviados ao GitHub.

## Como executar

Exploração inicial do log:

```bash
python src/exploracao.py
```

Se houver mais de um log em `dados/`, informe qual usar:

```bash
python src/exploracao.py dados/nome_do_arquivo.jsonl.gz
```
