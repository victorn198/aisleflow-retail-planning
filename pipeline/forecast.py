from __future__ import annotations

from collections.abc import Iterable
import json
from math import isfinite, sqrt
from pathlib import Path

import duckdb

from .forecast_input import daily_mart


def ordered_sum(values: Iterable[float]) -> float:
    """Keep the published next-observation benchmark's ordered float accumulation.

    Python 3.12 changed built-in sum's float algorithm. The 326 network net-unit
    observations are unchanged, but the old metric decimals otherwise drift.
    """
    total = 0.0
    for value in values:
        total += value
    return total


def moving_average(values: list[float], window: int = 28) -> float:
    history = values[-window:]
    return ordered_sum(history) / len(history)


def linear_trend(values: list[float], window: int = 28) -> float:
    history = values[-window:]
    if len(history) < 2:
        return history[-1]
    x_mean = (len(history) - 1) / 2
    y_mean = ordered_sum(history) / len(history)
    denominator = ordered_sum((index - x_mean) ** 2 for index in range(len(history)))
    slope = ordered_sum((index - x_mean) * (value - y_mean) for index, value in enumerate(history)) / denominator
    return max(y_mean + slope * (len(history) - x_mean), 0)


def rolling_backtest(values: list[float], minimum_history: int = 56) -> dict[str, object]:
    if minimum_history < 28:
        raise ValueError('A 28-observation comparison needs at least 28 values before the first holdout.')
    if not all(isfinite(v) for v in values):
        raise ValueError('Forecast observations must be finite.')
    if len(values) <= minimum_history:
        raise ValueError(f'At least {minimum_history+1} daily observations are required for temporal validation.')
    actual: list[float] = []
    baseline: list[float] = []
    candidate: list[float] = []
    for cutoff in range(minimum_history, len(values)):
        history = values[:cutoff]
        actual.append(values[cutoff])
        baseline.append(moving_average(history))
        candidate.append(linear_trend(history))

    def rmse(predictions: list[float]) -> float:
        return sqrt(ordered_sum((observed - predicted) ** 2 for observed, predicted in zip(actual, predictions, strict=True)) / len(actual))

    def diagnostics(predictions: list[float]) -> dict[str, float | None]:
        errors = [predicted - observed for observed, predicted in zip(actual, predictions, strict=True)]
        absolute_errors = [abs(error) for error in errors]
        denominator = ordered_sum(abs(observed) for observed in actual)
        return {
            'rmse': rmse(predictions),
            'mae': ordered_sum(absolute_errors) / len(absolute_errors),
            'bias': ordered_sum(errors) / len(errors),
            'wape': ordered_sum(absolute_errors) / denominator if denominator else None,
        }

    baseline_rmse = rmse(baseline)
    candidate_rmse = rmse(candidate)
    improvement = (baseline_rmse - candidate_rmse) / baseline_rmse if baseline_rmse else 0
    winner = 'linear_trend' if improvement >= 0.05 else 'moving_average_28d'
    return {
        'split': 'rolling_origin',
        'minimum_history_days': minimum_history,
        'holdout_observations': len(actual),
        'baseline': {'name': 'moving_average_28d', **diagnostics(baseline)},
        'candidate': {'name': 'linear_trend_28d', **diagnostics(candidate)},
        'candidate_improvement': improvement,
        'selected_model': winner,
    }


def evaluate(database: Path, output: Path) -> dict[str, object]:
    connection = duckdb.connect(str(database), read_only=True)
    values = [float(row[0]) for row in connection.execute(
        'select sum(units) from sales group by sale_date order by sale_date'
    ).fetchall()]
    result = rolling_backtest(values)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(result, indent=2), encoding='utf-8')
    return result

def evaluate_mart(mart: Path, output: Path) -> dict[str, object]:
    digest, series = daily_mart(mart)
    result = rolling_backtest([value for _, value in series])
    result.update(source_sales_sha256=digest, evaluation_horizon='next_observed_sales_date', scope='network',
                  calendar_days=(series[-1][0]-series[0][0]).days+1, observed_days=len(series))
    output.parent.mkdir(parents=True,exist_ok=True)
    output.write_text(json.dumps(result,indent=2,allow_nan=False)+'\n',encoding='utf-8')
    return result
