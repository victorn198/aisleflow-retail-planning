# Guia do dashboard AisleFlow

## Por que este case existe

O AisleFlow foi criado para equipes de planejamento de varejo decidirem onde agir antes que ruptura ou excesso apareçam no resultado financeiro. A base Mendeley foi escolhida por combinar transações e estoques licenciados entre lojas, produtos, categorias, divisões e canais, criando um problema real de reconciliação de granularidade.

O [pipeline Python/DuckDB](../pipeline/CONTEXT.md) gera Parquets separados de vendas e estoque. O aplicativo estático em React consulta esses arquivos com DuckDB-WASM. A [projeção dbt](../models/mart_inventory_risk.sql) é separada dessa construção. Comece pelos [dois exemplos de loja–produto](DEMO_GUIDE.md#dois-saldos-duas-decisões).

## Fluxo de uso

1. Abra **Comando Operacional** no início do ciclo.
2. Filtre por **Divisão**, **Loja** ou **Canal**.
3. Consulte **Previsão de Demanda** para entender volume esperado.
4. Use **Risco de Estoque** para separar ruptura de excesso.
5. Compare pares em **Explorador de Lojas e Categorias**.
6. Monte um cenário no **Simulador de Reposição**.
7. Verifique premissas em **Confiança dos Dados**.
8. Use **Restaurar visão operacional** para voltar ao baseline.

## Dicionário de indicadores

| Indicador | Por que foi escolhido | Cálculo e granularidade | Interpretação correta |
|---|---|---|---|
| Vendas líquidas | Mede resultado comercial | Soma do valor de vendas nas linhas transacionais | Vendas registradas, inclusive valores negativos. O mart diário não identifica cada evento original; não é caixa recebido. |
| Unidades vendidas | Liga valor à demanda física | Soma das quantidades | Volume; quantidades negativas podem representar devolução |
| Transações | Mede atividade de compra | Soma da contagem de transações | Frequência, não clientes únicos |
| Margem bruta | Adiciona qualidade econômica | (vendas - COGS) / vendas | Contribuição antes de despesas operacionais |
| Estoque atual | Estabelece oferta disponível | Último estoque por loja-produto | Fotografia local, não disponibilidade de toda a rede |
| Demanda média diária | Normaliza velocidade recente | Unidades com sinal nos últimos 28 dias corridos / 28 | Sinal de planejamento |
| Estoque-alvo | Explicita a premissa | Demanda elegível × 14 dias, arredondada para cima | Meta de cenário, não política oficial |
| Quantidade de reposição | Traduz a diferença em ação candidata | máximo entre alvo - atual e zero | Unidades sugeridas antes de restrições |
| Posições em risco | Prioriza exceções | Loja-produto em ruptura, crítico ou baixo | Quantidade de posições, não de produtos |
| Status de risco | Converte cobertura em estado | Ruptura; menos de 7 dias crítico; menos de 14 baixo; mais de 45 excesso; demais saudável | Saldos desconhecidos ou negativos têm tratamento anterior à regra de cobertura |
| Lojas / Produtos / Linhas | Expõem escopo | Distintos e contagem da fonte | Cobertura dos dados |
| Dias cobertos | Expõe profundidade histórica | Data máxima - mínima + 1 | Horizonte disponível |

Para vendas em 7, 30 ou 90 dias, a comparação usa o período anterior não sobreposto de igual duração, quando disponível. O estoque é uma fotografia; as janelas de vendas não permitem deduzir como o risco de estoque variou no tempo.

**Conferência antes de simular.** Saldo negativo ou zero legado sem evidência não equivale a estoque disponível. Confira a quantidade física antes de usar um número como base de reposição. No [exemplo reproduzível](DEMO_GUIDE.md#dois-saldos-duas-decisões), uma cobertura de 6 unidades só valeria com saldo zero confirmado.

## Página por página

### 1. Comando Operacional

- **Objetivo:** responder o que exige atenção antes da próxima reposição.
- **Cards:** vendas, unidades, transações, margem e posições em risco equilibram demanda, valor, economia e carga de exceções.
- **Pulso de vendas:** detecta picos, sazonalidade, devoluções e quebras.
- **Contribuição por divisão:** mostra onde está a maior exposição.
- **Fila de prioridades:** exibe produto, loja, divisão, estoque atual, alvo, reposição e status.
- **Ação:** encaminhar saldos desconhecidos ou negativos para conferência e avaliar à parte as faltas elegíveis.

### 2. Previsão de Demanda

- **Objetivo:** estimar o volume para os próximos 28 dias.
- **Previsão-base:** projeção pela média recente. Ela superou a tendência linear na próxima data de vendas observada, que nem sempre é o dia seguinte.
- **Demanda por divisão:** localiza concentração.
- **Contexto da previsão:** expõe evidências por categoria.
- **Governança:** a [avaliação da próxima data observada](../public/data/forecast_evaluation.json) e o [teste de 28 dias corridos](../public/data/forecast_horizon28.json) respondem a perguntas diferentes. O segundo favoreceu repetir a semana anterior nas três janelas finais; esse método não foi implantado no painel.
- **Ação:** usar como referência de planejamento, não como intervalo de incerteza ou ordem de compra.

### 3. Risco de Estoque

- **Objetivo:** localizar cobertura insuficiente ou excessiva.
- **Cards:** demanda, oferta e tamanho da fila.
- **Sinal de demanda e estoque:** separa movimento persistente de pico.
- **Exposição por divisão:** mostra concentração do risco.
- **Detalhe:** fornece loja-produto e estado calculado.
- **Ação:** separar falta de item rápido de item lento ou excessivo.

### 4. Explorador de Lojas e Categorias

- **Objetivo:** explicar diferenças da rede.
- **Cards:** evitam ranking unidimensional.
- **Vendas da rede:** mostra comportamento temporal do grupo.
- **Contribuição por loja:** ordena lojas no contexto selecionado.
- **Detalhe por categoria:** sustenta a comparação.
- **Ação:** comparar pares equivalentes de loja e categoria.

### 5. Simulador de Reposição

- **Objetivo:** transformar evidência em cenário transparente.
- **Cards:** estoque atual, posições em risco, unidades sugeridas e vendas expostas.
- **Demanda esperada:** trajetória usada na sugestão.
- **Demanda por canal:** mostra origem do volume.
- **Candidatos à reposição:** lista entradas e resultado da regra.
- **Ação:** confirmar prazo, lote mínimo, nível de serviço, capacidade e orçamento.

### 6. Confiança dos Dados

- **Objetivo:** tornar a recomendação auditável.
- **Cards:** escopo de linhas, lojas, produtos e dias.
- **Volume da fonte:** evidencia lacunas.
- **Cobertura hierárquica:** verifica divisões e categorias.
- **Evidências de qualidade:** mostra as linhas usadas nas regras.
- **Verificação DuckDB-WASM:** lê o mart publicado diretamente.
- **Ação:** rejeitar ou qualificar cenário com chaves, datas ou premissas incompletas.

## Por que o design é mais denso

Planejamento de varejo é gestão de exceções. Cards compactos, filtros persistentes, tabelas informativas, verde contido e estados explícitos favorecem varredura e ação repetida.

## Limites

Prazo de fornecedor, nível de serviço, lote mínimo, restrições de pedido, venda perdida e custo de carregamento não existem. As reposições são cenários e exigem confirmação operacional.
# Interação principal: Simulador de Reposição

Defina prazo de entrega, dias de estoque de segurança e cenário de demanda. As unidades recomendadas usam a mesma fila de risco filtrada exibida abaixo. Revise estoque negativo, estoque-alvo, reposição e status antes de agir; custos e condições ausentes continuam declarados como limitação.

