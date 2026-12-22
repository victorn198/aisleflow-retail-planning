# Leitura analítica do AisleFlow

Snapshot: 01/06/2025 a 24/04/2026. Os marts completos contêm 123.928 linhas de vendas e 50.447 linhas de risco por loja-produto.

## Resposta executiva

Nos últimos 30 dias, as vendas líquidas foram de US$ 659.113, queda de 37,4% contra US$ 1.053.127 nos 30 dias anteriores. Unidades caíram 34,6% e transações 34,8%, enquanto a margem bruta permaneceu praticamente estável: 41,96% contra 41,84%. Nesta amostra, a queda é principalmente de volume, não um colapso da taxa de margem.

Todas as divisões caíram: Scholar Footwear -39,0%, Femme Footwear -32,9% e Junior Apparel -40,7%. Scholar Footwear respondeu por US$ 275.829 da queda total de US$ 394.014 por ser a maior divisão. A quantidade de produtos com vendas também caiu de 1.841 para 1.538 (-16,5%), indicando menor amplitude do sortimento ativo junto da redução de demanda.

No histórico completo, Scholar Footwear gera US$ 7,34 milhões, 70,0% das vendas modeladas. Essa concentração explica por que seu movimento absoluto domina o resultado da rede, mas a queda generalizada mostra que o problema não está restrito a ela.

## Decisão de estoque

Das 50.447 posições loja–produto, **10.183 têm estoque desconhecido**: a versão antiga não distinguia saldo ausente de zero observado. Outras **699 exigem conferência** por apresentarem saldo conhecido ou demanda atual negativos. Nenhum desses dois grupos recebe quantidade de reposição. Entre as posições elegíveis, **102** apresentam déficit de cobertura de 14 dias (**138 unidades no cenário**): 84 posições com estoque baixo somam 87 unidades; 18 críticas somam 51. A fotografia não confirma nenhuma ruptura. Essas quantidades não representam vendas, economia nem pedidos.

Há 260 posições com pelo menos um indicador negativo: unidades diárias no período atual ou anterior, ou valor das vendas recentes. Esse diagnóstico não representa outras 260 posições a somar à fila. O mart de vendas tem 5.827 linhas com vendas, unidades ou custo negativos; a fonte não identifica cada ocorrência como devolução ou ajuste. [Auditoria](DATA_AUDIT.md) · [Migração e limites da fotografia de estoque](SNAPSHOT_REBUILD.md).

## Decisão de previsão

Há 326 datas com vendas observadas em 328 dias corridos; não há registros em 27/11/2025 e 25/12/2025. Na [avaliação da próxima data observada](../public/data/forecast_evaluation.json), a média móvel de 28 dias superou a tendência linear nas 270 observações de teste (RMSE de 280,01 contra 280,84 unidades; WAPE de 47,3% contra 49,3%).

O [teste da rede para horizontes de 28 dias corridos](../public/data/forecast_horizon28.json) responde a outra pergunta. Repetir a semana anterior, método selecionado na fase de desenvolvimento, obteve WAPE de 36,43% contra 46,16% da média móvel nas três janelas finais. O método não foi implantado: são resultados retrospectivos da rede, não uma validação por loja ou produto.

## Sequência recomendada de ação

1. Diagnosticar a queda generalizada de volume por loja, canal e sortimento ativo antes de alterar margem ou política de preço.
2. Confirmar saldos desconhecidos por contagem física, reconciliar os negativos separadamente e só então avaliar o déficit de cobertura.
3. Analisar estoque excessivo separadamente do risco de nível de serviço; não usar um único total para as duas decisões.
4. Priorizar Scholar Footwear pelo impacto absoluto, preservando as taxas específicas de cada divisão.
5. Usar a previsão de média móvel de 28 dias como sinal de planejamento, não como pedido automático.
6. Resolver a semântica de devoluções/ajustes e os registros de demanda negativa antes de definir limites de reposição em produção.

## Limitações

Prazo de fornecedor, nível de serviço, pedido mínimo, custo de estoque, vendas perdidas e histórico de pedidos não existem na fonte. As quantidades de reposição e os cenários exigem confirmação operacional. As vendas representam o dataset fornecido, não uma varejista ao vivo.
