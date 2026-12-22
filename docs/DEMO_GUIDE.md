# AisleFlow | two inventory decisions in one minute

[Open the dashboard](https://aisleflow-retail-planning.pages.dev/) · [Português](#dois-saldos-duas-decisões)

## Two positions, two actions

Start on **Operations Command** for the sales trend, then switch to **Inventory Risk**. Do not treat the time window selected for sales as a new inventory count: there is one store–product stock snapshot. Compare these two rows of the [published inventory mart](../public/data/mart_inventory_risk.parquet):

| Store / SKU | What the snapshot says | What the planner should do |
| --- | --- | --- |
| STR-1075 / PROD-100439 | On hand **−7**, average daily demand over 28 days **0**. | Reconcile the count or posting first. A negative balance is an exception; it does not establish that seven units should be ordered. |
| STR-1235 / PROD-100804 | The legacy snapshot reported **0**; a physical zero is **not confirmed**. Average daily demand was **11 ÷ 28 ≈ 0.393** units. | Confirm stock first. **Only if on-hand is actually zero**, 14 days at that rate would require **5.5**, or **6 whole units**. This is conditional math, not an order recommendation. |

**Try a different assumption.** Open **Replenishment Simulator** and change a coverage or demand input. The scenario changes; the observed stock does not. The published source provides neither supplier lead times, minimum order quantities nor service targets. There is no measured saving or recorded stockout avoided.

## Dois saldos, duas decisões

Abra **Comando Operacional** para ver o período de vendas. Em **Risco de Estoque**, o saldo vem de uma fotografia por loja e produto, não de uma nova contagem para cada período.

- **STR-1075 / PROD-100439:** há **−7** unidades registradas e a média de demanda dos 28 dias é **zero**. A ação é conferir contagem ou lançamento. Saldo negativo, sozinho, não justifica comprar sete unidades.
- **STR-1235 / PROD-100804:** o saldo legado aparecia como **zero**, mas não há confirmação da contagem. A média diária é **11 ÷ 28 ≈ 0,393** unidade. **Somente se o saldo físico for zero**, 14 dias nesse ritmo exigiriam **5,5**, arredondados para **6 unidades inteiras**. Primeiro confira o estoque; não há um pedido aprovado.

No **Simulador de Reposição**, varie a cobertura ou a demanda. Muda a simulação, não o estoque contado. A base não comprova economia nem ruptura evitada.

## Verify both rows locally

From the repository root, use DuckDB to inspect the checked-in snapshot; neither the original CSVs nor the live dashboard is required:

```sql
SELECT store, product_id, reported_on_hand, on_hand, avg_daily_28,
       avg_daily_28 * 14 AS units_for_14_days
FROM read_parquet('public/data/mart_inventory_risk.parquet')
WHERE (store, product_id) IN
      (('STR-1075', 'PROD-100439'), ('STR-1235', 'PROD-100804'))
ORDER BY store, product_id;
```

For the sales comparison, interpretation and forecast checks: [English readout](ANALYSIS_READOUT.md) · [Leitura em português](ANALYSIS_READOUT.pt-BR.md).
