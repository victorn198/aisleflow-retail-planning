"""Read network daily net units and identify the exact immutable input of a report."""
from datetime import date
from hashlib import file_digest
from pathlib import Path

import duckdb


def file_sha256(path: Path) -> str:
    with path.open('rb') as source:
        return file_digest(source,'sha256').hexdigest()


def daily_mart(path: Path) -> tuple[str, list[tuple[date, float]]]:
    digest = file_sha256(path)
    with duckdb.connect() as con:
        rows = con.execute('''SELECT sale_date, sum(units), count(*) FILTER(WHERE units IS NULL OR NOT isfinite(units))
                              FROM read_parquet(?) GROUP BY sale_date ORDER BY sale_date''', [str(path)]).fetchall()
    if any(d is None or total is None or missing for d, total, missing in rows):
        raise ValueError('Null date, null or non-finite units in the published demand input.')
    if file_sha256(path) != digest:
        raise ValueError('Source sales mart changed during forecast evaluation; retry on a stable input.')
    return digest, [(d,float(total)) for d,total,_ in rows]
