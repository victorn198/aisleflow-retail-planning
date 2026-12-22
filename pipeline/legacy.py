"""One-time, offline migration of a specific historical release, not a raw-source rebuild."""
from __future__ import annotations

import json
from pathlib import Path
import shutil
from tempfile import TemporaryDirectory

import duckdb

from .inventory import apply_policy, demand_sql
from .products import SALES, RISK, file_hash, refresh_payload, validate

BASE = "d3b7b2a23b37abc2225f5eb9d7e8f74c02db6513"
INPUTS = {SALES:"c00e50ee1cdeb26de33a582367aab1e1c66ff107c55a375f0d04805b47e0af9e",
          RISK:"6a62e203d3dc706a2f6b7a3e830da9b4aff1661a1f168572dc45a92466e85923",
          "dashboard.json":"c80c9ea23a8eeefbb5ad2eaeec370977fc03227acd83e1f53bad4cc507822123"}


def migrate(source, destination):
    source, destination = Path(source), Path(destination)
    actual = {name:file_hash(source/name) for name in INPUTS}
    if actual != INPUTS:
        raise ValueError(f"Expected the three unmodified input artifacts from commit {BASE}")
    destination.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=destination) as temporary:
        stage = Path(temporary)
        shutil.copyfile(source/SALES, stage/SALES)
        with duckdb.connect() as con:
            con.execute("SET threads=1")
            con.read_parquet(str(source/RISK)).create_view("old")
            con.read_parquet(str(source/SALES)).create_view("sales")
            con.execute("CREATE TEMP VIEW demand AS "+demand_sql("sales"))
            con.execute("""CREATE TEMP VIEW positions AS SELECT o.store,o.product_id,o.product_name,o.division,
                d.avg_daily_28,d.avg_daily_prev,d.sales_28,o.on_hand AS reported_on_hand,
                NULL::DATE AS stock_as_of,NULL::BOOLEAN AS inventory_observed,
                CASE WHEN o.on_hand=0 OR o.on_hand IS NULL THEN 'legacy_zero_unverified'
                     ELSE 'legacy_reported' END AS inventory_evidence
                FROM old o JOIN demand d USING(store,product_id)""")
            rows,matched=con.execute("SELECT (SELECT count(*) FROM old), (SELECT count(*) FROM positions)").fetchone()
            if rows!=matched or rows!=50447:
                raise ValueError("Unmatched historical positions; legacy migration is not applicable")
            apply_policy(con)
            con.sql("SELECT * FROM demand_signal ORDER BY store,product_id").write_parquet(str(stage/RISK),compression="zstd")
        payload = json.loads((source/"dashboard.json").read_text(encoding="utf-8"))
        payload["meta"]["source"]="Versioned project marts; upstream attribution: Mendeley Data · CC BY 4.0"
        refresh_payload(stage, payload, {"kind":"reviewed_legacy_migration","source_commit":BASE,
            "input_sha256":actual,"dataset_doi":"10.17632/27x8mjm8k4.1","upstream_raw_verified":False,
            "note":"Sales Parquet unchanged. Recomputed consecutive demand windows from that mart. Supplied nonzero on-hand balances retained; legacy zero cannot distinguish missing from observed. No new raw inventory observations or orders were created."})
        validate(stage, check_forecast=False)
        for name in (SALES, RISK, "dashboard.json","snapshot_provenance.json"):
            (stage/name).replace(destination/name)
