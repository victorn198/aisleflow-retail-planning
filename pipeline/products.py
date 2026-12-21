"""Agreement between the versioned browser payload and its two distinct fact grains."""
from __future__ import annotations

import hashlib
import json
from datetime import date
from math import isclose, isfinite
from pathlib import Path

import duckdb

SALES = "mart_sales_daily.parquet"
RISK = "mart_inventory_risk.parquet"
STATUS = ("Out of stock", "Critical", "Low stock", "Excess", "Healthy", "Review data", "Unknown inventory")
PAGES = {"command", "forecast", "risk", "explorer", "replenishment", "trust"}
AT_RISK = "('Out of stock','Critical','Low stock')"


def file_hash(path):
    digest = hashlib.sha256()
    with Path(path).open("rb") as source:
        for block in iter(lambda: source.read(1024*1024), b""):
            digest.update(block)
    return digest.hexdigest()


def write_json(path, doc):
    Path(path).write_text(json.dumps(doc, ensure_ascii=False, indent=2, default=str, allow_nan=False)+"\n", encoding="utf-8")


def records(conn, sql):
    cursor = conn.execute(sql)
    names = [x[0] for x in cursor.description]
    return [dict(zip(names,row,strict=True)) for row in cursor.fetchall()]


def register(conn, directory):
    for name, file in (("shipped_sales",SALES), ("shipped_risk",RISK)):
        conn.read_parquet(str(Path(directory)/file)).create_view(name)


def summary(conn):
    sales = records(conn, """SELECT count(*) AS rows,count(DISTINCT store) stores,count(DISTINCT product_id) sku,
       date_diff('day',min(sale_date),max(sale_date))+1 coverage,
       sum(sales_amount) sales,sum(units) units,sum(transactions) tx,
       (sum(sales_amount)-sum(cogs))/nullif(sum(sales_amount),0) AS margin
       FROM shipped_sales""")[0]
    inv = records(conn, f"""SELECT sum(on_hand) stock, sum(reorder_qty) reorder,
       count(*) FILTER (WHERE risk_status IN {AT_RISK}) risk FROM shipped_risk""")[0]
    return {**sales,**inv}


def refresh_payload(directory, payload, provenance):
    directory = Path(directory)
    with duckdb.connect() as con:
        con.execute("SET threads=1")
        register(con, directory)
        sums = summary(con)
        priorities = records(con, """SELECT product_name AS product,store,division,
           on_hand,target_stock,reorder_qty,risk_status AS status FROM shipped_risk
           WHERE risk_status IN ('Out of stock','Critical','Low stock')
           ORDER BY CASE risk_status WHEN 'Out of stock' THEN 1 WHEN 'Critical' THEN 2 ELSE 3 END,
                    reorder_qty DESC,store,product_id LIMIT 30""")
        counts = records(con,"SELECT risk_status AS status,count(*) AS positions FROM shipped_risk GROUP BY 1 ORDER BY 1")
    payload["meta"].update({"rows":sums["rows"],"rowsGrain":"daily sales mart","provenance":"snapshot_provenance.json"})
    for page in payload["pages"]:
        for metric in page["metrics"]:
            metric["value"] = sums[metric["id"]]
            # These payloads span the whole available history; no equal-length prior window exists.
            metric["previous"] = None
            if metric["id"]=="stock":
                metric["label"]={"en":"Reported on-hand (net)","pt":"Saldo informado (líquido)"}
            if metric["id"]=="rows":
                metric["label"]={"en":"Daily sales rows","pt":"Linhas de vendas diárias"}
        if page["id"] in {"command","risk","replenishment"}:
            page["detail"]=priorities
        if page["id"]=="trust":
            page["detail"]=counts
    write_json(directory/"dashboard.json",payload)
    write_json(directory/"snapshot_provenance.json",{**provenance, "risk_status_counts":counts,
         "sales_mart_rows":sums["rows"],"inventory_positions":sum(x["positions"] for x in counts),
         "output_sha256":{f:file_hash(directory/f) for f in (SALES,RISK,"dashboard.json")}})


def validate(directory, *, check_forecast=True):
    directory = Path(directory)
    payload=json.loads((directory/"dashboard.json").read_text(encoding="utf-8"))
    proof=json.loads((directory/"snapshot_provenance.json").read_text(encoding="utf-8"))
    if proof.get("kind") not in {"provided_csv_build","reviewed_legacy_migration"}:
        raise ValueError("Unrecognized public snapshot provenance")
    if proof.get("output_sha256") != {f:file_hash(directory/f) for f in (SALES,RISK,"dashboard.json")}:
        raise ValueError("Snapshot product hashes differ from provenance")
    pages=payload["pages"]
    if len(pages)!=len(PAGES) or {p["id"] for p in pages}!=PAGES:
        raise ValueError("Dashboard pages do not match the published contract")
    with duckdb.connect() as con:
        con.execute("SET threads=1")
        register(con,directory)
        sums=summary(con)
        if sums["rows"]<=0 or payload["meta"]["rows"] != sums["rows"] or proof["sales_mart_rows"] != sums["rows"]:
            raise ValueError("Wrong or empty published sales grain")
        if con.execute("""SELECT count(*)-count(DISTINCT(sale_date,division,store,channel,product_id))+
                        count(*) FILTER(WHERE sale_date IS NULL OR division IS NULL OR store IS NULL OR channel IS NULL OR product_id IS NULL)
                        FROM shipped_sales""").fetchone()[0]:
            raise ValueError("Missing or duplicate daily sales key")
        stats=con.execute("""SELECT count(*), count(DISTINCT(store,product_id)),
            count(*) FILTER(WHERE store IS NULL OR product_id IS NULL OR risk_status NOT IN ? OR risk_status IS NULL),
            count(*) FILTER(WHERE risk_status IN ('Unknown inventory','Review data') AND
                                      (target_stock IS NOT NULL OR reorder_qty IS NOT NULL)),
            count(*) FILTER(WHERE risk_status NOT IN ('Unknown inventory','Review data') AND
                       (on_hand IS NULL OR on_hand<0 OR avg_daily_28<0 OR
                        target_stock IS DISTINCT FROM ceil(avg_daily_28*14) OR
                        reorder_qty IS DISTINCT FROM greatest(target_stock-on_hand,0)))
            FROM shipped_risk""", [list(STATUS)]).fetchone()
        counts=records(con,"SELECT risk_status AS status,count(*) AS positions FROM shipped_risk GROUP BY 1 ORDER BY 1")
        if counts!=proof["risk_status_counts"]:
            raise ValueError("Risk status counts differ from provenance")
        if not stats[0] or stats[0]!=stats[1] or stats[0]!=proof["inventory_positions"] or any(stats[2:]):
            raise ValueError("Invalid inventory grain, coverage or replenishment rule")
    for page in pages:
        for metric in page["metrics"]:
            expected=sums[metric["id"]]; actual=metric["value"]
            if metric["previous"] is not None or ((expected is None)!=(actual is None)) or (
                expected is not None and not isclose(actual,expected,abs_tol=1e-6,rel_tol=1e-10)):
                raise ValueError(f"Incorrect full-history metric: {metric['id']}")
    if check_forecast:
        validate_forecasts(directory, file_hash(directory/SALES))
    return sums


def validate_forecasts(directory, sales_sha):
    """A good historical run against another snapshot is not current evidence."""
    for name in ("forecast_evaluation.json","forecast_horizon28.json"):
        evidence=json.loads((Path(directory)/name).read_text(encoding="utf-8"))
        if evidence.get("source_sales_sha256")!=sales_sha:
            raise ValueError(f"{name} is missing or stale for the shipped sales mart")
        if name=="forecast_evaluation.json":
            if evidence.get("split")!="rolling_origin" or evidence.get("holdout_observations",0)<=0:
                raise ValueError("Missing temporal forecast evidence")
            for model in ("baseline","candidate"):
                if not all(isfinite(evidence[model][key]) and evidence[model][key]>=0 for key in ("wape","rmse")):
                    raise ValueError("Invalid forecast evidence")
        else:
            horizon=evidence.get("horizon_days")
            folds=evidence.get("folds",[])
            if horizon!=28 or not folds or len(folds)!=evidence.get("origins"):
                raise ValueError("Incomplete planning-horizon evidence")
            for fold in folds:
                start,end=(date.fromisoformat(fold[key]) for key in ("first_day","last_day"))
                if end<start or (end-start).days+1!=horizon or date.fromisoformat(fold["origin"])>=start:
                    raise ValueError("Invalid 28-day planning fold")
            for phase in ("development","holdout"):
                n=sum(fold["phase"]==phase for fold in folds)
                if not n or n!=evidence.get(phase+"_origins"):
                    raise ValueError("Incomplete forecast development/holdout split")
                for model in ("moving_average_28d","seasonal_naive_7d"):
                    score=evidence[phase][model]
                    if score["days"]!=n*horizon or not all(isfinite(score[key]) and score[key]>=0
                           for key in ("mae_units","rmse_units")):
                        raise ValueError("Invalid planning-horizon scores")
            if evidence["selected_on_development"] not in evidence["development"]:
                raise ValueError("Selected planning model was not evaluated")
