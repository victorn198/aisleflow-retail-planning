import json
from datetime import date, timedelta
from math import isclose

import pytest

from pipeline.planning_horizon import BASELINE, CHALLENGER, DEFAULT_MART, DEFAULT_REPORT, benchmark, from_mart, predict

def dates(values):
    return [(date(2020, 1, 1)+timedelta(days=i), v) for i, v in enumerate(values)]

def test_target_is_calendar_days_and_folds_dont_overlap():
    raw = dates([i % 7 for i in range(326)])
    result = benchmark(raw)
    folds = result['folds']
    assert len(folds) == 9 and len([f for f in folds if f['phase']=='holdout'])==3
    assert all(date.fromisoformat(f['last_day'])-date.fromisoformat(f['first_day']) == timedelta(days=27) for f in folds)
    assert all(date.fromisoformat(a['last_day'])+timedelta(days=1) == date.fromisoformat(b['first_day']) for a,b in zip(folds,folds[1:]))
    assert result['selected_on_development'] == CHALLENGER
    assert result['holdout'][CHALLENGER]['mae_units'] == 0
    for bad in [raw[:30], raw[:80]+[raw[79]]+raw[81:]]:
        with pytest.raises(ValueError): benchmark(bad)

def test_missing_calendar_day_excludes_affected_windows_without_compressing_time_or_imputing_zero():
    raw = dates([float(i%7) for i in range(326)])
    result = benchmark(raw[:80]+raw[81:])
    assert result['absent_dates'] == [raw[80][0].isoformat()]
    assert result['skipped_origins'] and result['origins'] < result['scheduled_origins']
    assert all(raw[80][0].isoformat() not in [r['first_day'], r['last_day']] for r in result['folds'])
    assert all(date.fromisoformat(r['last_day'])-date.fromisoformat(r['first_day'])==timedelta(days=27) for r in result['folds'])


def test_holdout_change_cannot_change_selection_or_development_scores():
    raw = [i%7 for i in range(326)]
    before = benchmark(dates(raw))
    after = benchmark(dates(raw[:-84]+[500]*84))
    assert after['selected_on_development'] == before['selected_on_development']
    assert after['development'] == before['development']
    assert after['selected_holdout_scores'] != before['selected_holdout_scores']
    assert predict(list(range(28)),CHALLENGER) == list(range(21,28))*4

def test_undefined_wape_and_tie_do_not_report_perfect_ratio_or_promote():
    report = benchmark(dates([0.0]*326))
    assert report['development'][BASELINE]['wape'] is None
    assert report['selected_on_development']==BASELINE
    with pytest.raises(ValueError): benchmark(dates([float('nan')]+[0]*325))

def test_versioned_report_reconciles_with_real_mart():
    fresh = from_mart(DEFAULT_MART)
    saved = json.loads(DEFAULT_REPORT.read_text(encoding='utf-8'))
    assert fresh['folds'][0]['first_day'] == saved['folds'][0]['first_day']
    assert fresh['folds'][-1]['last_day'] == fresh['last_history_date'] == saved['last_history_date']
    assert fresh['selected_on_development']==saved['selected_on_development']
    assert fresh['absent_dates']==saved['absent_dates']==['2025-11-27','2025-12-25']
    assert len(fresh['skipped_origins'])==3 and len(fresh['folds'])==6
    for phase in ('development','holdout'):
        for model in (BASELINE,CHALLENGER):
            for metric in ('days','rmse_units','mae_units','wape'):
                assert isclose(fresh[phase][model][metric], saved[phase][model][metric], rel_tol=1e-11, abs_tol=1e-10)


def test_existing_next_observation_report_has_no_defined_wape_for_zero_actuals():
    from pipeline.forecast import rolling_backtest
    report = rolling_backtest([0.0]*60)
    assert report['baseline']['wape'] is None and report['baseline']['rmse']==0
    with pytest.raises(ValueError): rolling_backtest([1.0]*60+[float('inf')])


def test_both_forecasts_identify_the_exact_input_and_legacy_values_reproduce(tmp_path):
    from hashlib import sha256
    from pipeline.forecast import evaluate_mart
    from pipeline.planning_horizon import write_report
    expected = sha256(DEFAULT_MART.read_bytes()).hexdigest()
    legacy = json.loads((DEFAULT_REPORT.parent/'forecast_evaluation.json').read_text())
    assert legacy == evaluate_mart(DEFAULT_MART, tmp_path/'one-step.json')
    assert write_report(DEFAULT_MART,tmp_path/'horizon.json')['source_sales_sha256'] == expected
    assert legacy['source_sales_sha256']==expected
    assert legacy['observed_days']==326 and legacy['calendar_days']==328
