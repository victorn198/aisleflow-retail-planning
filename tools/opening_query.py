"""Local row transport for build-opening.mjs; SQL and KPI definitions belong to src/martQuery.ts."""
from datetime import date, datetime
from decimal import Decimal
import json
import sys

import duckdb


def json_value(value):
    if isinstance(value, (date, datetime)):
        return value.isoformat()
    if isinstance(value, Decimal):
        return float(value)
    raise TypeError(f'Unsupported SQL value: {type(value).__name__}')


def main():
    # The browser registers these two short names. Bind the same names to local
    # Parquets without substituting any predicates, metrics or aggregations.
    sql = sys.stdin.read()
    if not sql.strip().lower().startswith(('select ', 'with ')):
        raise ValueError('Expected a read-only SELECT from the local Command query.')
    for short, full in (('sales.parquet', 'mart_sales_daily.parquet'), ('risk.parquet', 'mart_inventory_risk.parquet')):
        sql = sql.replace(f"read_parquet('{short}')", f"read_parquet('{full}')")
    with duckdb.connect(config={'threads': 1}) as con:
        cur = con.execute(sql)
        keys = [column[0] for column in cur.description]
        rows = [dict(zip(keys, row, strict=True)) for row in cur.fetchall()]
        json.dump(rows, sys.stdout, default=json_value, allow_nan=False, separators=(',', ':'))


if __name__ == '__main__':
    main()
