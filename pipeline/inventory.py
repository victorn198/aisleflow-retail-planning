"""The raw rebuild and the reviewed legacy migration share these scenario rules."""
from __future__ import annotations


def demand_sql(sales: str) -> str:
    # Both named relations are internal views. Periods are contiguous calendar days.
    return f"""WITH b AS (SELECT max(sale_date) d FROM {sales})
        SELECT store, product_id,
          coalesce(sum(units) FILTER (WHERE sale_date BETWEEN d-27 AND d),0)/28.0 AS avg_daily_28,
          coalesce(sum(units) FILTER (WHERE sale_date BETWEEN d-55 AND d-28),0)/28.0 AS avg_daily_prev,
          coalesce(sum(sales_amount) FILTER (WHERE sale_date BETWEEN d-27 AND d),0) AS sales_28
        FROM {sales}, b GROUP BY store,product_id"""


def apply_policy(con):
    # 'positions' contains one row per store/product. Preserve reported values for audit.
    con.execute("""CREATE OR REPLACE TABLE demand_signal AS
       WITH classified AS (
         SELECT *, CASE WHEN inventory_evidence IN ('missing','legacy_zero_unverified')
                        THEN NULL ELSE reported_on_hand END AS on_hand
         FROM positions
       ), states AS (
         SELECT *, CASE
           WHEN on_hand IS NULL THEN 'Unknown inventory'
           WHEN on_hand < 0 OR avg_daily_28 < 0 THEN 'Review data'
           WHEN on_hand=0 AND avg_daily_28>0 THEN 'Out of stock'
           WHEN on_hand<avg_daily_28*7 THEN 'Critical'
           WHEN on_hand<avg_daily_28*14 THEN 'Low stock'
           WHEN on_hand>avg_daily_28*45 THEN 'Excess' ELSE 'Healthy' END AS risk_status
         FROM classified
       ), targets AS (
         SELECT *, CASE WHEN risk_status NOT IN ('Unknown inventory','Review data')
                        THEN ceil(avg_daily_28*14) END AS target_stock FROM states
       )
       SELECT *, CASE WHEN target_stock IS NOT NULL THEN greatest(target_stock-on_hand,0) END AS reorder_qty
       FROM targets ORDER BY store, product_id""")


def raw_positions(con):
    # Ignore inventory observations after the latest sales date. Tied contradictory balances
    # do not have a deterministic latest value; require the upstream publisher to resolve them.
    con.execute("""CREATE TEMP TABLE current_candidates AS SELECT * FROM inventory
       WHERE end_date <= (SELECT max(sale_date) FROM sales)
       QUALIFY dense_rank() OVER (PARTITION BY store,product_id
                                  ORDER BY end_date DESC, start_date DESC NULLS LAST)=1""")
    conflicts = con.execute("""SELECT count(*) FROM (
      SELECT store,product_id FROM current_candidates GROUP BY ALL
      HAVING count(DISTINCT on_hand)>1 OR (count(on_hand)>0 AND count(on_hand)<count(*)))""").fetchone()[0]
    if conflicts:
        raise ValueError(f"{conflicts} store/product positions have conflicting balances at the same latest date")
    con.execute("""CREATE TABLE inventory_current AS SELECT store,product_id,min(product_name) product_name,
       min(division) division,min(on_hand) on_hand, max(end_date) stock_as_of
       FROM current_candidates GROUP BY store,product_id""")
    con.execute("CREATE TEMP VIEW demand AS "+demand_sql("sales"))
    con.execute("""CREATE TEMP VIEW positions AS WITH labels AS (
        SELECT store,product_id,min(product_name) AS product_name,min(division) AS division
        FROM sales GROUP BY store,product_id)
        SELECT coalesce(d.store,i.store) store,coalesce(d.product_id,i.product_id) product_id,
               coalesce(i.product_name,l.product_name) product_name,coalesce(i.division,l.division) division,
               coalesce(d.avg_daily_28,0) avg_daily_28,coalesce(d.avg_daily_prev,0) avg_daily_prev,
               coalesce(d.sales_28,0) sales_28,i.on_hand AS reported_on_hand,i.stock_as_of,
               i.on_hand IS NOT NULL AS inventory_observed,
               CASE WHEN i.on_hand IS NULL THEN 'missing' ELSE 'observed' END AS inventory_evidence
        FROM demand d FULL OUTER JOIN inventory_current i USING(store,product_id)
        LEFT JOIN labels l ON l.store=d.store AND l.product_id=d.product_id""")
    apply_policy(con)
