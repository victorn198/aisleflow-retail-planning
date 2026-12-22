from __future__ import annotations

import argparse
import json
import os
import shutil
import urllib.request
import zipfile
from tempfile import TemporaryDirectory

from .inventory import raw_positions
from .products import file_hash, refresh_payload, validate as validate_products
from datetime import UTC, datetime
from pathlib import Path

import duckdb

ROOT = Path(__file__).resolve().parents[1]
SOURCE_URL = "https://data.mendeley.com/public-api/zip/27x8mjm8k4/download/1"
RAW = ROOT / "data/raw/retail/Retail Transactions and Stocks Data"
SALES = Path(os.getenv("AISLEFLOW_SALES_CSV", RAW / "retail_sales_ml_apl.csv"))
INVENTORY = Path(os.getenv("AISLEFLOW_INVENTORY_CSV", RAW / "retail_inventory_ml_apl.csv"))


def loc(en: str, pt: str) -> dict[str, str]: return {"en": en, "pt": pt}


def download(raw=RAW) -> None:
    """Fetch only the two declared CSVs; validate both before replacing either."""
    raw = Path(raw)
    raw.parent.mkdir(parents=True, exist_ok=True)
    expected = {"retail_sales_ml_apl.csv", "retail_inventory_ml_apl.csv"}
    with TemporaryDirectory(dir=raw.parent) as temp:
        stage=Path(temp); archive=stage/"retail.zip"
        with urllib.request.urlopen(SOURCE_URL, timeout=45) as response, archive.open("wb") as target:
            remaining=250_000_000
            while block := response.read(1024*1024):
                remaining-=len(block)
                if remaining<0:
                    raise ValueError("Retail archive exceeds the 250 MB download limit")
                target.write(block)
        with zipfile.ZipFile(archive) as bundle:
            for name in expected:
                entries=[e for e in bundle.infolist() if not e.is_dir() and Path(e.filename).name==name]
                if len(entries)!=1 or not 0<entries[0].file_size<=200_000_000:
                    raise ValueError(f"Expected one bounded CSV named {name}")
                with bundle.open(entries[0]) as incoming, (stage/name).open("wb") as target:
                    shutil.copyfileobj(incoming,target)
        raw.mkdir(parents=True, exist_ok=True)
        for name in expected:
            (stage/name).replace(raw/name)
    print(f"Downloaded the two source CSVs to {raw}")


def write_forecasts(products: Path):
    # Stage both outputs: a failed second model must not replace the first report.
    from .forecast import evaluate_mart
    from .planning_horizon import write_report
    with TemporaryDirectory(dir=products) as temp:
        stage = Path(temp); mart = products/"mart_sales_daily.parquet"
        evaluation = evaluate_mart(mart, stage/"forecast_evaluation.json")
        write_report(mart, stage/"forecast_horizon28.json")
        from .products import validate_forecasts
        validate_forecasts(stage, file_hash(mart))
        for name in ("forecast_evaluation.json","forecast_horizon28.json"):
            (stage/name).replace(products/name)
    return evaluation


def build(sales_path: Path, inventory_path: Path, workspace: Path = ROOT, *, with_forecast=False) -> None:
    if not sales_path.is_file() or not inventory_path.is_file():
        raise SystemExit("Retail source files missing. Supply --sales and --inventory or run python -m pipeline download")
    workspace=Path(workspace); workspace.mkdir(parents=True,exist_ok=True)
    with TemporaryDirectory(dir=workspace) as temporary:
        staging=Path(temporary); out=staging/"public/data"; out.mkdir(parents=True)
        database=staging/"aisleflow.duckdb"
        with duckdb.connect(str(database)) as con:
            con.execute("SET threads=1")
            _build(con,sales_path,inventory_path,out)
        if with_forecast:
            write_forecasts(out)
        validate_products(out,check_forecast=with_forecast)
        final=workspace/"public/data"; final.mkdir(parents=True,exist_ok=True)
        dbdir=workspace/"data"; dbdir.mkdir(exist_ok=True)
        for path in out.iterdir():
            path.replace(final/path.name)
        database.replace(dbdir/"aisleflow.duckdb")
    print("Built sales and inventory marts from provided CSVs." if with_forecast else
          "Built data marts only. Run forecast-evaluate before full validation.")


def _build(con, sales_path, inventory_path, out):
    s = sales_path.as_posix().replace("'", "''"); i = inventory_path.as_posix().replace("'", "''")
    con.execute(f"""CREATE OR REPLACE TABLE sales AS SELECT
        "Transaction Date"::DATE AS sale_date, "Sales Type" AS sales_type,
        "Is Return"::BOOLEAN AS is_return, "Supplier" AS supplier, "Product No" AS product_id,
        "Product Description" AS product_name, "Product Division" AS division, "Product Category" AS category,
        "Product Subcategory" AS subcategory, "Product Segment" AS segment, "Store" AS store,
        "Sales Channel" AS channel, "Qty Sold"::DOUBLE AS units, "Sales Amount"::DOUBLE AS sales_amount,
        "Cogs"::DOUBLE AS cogs, "Number of Transactions"::INTEGER AS transactions
        FROM read_csv_auto('{s}', header=true)""")
    con.execute(f"""CREATE OR REPLACE TABLE inventory AS SELECT
        "Start Date"::DATE AS start_date, "End Date"::DATE AS end_date,
        "Stock Status" AS stock_status, "Supplier" AS supplier, "Product No" AS product_id,
        "Product Description" AS product_name, "Product Division" AS division, "Product Category" AS category,
        "Product Subcategory" AS subcategory, "Product Segment" AS segment, "Store" AS store,
        "Store Type" AS store_type, "Sales Channel" AS channel, "Qty on hand"::DOUBLE AS on_hand,
        "Stocks Selling Amount"::DOUBLE AS stock_value, "Cost of Stocks"::DOUBLE AS stock_cost
        FROM read_csv_auto('{i}', header=true)""")
    for table,columns in (("sales",("sale_date","store","division","product_id","channel","units","sales_amount","transactions","cogs")),
                          ("inventory",("end_date","store","product_id"))):
        predicate=" OR ".join(f"{name} IS NULL" for name in columns)
        if con.execute(f"SELECT count(*) FROM {table} WHERE {predicate}").fetchone()[0]:
            raise ValueError(f"Incomplete required values in {table}; cannot build the planning snapshot")
    if not con.execute("SELECT count(*) FROM sales").fetchone()[0]:
        raise ValueError("At least one sales row is required")
    raw_positions(con)

    def scalar(sql: str) -> float: return float(con.execute(sql).fetchone()[0] or 0)
    def rows(sql: str) -> list[dict[str, object]]:
        cur=con.execute(sql); names=[d[0] for d in cur.description]; return [dict(zip(names,r,strict=True)) for r in cur.fetchall()]
    total_rows=int(scalar("SELECT count(*) FROM sales")+scalar("SELECT count(*) FROM inventory"))
    start,end=con.execute("SELECT min(sale_date),max(sale_date) FROM sales").fetchone()
    sales=scalar("SELECT sum(sales_amount) FROM sales"); units=scalar("SELECT sum(units) FROM sales")
    tx=scalar("SELECT sum(transactions) FROM sales"); margin=scalar("SELECT (sum(sales_amount)-sum(cogs))/nullif(sum(sales_amount),0) FROM sales")
    stock=scalar("SELECT sum(on_hand) FROM inventory_current"); risk=scalar("SELECT count(*) FROM demand_signal WHERE risk_status IN ('Out of stock','Critical','Low stock')")
    trend=rows("SELECT strftime(sale_date,'%b %d') AS label, round(sum(sales_amount),2) AS value, sum(units) AS secondary FROM sales GROUP BY 1,sale_date ORDER BY sale_date")
    divisions=rows("SELECT division AS name, round(sum(sales_amount),2) AS value, sum(units) AS units FROM sales GROUP BY 1 ORDER BY value DESC")
    stores=rows("SELECT store AS name, round(sum(sales_amount),2) AS value, sum(units) AS units FROM sales GROUP BY 1 ORDER BY value DESC LIMIT 20")
    channels=rows("SELECT channel AS name, round(sum(sales_amount),2) AS value, sum(units) AS units FROM sales GROUP BY 1 ORDER BY value DESC")
    category=rows("SELECT category AS name, round(sum(sales_amount),2) AS value, sum(units) AS units FROM sales GROUP BY 1 ORDER BY value DESC LIMIT 15")
    risk_rows=rows("SELECT product_name AS product, store, division, round(on_hand) AS on_hand, round(target_stock) AS target_stock, round(reorder_qty) AS reorder_qty, risk_status AS status FROM demand_signal ORDER BY CASE risk_status WHEN 'Out of stock' THEN 1 WHEN 'Critical' THEN 2 WHEN 'Low stock' THEN 3 ELSE 4 END, reorder_qty DESC LIMIT 30")
    forecast=rows("""WITH daily AS (SELECT sale_date, sum(units) AS actual FROM sales GROUP BY 1), maxd AS (SELECT max(sale_date) AS max_date FROM daily), future AS (SELECT max_date+x::INTEGER AS forecast_date FROM maxd, range(1,29)t(x)), baseline AS (SELECT avg(actual) AS forecast_value FROM daily,maxd WHERE sale_date>max_date-INTERVAL 28 DAY) SELECT strftime(forecast_date,'%b %d') AS label, round(forecast_value,1) AS value FROM future,baseline""")
    metric=lambda ident,en,pt,val,fmt='integer',improvement='up':{"id":ident,"label":loc(en,pt),"value":val,"previous":None,"format":fmt,"improvement":improvement}
    core=[metric('sales','Net sales','Vendas líquidas',sales,'currency'),metric('units','Units sold','Unidades vendidas',units),metric('tx','Transactions','Transações',tx),metric('margin','Gross margin','Margem bruta',margin,'percent'),metric('risk','At-risk positions','Posições em risco',risk,'integer','down')]
    specs=[
      ('command','Operations Command','Comando Operacional','Daily control','Controle diário','What needs attention before the next replenishment cycle?','O que exige atenção antes do próximo ciclo de reposição?',core,trend,'Sales pulse','Pulso de vendas',divisions,'Division contribution','Contribuição por divisão',risk_rows,'Priority queue','Fila de prioridades','Stock risk is concentrated in items with recent demand and insufficient cover.','O risco de estoque está concentrado em itens com demanda recente e cobertura insuficiente.','Review the critical queue first and confirm lead-time assumptions before ordering.','Revise primeiro a fila crítica e confirme premissas de prazo antes de comprar.'),
      ('forecast','Demand Forecast','Previsão de Demanda','Forward view','Visão futura','How much demand should operations prepare for over the next 28 days?','Para quanta demanda a operação deve se preparar nos próximos 28 dias?',core[:4],forecast,'28-day baseline forecast','Previsão-base de 28 dias',divisions,'Demand by division','Demanda por divisão',category,'Forecast context','Contexto da previsão','The baseline converts recent daily demand into a transparent planning range.','A linha de base transforma a demanda diária recente em uma faixa de planejamento transparente.','Use rolling validation before replacing the baseline with a more complex model.','Use validação temporal antes de substituir a linha de base por um modelo mais complexo.'),
      ('risk','Inventory Risk','Risco de Estoque','Exception management','Gestão de exceções','Where are stockouts and excess inventory most likely to damage performance?','Onde rupturas e excesso de estoque têm maior chance de prejudicar o desempenho?',[core[0],core[1],metric('stock','Current stock','Estoque atual',stock),core[4]],trend,'Demand and stock signal','Sinal de demanda e estoque',divisions,'Exposure by division','Exposição por divisão',risk_rows,'Risk detail','Detalhe de risco','Low-cover items should be prioritized by demand velocity, not stock count alone.','Itens com baixa cobertura devem ser priorizados pela velocidade de demanda, não apenas pelo estoque.','Separate true stockouts from slow movers before allocating working capital.','Separe rupturas reais de itens lentos antes de alocar capital de giro.'),
      ('explorer','Store & Category Explorer','Explorador de Lojas e Categorias','Network comparison','Comparação da rede','Which stores and categories explain the performance gap?','Quais lojas e categorias explicam a diferença de desempenho?',core[:4],trend,'Network sales','Vendas da rede',stores,'Store contribution','Contribuição por loja',category,'Category detail','Detalhe por categoria','Store rankings change materially when volume and margin are considered together.','O ranking de lojas muda materialmente quando volume e margem são considerados juntos.','Use store-category peers instead of a single network-wide target.','Use pares de loja e categoria em vez de uma única meta para toda a rede.'),
      ('replenishment','Replenishment Simulator','Simulador de Reposição','Scenario planning','Planejamento de cenários','What should be reordered under explicit cover and lead-time assumptions?','O que deve ser reposto com premissas explícitas de cobertura e prazo?',[metric('stock','Current stock','Estoque atual',stock),core[4],metric('reorder','Suggested units','Unidades sugeridas',scalar('SELECT sum(reorder_qty) FROM demand_signal')),core[0]],forecast,'Expected demand','Demanda esperada',channels,'Channel demand','Demanda por canal',risk_rows,'Replenishment candidates','Candidatos à reposição','Suggested quantities are scenarios based on 14 days of cover, not purchase orders.','As quantidades sugeridas são cenários com 14 dias de cobertura, não pedidos de compra.','Confirm supplier lead time, minimum order and service level before execution.','Confirme prazo do fornecedor, pedido mínimo e nível de serviço antes da execução.'),
      ('trust','Data Trust','Confiança dos Dados','Operational governance','Governança operacional','Are the planning signals traceable to licensed source records?','Os sinais de planejamento são rastreáveis até registros licenciados?',[metric('rows','Rows modeled','Linhas modeladas',total_rows),metric('stores','Stores','Lojas',scalar('SELECT count(DISTINCT store) FROM sales')),metric('sku','Products','Produtos',scalar('SELECT count(DISTINCT product_id) FROM sales')),metric('coverage','Coverage days','Dias cobertos',(end-start).days+1)],trend,'Source volume','Volume da fonte',divisions,'Hierarchy coverage','Cobertura da hierarquia',risk_rows,'Quality evidence','Evidências de qualidade','The CC BY 4.0 dataset contains transaction sales and on-hand inventory at different operational grains.','O conjunto CC BY 4.0 contém vendas transacionais e estoque disponível em granularidades operacionais diferentes.','Reconcile store-product-date keys before introducing costs, service levels or purchase orders.','Reconcilie chaves de loja, produto e data antes de introduzir custos, níveis de serviço ou pedidos.')]
    pages=[]
    for srow in specs:
        pid,en,pt,een,ept,qen,qpt,metrics,tr,tren,trpt,bd,bden,bdpt,detail,den,dpt,fen,fpt,aen,apt=srow
        pages.append({'id':pid,'title':loc(en,pt),'eyebrow':loc(een,ept),'question':loc(qen,qpt),'metrics':metrics,'trendTitle':loc(tren,trpt),'trend':tr,'breakdownTitle':loc(bden,bdpt),'breakdown':bd,'detailTitle':loc(den,dpt),'detail':detail,'finding':loc(fen,fpt),'action':loc(aen,apt)})
    payload={'meta':{'source':'Mendeley Data · CC BY 4.0','period':f'{start} — {end}','builtAt':datetime.now(UTC).date().isoformat(),'rows':total_rows,'limitations':loc('Reorder outputs are scenarios because supplier lead times and service-level targets are not present in the source.','As reposições são cenários porque prazos de fornecedores e metas de nível de serviço não existem na fonte.')},'filters':{'channels':[r[0] for r in con.execute('select distinct division from sales order by 1').fetchall()],'devices':[r[0] for r in con.execute('select distinct store from sales order by 1').fetchall()],'countries':[r[0] for r in con.execute('select distinct channel from sales order by 1').fetchall()]},'pages':pages}
    con.sql("SELECT * FROM demand_signal ORDER BY store,product_id").write_parquet(str(out/"mart_inventory_risk.parquet"),compression="zstd")
    con.sql("""SELECT sale_date,division,store,channel,product_id,
      sum(sales_amount) sales_amount,sum(units) units,sum(transactions) transactions,sum(cogs) cogs
      FROM sales GROUP BY 1,2,3,4,5 ORDER BY 1,2,3,4,5""").write_parquet(str(out/"mart_sales_daily.parquet"),compression="zstd")
    payload["meta"]["source"]="Provided retail CSVs; upstream attribution is not verified by this build"
    refresh_payload(out,payload,{"kind":"provided_csv_build", "upstream_raw_verified":False,
        "input_sha256":{"sales_csv":file_hash(sales_path),"inventory_csv":file_hash(inventory_path)},
        "input_row_counts":{t:con.execute(f"SELECT count(*) FROM {t}").fetchone()[0] for t in ("sales","inventory")},
        "inventory_as_of":str(end),"note":"Balances are the latest supplied observations on or before the sales cutoff. Missing balances and negative net demand or balances cannot produce recommendations."})


def main() -> None:
    parser=argparse.ArgumentParser()
    sub=parser.add_subparsers(dest="command",required=True)
    sub.add_parser("download")
    b=sub.add_parser("build")
    b.add_argument("--sales",type=Path,default=SALES); b.add_argument("--inventory",type=Path,default=INVENTORY)
    b.add_argument("--workspace",type=Path,default=ROOT,help="Directory containing data/ and public/data/")
    b.add_argument("--with-forecast",action="store_true",help="Build and validate both forecasts before replacing any products")
    v=sub.add_parser("validate"); v.add_argument("--products",type=Path,default=ROOT/"public/data")
    f=sub.add_parser("forecast-evaluate"); f.add_argument("--workspace",type=Path,default=ROOT)
    m=sub.add_parser("migrate-legacy"); m.add_argument("--source",type=Path,required=True); m.add_argument("--products",type=Path,required=True)
    args=parser.parse_args()
    if args.command=="download":
        download()
    elif args.command=="build":
        build(args.sales,args.inventory,args.workspace,with_forecast=args.with_forecast)
    elif args.command=="validate":
        validate_products(args.products); print("AisleFlow evidence passed")
    elif args.command=="migrate-legacy":
        from .legacy import migrate
        migrate(args.source,args.products); print("Reviewed legacy migration completed; no raw source was fetched")
    else:
        result=write_forecasts(args.workspace/"public/data")
        print(f"Selected {result['selected_model']} with {result['holdout_observations']} rolling-origin observations")


if __name__=="__main__": main()
