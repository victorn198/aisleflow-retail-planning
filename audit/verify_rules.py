"""Independent integer/rational oracle. Production imports are confined to mutation witnesses."""
from __future__ import annotations
import argparse, csv, hashlib, importlib.util, json, math, os, subprocess, sys
from collections import defaultdict
from datetime import date, timedelta
from fractions import Fraction
from pathlib import Path
from tempfile import TemporaryDirectory
import duckdb

ROOT=Path(__file__).resolve().parents[1]
AUD=ROOT/'audit'
DATA=ROOT/'public/data'
RULES=json.loads((AUD/'stakeholder_rules.v1.json').read_text())
SCOPES=[('30','',''),('7','STR-1080',''),('7','STR-1080','PROD-100805'),('7','UNLISTED',''),('all','','')]

class Drift(ValueError): pass

def eq(rule, context, got, want):
    if isinstance(want,float):
        equal=isinstance(got,(float,int)) and math.isclose(got,want,rel_tol=1e-10,abs_tol=0.0000001)
    else: equal=got==want
    if not equal: raise Drift(f'{rule} {context}: observed {got!r}, expected {want!r}')

def ui(path,scopes,dir=DATA):
    p=subprocess.run(['node',str(AUD/'query-ui.mjs'),str(path),str(ROOT/'tools/opening_query.py'),str(dir),sys.executable,json.dumps(scopes)],check=True,capture_output=True,text=True)
    return json.loads(p.stdout)

def asof(stock,units):
    if stock is None: return (None,None,'Unknown inventory')
    if stock<0 or units<0: return (None,None,'Review data')
    # Fractions avoid false ceils on a binary representation of an integer.
    days=RULES['inventory']['demand_days'];policy=RULES['inventory']['target_days']; rate=Fraction(units,days)
    target=math.ceil(rate*policy)
    if stock==0 and rate>0: risk='Out of stock'
    elif stock<7*rate: risk='Critical'
    elif stock<14*rate: risk='Low stock'
    elif stock>45*rate: risk='Excess'
    else: risk='Healthy'
    return target,max(0,target-stock),risk

def published():
    for kind,file in [('sales','mart_sales_daily.parquet'),('risk','mart_inventory_risk.parquet')]:
        eq('SOURCE',file,hashlib.sha256((DATA/file).read_bytes()).hexdigest(),RULES['input'][kind+'_sha256'])
    con=duckdb.connect()
    # DuckDB is only a row reader here: no production SQL, filters, aggregation or risk classifications.
    sales=con.read_parquet(str(DATA/'mart_sales_daily.parquet')).project('sale_date,store,product_id,units,sales_amount,cogs').fetchall()
    risk=con.read_parquet(str(DATA/'mart_inventory_risk.parquet')).project('store,product_id,inventory_evidence,reported_on_hand,on_hand,target_stock,reorder_qty,risk_status').fetchall()
    hi=max(r[0] for r in sales); bysku=defaultdict(int); daily=defaultdict(int)
    for day,store,sku,units,*_ in sales:
        eq('SOURCE','integer units',units,int(units))
        daily[day]+=int(units)
        if (hi-day).days<28: bysku[store,sku]+=int(units)
    pos={}
    for store,sku,evidence,reported,balance,tgt,qty,status in risk:
        key=(store,sku)
        if key in pos: raise Drift(f'INV-1 duplicate position {key}')
        known=reported if evidence not in ('missing','legacy_zero_unverified') else None
        target,need,flag=asof(known,bysku[key])
        eq('INV-1',key,(balance,tgt,qty,status),(known,target,need,flag))
        pos[key]=(known,need,flag)
    current=reference_scopes(sales,pos,SCOPES); assert_ui(ui(ROOT/'src/martQuery.ts',SCOPES),current)
    report=json.loads((DATA/'forecast_horizon28.json').read_text())
    audit_forecast(daily,report)
    return daily,current

def reference_scopes(sales,positions,scopes):
    lo=min(r[0] for r in sales);hi=max(r[0] for r in sales); result=[]
    for period,store,sku in scopes:
        k=(hi-lo).days+1 if period=='all' else int(period)
        selected=lambda key:(not store or key[0]==store) and (not sku or key[1]==sku)
        def window(start,end):
            rows=[r for r in sales if start<=r[0]<=end and selected((r[1],r[2]))]
            cents=lambda index:sum(round(r[index]*100) for r in rows)
            s=cents(4);c=cents(5)
            return {'sales':s/100,'units':sum(r[3] for r in rows),'margin':(s-c)/s if s else 0.0,'coverage':len({r[0] for r in rows})}
        curr=window(hi-timedelta(days=k-1),hi)
        values=[x for key,x in positions.items() if selected(key)]
        curr.update(reorder=sum(q or 0 for _,q,_ in values),stock=sum(b or 0 for b,_,_ in values),
                    risk=sum(f in ('Out of stock','Low stock','Critical') for _,_,f in values),
                    inventory_review=sum(f in ('Unknown inventory','Review data') for _,_,f in values),
                    unknown_inventory=sum(f=='Unknown inventory' for _,_,f in values))
        available=period!='all' and hi-timedelta(days=2*k-1)>=lo
        result.append((curr,window(hi-timedelta(days=2*k-1), hi-timedelta(days=k)) if available else {},available))
    return result

def assert_ui(actual,reference):
    eq('SCOPE','count',len(actual),len(reference))
    for i,(row,(now,pri,has_prior)) in enumerate(zip(actual,reference,strict=True)):
        eq('SCOPE',f'{i} comparison',row['priorAvailable'],has_prior)
        for key,v in now.items(): eq('INV-1/SCOPE',f'{i} current.{key}',row['current'][key],v)
        for key,v in pri.items(): eq('SCOPE',f'{i} prior.{key}',row['prior'][key],v)

def audit_forecast(daily,report):
    h=RULES['forecast']['days']; blocks=RULES['forecast']['blocks'];end=max(daily); present=set(daily)
    first=end-timedelta(days=h*blocks-1); skipped=[]; scores=defaultdict(lambda:[Fraction(),0])
    for block in range(blocks):
        day=first+timedelta(days=h*block)
        training=[day-timedelta(days=j) for j in range(h,0,-1)]; target=[day+timedelta(days=j) for j in range(h)]
        absent=sorted(set(training+target)-present)
        if absent:
            skipped.append((day.isoformat(),[t.isoformat() for t in absent])); continue
        phase='development' if block<RULES['forecast']['development_blocks'] else 'holdout'
        avg=Fraction(sum(daily[t] for t in training),h)
        for j,t in enumerate(target):
            for model,p in [('moving_average_28d',avg),('seasonal_naive_7d',daily[training[-7+j%7]])]:
                scores[phase,model][0]+=abs(p-daily[t]); scores[phase,model][1]+=abs(daily[t])
    got=[(s['first_day'],s['missing_dates_in_input_or_target']) for s in report['skipped_origins']]
    eq('FC-1','skipped calendar windows',got,skipped)
    for (part,model),(num,den) in scores.items():
        eq('FC-1',part+'/'+model+' WAPE',report[part][model]['wape'],float(num/den) if den else None)

def synthetic(tmp):
    # Reuse the established synthetic CSV fixture; only its source records (not expected production outputs)
    # enter this second, cross-layer oracle.
    spec=importlib.util.spec_from_file_location('existing_fixture',ROOT/'tests/test_pipeline_build.py')
    mod=importlib.util.module_from_spec(spec);spec.loader.exec_module(mod);mod.fixture(tmp)
    for file,digest in RULES['synthetic_csv_sha256'].items():eq('FIXTURE',file,hashlib.sha256((tmp/file).read_bytes()).hexdigest(),digest)
    with (tmp/'sales.csv').open() as f:
        sales=[(date.fromisoformat(r['Transaction Date']),r['Store'],r['Product No'],int(r['Qty Sold']),float(r['Sales Amount']),float(r['Cogs'])) for r in csv.DictReader(f)]
    hi=max(r[0] for r in sales);stock={}; sample=set(); demand=defaultdict(int)
    for day,store,sku,units,*_ in sales:
        sample.add((store,sku))
        if (hi-day).days<28:demand[store,sku]+=units
    with (tmp/'stock.csv').open() as f:
        for r in csv.DictReader(f):
            t=date.fromisoformat(r['End Date']);k=(r['Store'],r['Product No'])
            if t<=hi and (k not in stock or stock[k][0]<t):stock[k]=(t,int(r['Qty on hand']))
    pos={}
    for key in sample|set(stock):
        v=stock[key][1] if key in stock else None;_,q,f=asof(v,demand[key]);pos[key]=(v,q,f)
    subprocess.run([sys.executable,'-m','pipeline','build','--sales',str(tmp/'sales.csv'),'--inventory',str(tmp/'stock.csv'),'--workspace',str(tmp/'built')],cwd=ROOT,check=True,capture_output=True)
    scopes=[('30','',''),('7','shop','observed-zero'),('7','shop','absent'),('all','','')]
    reference=reference_scopes(sales,pos,scopes)
    assert_ui(ui(ROOT/'src/martQuery.ts',scopes,tmp/'built/public/data'),reference)

def prove(daily,reference,tmp):
    def killed(name,fn):
        try:fn()
        except Drift as e:print(f'REJECTED {name}: {e}');return
        raise Drift('MUTANT SURVIVED: '+name)
    # Each alternative executes actual production SQL changed in an isolated module, not an invented JSON result.
    original=(ROOT/'src/martQuery.ts').read_text(); needle='sum(reorder_qty)::double reorder'
    for tag,wrong in [('net-SKUs','greatest(sum(target_stock)-sum(on_hand),0)::double reorder'),('unknown-is-zero','sum(coalesce(reorder_qty,ceil(avg_daily_28*14)))::double reorder')]:
        eq('HARNESS','mutation point',original.count(needle),1); mutant=tmp/(tag+'.ts');mutant.write_text(original.replace(needle,wrong))
        killed(tag,lambda:assert_ui(ui(mutant,SCOPES[:1]),reference[:1]))
    # Reintroduce zero-filled calendar gaps in the real retrospective implementation.
    src=(ROOT/'pipeline/planning_horizon.py').read_text()
    eq('HARNESS','calendar predicate',src.count('if absent:'),1)
    mutant=tmp/'calendar_zero.py';mutant.write_text(src.replace('if absent:','if False and absent:').replace('lookup[d] for d','lookup.get(d,0) for d'))
    spec=importlib.util.spec_from_file_location('pipeline._calendar_zero',mutant);m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
    killed('missing-calendar-days-as-zero',lambda:audit_forecast(daily,m.benchmark(sorted(daily.items()))))

if __name__=='__main__':
    sys.path.insert(0,str(ROOT)); p=argparse.ArgumentParser();p.add_argument('--prove-mutants',action='store_true');args=p.parse_args()
    daily,ref=published()
    with TemporaryDirectory() as d:
        synthetic(Path(d))
        if args.prove_mutants:prove(daily,ref,Path(d))
    print('PASS: independent source fixtures → real marts → UI queries; 50,447 snapshot positions, five scopes and calendar WAPE verified.')
