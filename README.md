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

## Relatório de incidentes

Resultado da análise do log de **2 milhões de registros**, de 07/12/2026 00:00
a 09/12/2026 06:59 (UTC), cerca de 55 horas. Nenhum registro foi removido na
validação. O log de 100 mil, que cobre as primeiras 3h25, mostra os mesmos
padrões.

### Visão geral

| Indicador | Valor |
|---|---|
| Eventos analisados | 2.000.000 |
| Taxa de erro de servidor (5xx) | 1,53% |
| Taxa de erro de cliente (4xx) | 6,20% |
| Pedidos concluídos | 215.209 |
| Receita | R$ 199.832.179,18 |
| Ticket médio | R$ 928,55 |
| Pedidos com falha no pagamento | 9.955 |
| Pedidos recusados por falta de estoque | 2.657 |

### Incidentes encontrados

| # | Incidente | Ocorrências | Duração de cada | Evidência | Impacto |
|---|---|---|---|---|---|
| 1 | **Lentidão e timeouts no gateway de pagamento** | 92 | 5 a 10 min, a cada 35 min | p95 do `payment-gateway` sobe de 438 ms para até 4.621 ms, com 4.729 erros (`payment_gateway_timeout` e `circuit_breaker_open`). O `checkout-service` degrada junto: p95 de 625 ms para até 4.878 ms | Cerca de 670 min afetados e perda estimada de **R$ 4,29 milhões** em pedidos com falha no pagamento |
| 2 | **Perda de conexão com o banco do catálogo** | 70 | 5 a 10 min, a cada 45 min | p95 do `catalog-api` sobe de 92 ms para até 2.574 ms, com 4.181 respostas 503 (`database_connection_timeout`) | Cerca de 560 min com o catálogo indisponível ou lento |
| 3 | **Queda de tráfego durante o incidente 1** | 110 janelas | Junto do incidente 1 | Todas as 110 janelas de queda caem dentro das janelas de pagamento degradado (que são 134). O volume chega a 174 eventos por minuto | Menos pedidos processados |
| 4 | **Ataques ao login e à aplicação** | 4 IPs | Todo o período | Ver a tabela abaixo | Nenhum login com sucesso e nenhum acesso fora do WAF |

O incidente 1 é o mais grave: além de gerar pedidos perdidos, derruba o volume de
tráfego de todos os serviços enquanto dura.

Também há um padrão normal: o tráfego sobe cerca de 50% entre 09h e 22h (UTC),
de aproximadamente 540 para 810 eventos por minuto. Por isso as quedas e picos são
comparados com o volume esperado da hora, e não com uma média geral.

### Ataques

| IP | País | Tipo | Requisições | Pico por minuto | Resultado |
|---|---|---|---|---|---|
| 203.0.113.203 | DE | SQL injection (`sqlmap`) | 22.963 | 139 | 100% bloqueado pelo WAF |
| 203.0.113.204 | BR | Path traversal (`/etc/passwd`) | 23.044 | 143 | 100% bloqueado pelo WAF |
| 203.0.113.202 | NL | Password spraying no login | 23.003 | 145 | 15.667 falhas de login, 7.336 bloqueios por limite de taxa, 20.151 usuários testados |
| 203.0.113.201 | US | Força bruta no login | 22.936 | 147 | 15.571 falhas de login, 7.365 bloqueios por limite de taxa, 1 usuário visado |

Esses dois IPs de login respondem por **92,7% das falhas de autenticação** (31.238
de 33.693). As outras 2.455 vêm de 533 IPs diferentes, ou seja, erros normais de
usuários. Os ataques parecem independentes das degradações: os ritmos são
diferentes e nenhum deles teve sucesso.

### Ações recomendadas, em ordem de prioridade

1. **Pagamento (crítico):** acionar o provedor de pagamento, revisar o timeout e o
   circuit breaker do checkout e ter um provedor de contingência.
2. **Banco do catálogo (alto):** verificar o pool de conexões e a capacidade do
   banco, e usar cache nas consultas de leitura do catálogo.
3. **Password spraying:** bloquear o IP, exigir MFA, limitar tentativas por IP e
   avisar as contas visadas.
4. **Força bruta, SQL injection e path traversal:** bloquear os IPs na borda,
   manter as regras do WAF e revisar o uso de consultas parametrizadas e a rota de
   arquivos estáticos.

### Limitações

- Os dados são sintéticos, e o país dos IPs não representa geolocalização real.
- A perda de receita é uma **estimativa**: pedidos com falha no pagamento vezes o
  ticket médio, supondo que todos seriam concluídos.
- As análises usam janelas de 5 minutos, então incidentes mais curtos aparecem
  com a duração da janela.
- A mudança de nível do tráfego às 09h e às 22h aparece como 4 "picos" nas bordas,
  que não são incidentes.

## Etapas

- [x] Estrutura do projeto
- [x] Extração e exploração dos logs
- [x] Transformação (limpeza e validação)
- [x] Carga em arquivos Parquet
- [x] Análises de tráfego, erros, latência e receita
- [x] Análises de segurança e transações
- [x] Painel interativo
- [x] Teste com 2 milhões de registros e relatório de incidentes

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

> **Atenção:** `exploracao.py`, `transformacao.py` e `carga.py` leem o log
> bruto. Se houver mais de um log em `dados/`, é obrigatório informar o caminho
> do arquivo que será usado, senão o script para com o erro "Há mais de um log
> em `dados/`". Os demais scripts leem `dados/eventos.parquet` e não precisam do
> caminho. Para trocar de log, rode a carga de novo com o outro arquivo, pois
> ela sobrescreve o Parquet.

Exploração inicial do log (informe o caminho do log):

```bash
python src/exploracao.py dados/nome_do_arquivo.jsonl.gz
```

Com um único log em `dados/`, o caminho pode ser omitido.

Transformação, com o relatório de qualidade dos dados:

```bash
python src/transformacao.py dados/nome_do_arquivo.jsonl.gz
```

Carga, que trata o log e grava o resultado em `dados/eventos.parquet`:

```bash
python src/carga.py dados/nome_do_arquivo.jsonl.gz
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

Para o modo escuro, abra o menu de três pontos no canto superior direito, vá em
**Settings** e escolha **Dark** em *Theme* (ou *Use system setting* para seguir
o tema do sistema). Os gráficos acompanham o tema escolhido.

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
| Pico ou queda de tráfego | Eventos por minuto 30% acima ou abaixo da mediana móvel de 13 janelas (cerca de 1 hora), que acompanha mudanças de nível como o horário comercial |
| Degradação | p95 da janela acima do dobro do p95 normal do serviço (mediana das janelas) |
| Receita | Soma de `order_value` das compras concluídas, um registro por `order_id` |
| Receita perdida (estimativa) | Pedidos com falha no pagamento × ticket médio |
| Atacante | IP que aparece em eventos do `waf-edge` |
| Tipo de ataque | `sqlmap` no user agent: SQL injection; rota com `..`: path traversal; `/auth/login`: força bruta |
| Desfecho do pedido | Concluído, falha no pagamento ou recusado por falta de estoque, a partir dos eventos de cada `order_id` |

## Estrutura do projeto

| Arquivo | Função |
|---|---|
| `src/extracao.py` | Localiza e lê o log em blocos |
| `src/exploracao.py` | Exploração inicial dos campos |
| `src/transformacao.py` | Tipos, validação e colunas novas |
| `src/carga.py` | Grava os dados tratados em Parquet |
| `src/analises.py` | Tráfego, erros, latência e receita |
| `src/seguranca.py` | Ataques, login, funil e transações |
| `src/incidentes.py` | Lista de incidentes, impacto e ações |
| `src/graficos.py` | Gráficos do painel |
| `src/painel.py` | Painel interativo |
