import csv
import hashlib
import json
from datetime import date,timedelta
from io import BytesIO
from pathlib import Path
import subprocess
import sys
import zipfile

import duckdb
import pytest

from pipeline import __main__ as cli
from pipeline.products import validate, validate_forecasts

ROOT=Path(__file__).resolve().parents[1]
SD=["Transaction Date","Sales Type","Is Return","Supplier","Product No","Product Description",
    "Product Division","Product Category","Product Subcategory","Product Segment","Store","Sales Channel",
    "Qty Sold","Sales Amount","Cogs","Number of Transactions"]
ID=["Start Date","End Date","Stock Status","Supplier","Product No","Product Description","Product Division",
    "Product Category","Product Subcategory","Product Segment","Store","Store Type","Sales Channel",
    "Qty on hand","Stocks Selling Amount","Cost of Stocks"]


def write_csv(path,columns,rows):
    with path.open("w",newline="",encoding="utf-8") as f:
        out=csv.writer(f);out.writerow(columns);out.writerows(rows)


def fixture(tmp):
    end=date(2025,3,31)
    history=[]
    def sale(key,ago,units):
        history.append([end-timedelta(days=ago),"regular","false","supply",key,key,
                        "div","cat","sub","seg","shop","shop",units,10*units,4*units,1])
    for key in ("observed-zero","absent","debt","negative-demand","idle","later"):
        sale(key,0, -14 if key=="negative-demand" else 0 if key=="idle" else 28)
    for ago,units in [(56,100),(55,4),(28,10),(27,7)]:
        sale("observed-zero",ago,units)
    def stock(key,onhand,ago=0):
        day=end-timedelta(days=ago)
        return [day,day,"stock","supply",key,key,"div","cat","sub","seg","shop","shop","shop",onhand,0,0]
    inv=[stock("observed-zero",0),stock("observed-zero",99,2),stock("later",2,-1),
         stock("debt",-2),stock("negative-demand",20),stock("idle",0),stock("inventory-only",5)]
    write_csv(tmp/"sales.csv",SD,history);write_csv(tmp/"stock.csv",ID,inv)
    return inv


def launch(*args):
    return subprocess.run([sys.executable,"-m","pipeline",*map(str,args)],cwd=ROOT,capture_output=True,text=True)


def test_true_csv_build_uses_observed_stock_and_adjacent_windows(tmp_path):
    inv=fixture(tmp_path)
    out=tmp_path/"workspace"; args=("build","--sales",tmp_path/"sales.csv","--inventory",tmp_path/"stock.csv","--workspace",out)
    command=launch(*args)
    assert command.returncode==0,command.stderr
    products=out/"public/data"
    with duckdb.connect() as con:
        con.read_parquet(str(products/"mart_inventory_risk.parquet")).create_view("risk")
        rows={r[0]:r[1:] for r in con.execute("""select product_id, risk_status, inventory_observed,
             on_hand, target_stock,reorder_qty from risk""").fetchall()}
        assert rows["observed-zero"]==("Out of stock",True,0,18,18)
        assert rows["absent"]==rows["later"]==("Unknown inventory",False,None,None,None)
        assert rows["idle"]==("Healthy",True,0,0,0)
        assert rows["inventory-only"]==("Excess",True,5,0,0)
        assert rows["debt"]==("Review data",True,-2,None,None)
        assert rows["negative-demand"]==("Review data",True,20,None,None)
        old,now=con.execute("SELECT avg_daily_prev,avg_daily_28 FROM risk WHERE product_id='observed-zero'").fetchone()
        assert old==14/28 and now==35/28
    meta=json.loads((products/"snapshot_provenance.json").read_text())
    assert meta["kind"]=="provided_csv_build" and meta["sales_mart_rows"]==10 and meta["inventory_positions"]==7
    payload=json.loads((products/"dashboard.json").read_text())
    assert all(m["previous"] is None for page in payload["pages"] for m in page["metrics"])
    # A failed future build cannot overwrite good existing products.
    before={p.name:hashlib.sha256(p.read_bytes()).digest() for p in products.iterdir()}
    bad=inv[0][:];bad[13]=30
    write_csv(tmp_path/"stock.csv",ID,inv+[bad]); second=launch(*args)
    assert second.returncode!=0 and "conflicting balances" in second.stderr
    assert {p.name:hashlib.sha256(p.read_bytes()).digest() for p in products.iterdir()}==before
    validate(products,check_forecast=False)


def test_download_limits_publication_to_two_reviewed_csvs(tmp_path,monkeypatch):
    stream=BytesIO()
    with zipfile.ZipFile(stream,"w") as archive:
        for name in ("retail_sales_ml_apl.csv","retail_inventory_ml_apl.csv","unrelated.txt"):
            archive.writestr(f"folder/{name}","verified-content")
    monkeypatch.setattr(cli.urllib.request,"urlopen",lambda *a,**kw:BytesIO(stream.getvalue()))
    dest=tmp_path/"inputs";cli.download(dest)
    assert {p.name for p in dest.iterdir()}=={"retail_sales_ml_apl.csv","retail_inventory_ml_apl.csv"}


def test_legacy_evidence_declares_unknown_zero_not_a_zero_balance():
    products=ROOT/"public/data"
    proof=json.loads((products/"snapshot_provenance.json").read_text())
    assert proof["kind"]=="reviewed_legacy_migration" and proof["upstream_raw_verified"] is False
    assert proof["sales_mart_rows"]==123928 and proof["inventory_positions"]==50447
    with duckdb.connect() as con:
        con.read_parquet(str(products/"mart_inventory_risk.parquet")).create_view("risk")
        zero,eligible=con.execute("""select count(*) filter(where inventory_evidence='legacy_zero_unverified'
           and inventory_observed is null and reported_on_hand=0 and on_hand is null and target_stock is null
           and reorder_qty is null and risk_status='Unknown inventory'),sum(reorder_qty)
           from risk""").fetchone()
        assert (zero,eligible)==(10183,138)


def test_invalid_legacy_inputs_refuse_to_replace_artifacts(tmp_path):
    from pipeline.legacy import migrate
    for name in ("dashboard.json","mart_sales_daily.parquet","mart_inventory_risk.parquet"):
        (tmp_path/name).write_bytes(b"unreviewed")
    with pytest.raises(ValueError,match="unmodified"):
        migrate(tmp_path,tmp_path/"destination")
    assert not (tmp_path/"destination").exists()


def test_stale_forecast_cannot_be_accepted_for_current_sales(tmp_path):
    (tmp_path/"forecast_evaluation.json").write_text(json.dumps({"source_sales_sha256":"a"*64,
        "split":"rolling_origin","holdout_observations":10,
        "baseline":{"rmse":0,"wape":0},"candidate":{"rmse":1,"wape":1}}))
    (tmp_path/"forecast_horizon28.json").write_text(json.dumps({"source_sales_sha256":"b"*64}))
    with pytest.raises(ValueError,match="forecast_horizon28.json is missing or stale"):
        validate_forecasts(tmp_path,"a"*64)
    with pytest.raises(ValueError,match="forecast_evaluation.json is missing or stale"):
        validate_forecasts(tmp_path,"c"*64)
