"""Replay published guide examples against the immutable, public input marts."""
import json
from pathlib import Path

import duckdb

DATA = Path(__file__).resolve().parents[1] / "public" / "data"


def test_sales_example_and_gross_margin():
    q = duckdb.connect().from_parquet(str(DATA / "mart_sales_daily.parquet"))
    s, c, rows, dates, stores, skus = q.filter("sale_date between DATE '2026-03-26' and DATE '2026-04-24'").aggregate(
        "round(sum(sales_amount),2), round(sum(cogs),2), count(*), count(distinct sale_date), count(distinct store), count(distinct product_id)"
    ).fetchone()
    assert (float(s), float(c), rows, dates, stores, skus) == (659112.86, 382558.68, 8811, 30, 40, 1538)
    assert round(100 * (s-c) / s, 2) == 41.96


def test_reorder_example_and_exclusions():
    q = duckdb.connect().from_parquet(str(DATA / "mart_inventory_risk.parquet"))
    row = q.filter("store='STR-1080' and product_id='PROD-100805'").project("on_hand, avg_daily_28, target_stock, reorder_qty").fetchone()
    assert row == (1, 11/28, 6, 5)
    assert q.aggregate("count(*), sum(reorder_qty), count(*) filter (where reorder_qty > 0), count(*) filter (where risk_status='Unknown inventory'), count(*) filter (where risk_status='Review data')").fetchone() == (50447, 138, 102, 10183, 699)


def test_forecast_example():
    result = json.loads((DATA / "forecast_evaluation.json").read_text())
    assert result["holdout_observations"] == 270
    assert round(result["baseline"]["rmse"],2) == 280.01
    assert round(result["candidate"]["rmse"],2) == 280.84
    assert round(100*result["candidate_improvement"],2) == -0.29
