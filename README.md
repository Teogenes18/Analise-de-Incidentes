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
- [x] Transformação (limpeza e validação)
- [x] Carga em arquivos Parquet
- [x] Análises de tráfego, erros, latência e receita
- [x] Análises de segurança e transações
- [x] Painel interativo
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

Transformação, com o relatório de qualidade dos dados:

```bash
python src/transformacao.py
```

Carga, que trata o log e grava o resultado em `dados/eventos.parquet`:

```bash
python src/carga.py
```

Análises de tráfego, erros, latência e receita (depois da carga):

```bash
python src/analises.py
```

Análises de segurança e transações:

```bash
python src/seguranca.py
```

Painel interativo (depois da carga):

```bash
streamlit run src/painel.py
```

O painel abre em `http://localhost:8501` e usa o último log carregado.

## Regras de transformação

São removidos os registros com campo obrigatório ausente ou ilegível, nível
desconhecido, status HTTP inválido, duração ou valor negativo, valor de pedido
fora de uma compra, compra sem `order_id` e registros repetidos.

| Coluna criada | Significado |
|---|---|
| `janela` | Intervalo de 5 minutos do evento |
| `rota_base` | Rota sem os parâmetros da URL |
| `erro_servidor` | Status 500 ou maior |
| `erro_cliente` | Status de 400 a 499 |
| `mede_latencia` | Falso para `checkout_received` e `checkout_started`, que têm duração 0 |

## Critérios das análises

| Indicador | Critério |
|---|---|
| Pico ou queda de tráfego | Eventos por minuto 30% acima ou abaixo da mediana |
| Degradação | p95 da janela acima do dobro do p95 normal do serviço (mediana das janelas) |
| Receita | Soma de `order_value` das compras concluídas, um registro por `order_id` |
| Receita perdida (estimativa) | Pedidos com falha no pagamento × ticket médio |
| Atacante | IP que aparece em eventos do `waf-edge` |
| Tipo de ataque | `sqlmap` no user agent: SQL injection; rota com `..`: path traversal; `/auth/login`: força bruta |
| Desfecho do pedido | Concluído, falha no pagamento ou recusado por falta de estoque, a partir dos eventos de cada `order_id` |
