"""Retrospective 28-day benchmark on the published network sales mart. Does not change the app model."""
from __future__ import annotations

import argparse
from datetime import date, timedelta
import json
from math import isfinite, sqrt
from pathlib import Path

from .forecast_input import daily_mart

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_MART = ROOT / 'public/data/mart_sales_daily.parquet'
DEFAULT_REPORT = ROOT / 'public/data/forecast_horizon28.json'
BASELINE = 'moving_average_28d'
CHALLENGER = 'seasonal_naive_7d'
MODELS = (BASELINE, CHALLENGER)
HORIZON, WARMUP, BLOCKS, DEVELOPMENT = 28, 56, 9, 6


def predict(history: list[float], model: str) -> list[float]:
    if len(history) < HORIZON:
        raise ValueError('Need at least 28 daily observations before each origin.')
    if model == BASELINE:
        return [sum(history[-HORIZON:]) / HORIZON] * HORIZON
    if model == CHALLENGER:
        # Repeat the last observed week four times; never feed future actuals back in.
        return history[-7:] * 4
    raise ValueError(f'Unknown candidate: {model}')


def scores(actual: list[float], pred: list[float]) -> dict:
    errors = [p - a for p, a in zip(pred, actual, strict=True)]
    n = len(errors)
    denominator = sum(abs(a) for a in actual)
    abs_error = sum(abs(e) for e in errors)
    return {'days': n, 'mae_units': abs_error / n, 'rmse_units': sqrt(sum(e*e for e in errors) / n),
            'wape': abs_error / denominator if denominator else None}


def benchmark(series: list[tuple[date, float]]) -> dict:
    required = WARMUP + BLOCKS * HORIZON
    if not series:
        raise ValueError('Need a dated network series.')
    dates, values = zip(*series, strict=True)
    if any(b <= a for a, b in zip(dates, dates[1:])):
        raise ValueError('Network dates must be sorted and unique.')
    span = (dates[-1] - dates[0]).days + 1
    if span < required:
        raise ValueError(f'Need a history spanning at least {required} calendar days.')
    if not all(isfinite(v) for v in values):
        raise ValueError('A non-finite daily observation cannot be forecast.')
    lookup = dict(series)
    missing_dates = [d for i in range(span) if (d := dates[0] + timedelta(days=i)) not in lookup]
    start = dates[-1] - timedelta(days=BLOCKS*HORIZON - 1)
    skipped = []
    actuals = {'development': [], 'holdout': []}
    forecasts = {phase: {m: [] for m in MODELS} for phase in actuals}
    folds = []
    for i in range(BLOCKS):
        first = start + timedelta(days=i*HORIZON)
        phase = 'development' if i < DEVELOPMENT else 'holdout'
        train_days = [first - timedelta(days=HORIZON-j) for j in range(HORIZON)]
        test_days = [first + timedelta(days=j) for j in range(HORIZON)]
        entry = {'phase': phase, 'origin': train_days[-1].isoformat(), 'first_day': first.isoformat(),
                 'last_day': test_days[-1].isoformat()}
        absent = [d.isoformat() for d in train_days+test_days if d not in lookup]
        if absent:
            skipped.append({**entry, 'missing_dates_in_input_or_target': absent})
            continue
        history = [lookup[d] for d in train_days]; actual = [lookup[d] for d in test_days]
        entry['scores'] = {}
        actuals[phase].extend(actual)
        for model in MODELS:
            prediction = predict(history, model)
            forecasts[phase][model].extend(prediction)
            entry['scores'][model] = scores(actual, prediction)
        folds.append(entry)

    def summary(phase: str) -> dict:
        return {m: scores(actuals[phase], forecasts[phase][m]) for m in MODELS}

    if len(actuals['development']) < 2*HORIZON or len(actuals['holdout']) < 2*HORIZON:
        raise ValueError('Too few complete calendar windows remain in development or holdout; do not select a model.')
    dev = summary('development')
    base_rmse = dev[BASELINE]['rmse_units']
    improvement = 1-dev[CHALLENGER]['rmse_units']/base_rmse if base_rmse else None
    selected = CHALLENGER if improvement is not None and improvement >= .05 else BASELINE
    test = summary('holdout')
    return {'source': 'public/data/mart_sales_daily.parquet', 'target': 'Network-wide daily net units; signed source activity, not unconstrained demand.',
            'first_history_date': dates[0].isoformat(), 'last_history_date': dates[-1].isoformat(),
            'horizon_days': HORIZON, 'calendar_days': span, 'observed_days': len(dates),
            'absent_dates': [d.isoformat() for d in missing_dates], 'scheduled_origins': BLOCKS,
            'origins': len(folds), 'development_origins': len(actuals['development'])//HORIZON,
            'holdout_origins': len(actuals['holdout'])//HORIZON, 'skipped_origins': skipped, 'selection_rule': 'Promote challenger in this benchmark only if development RMSE improves by at least 5%.',
            'development': dev, 'development_challenger_rmse_gain': improvement, 'selected_on_development': selected,
            'holdout': test, 'selected_holdout_scores': test[selected],
            'limits': 'Retrospective network benchmark, not a deployment decision, SKU forecast, service-level forecast or prospective validation.',
            'folds': folds}


def from_mart(path: Path) -> dict:
    digest, series = daily_mart(path)
    return {**benchmark(series), 'source_sales_sha256': digest}


def write_report(mart: Path, output: Path) -> dict:
    report = from_mart(mart)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(report, indent=2, allow_nan=False) + '\n', encoding='utf-8')
    return report


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, default=DEFAULT_REPORT)
    args = parser.parse_args()
    report = write_report(DEFAULT_MART, args.output)
    print(f'{args.output}: {report["origins"]} × {HORIZON} days; validation candidate: {report["selected_on_development"]}')


if __name__ == '__main__':
    main()
