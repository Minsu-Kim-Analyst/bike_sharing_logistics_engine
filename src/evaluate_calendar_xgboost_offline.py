"""Database-free experiment comparing calendar-only XGBoost to a simpler baseline.

The results measure *observed* station-hour arrivals minus departures, not bike
availability, lost demand, dispatch performance, or verified truck movements.

Reproduce from the public 2025 monthly trip CSVs, with no weather API or DB:
    python src/evaluate_calendar_xgboost_offline.py
"""
from __future__ import annotations
import argparse
import json
from pathlib import Path
import numpy as np
import pandas as pd
from sklearn.metrics import mean_absolute_error
from xgboost import XGBRegressor
from offline_flow_baseline import aggregate_source_files
from forecast_validation import station_calendar_baseline

ROOT = Path(__file__).resolve().parents[1]
COLS = ['station_id', 'month', 'hour_of_day', 'day_of_week', 'hour_sin',
        'hour_cos', 'day_sin', 'day_cos']


def make_calendar_features(frame: pd.DataFrame) -> pd.DataFrame:
    """Features available for a future *calendar scenario* without seeing actual rides."""
    df = frame.copy()
    df['station_id'] = pd.to_numeric(df['station_id'], errors='raise').astype('float32')
    df['month'] = df['demand_hour'].dt.month.astype('int8')
    df['hour_sin'] = np.sin(2 * np.pi * df['hour_of_day'] / 24).astype('float32')
    df['hour_cos'] = np.cos(2 * np.pi * df['hour_of_day'] / 24).astype('float32')
    df['day_sin'] = np.sin(2 * np.pi * df['day_of_week'] / 7).astype('float32')
    df['day_cos'] = np.cos(2 * np.pi * df['day_of_week'] / 7).astype('float32')
    return df


def evaluate_calendar_xgboost(hourly: pd.DataFrame, cutoff: str = '2025-10-01',
                              max_train: int = 950000, seed: int = 2026) -> dict:
    if max_train <= 0:
        raise ValueError('max_train must be positive')
    boundary = pd.Timestamp(cutoff)
    train = hourly[hourly['demand_hour'] < boundary]
    test = hourly[hourly['demand_hour'] >= boundary]
    if train.empty or test.empty:
        raise ValueError('Both earlier training and later test periods are required')
    if train['demand_hour'].max() >= test['demand_hour'].min():
        raise AssertionError('Training must finish before the test period')
    Xtrain = make_calendar_features(train)
    Xtest = make_calendar_features(test)
    sampled = Xtrain.sample(n=min(max_train, len(Xtrain)), random_state=seed)
    model = XGBRegressor(n_estimators=160, max_depth=6, learning_rate=0.07,
                         subsample=0.85, colsample_bytree=0.9, tree_method='hist',
                         n_jobs=4, random_state=seed, reg_lambda=3)
    model.fit(sampled[COLS], sampled['net_inventory_change'])
    y = Xtest['net_inventory_change'].to_numpy(dtype='float32')
    predictions = model.predict(Xtest[COLS])
    baseline = station_calendar_baseline(train, test)
    return {
        'objective': 'Observed station-hour net movement; not actual inventory or lost demand',
        'train_start': str(train['demand_hour'].min()),
        'train_end': str(train['demand_hour'].max()),
        'test_start': str(test['demand_hour'].min()),
        'test_end': str(test['demand_hour'].max()),
        'training_station_hours_available': int(len(train)),
        'training_station_hours_sampled_for_xgb': int(len(sampled)),
        'test_observed_station_hours': int(len(test)),
        'xgb_calendar_only_mae': round(float(mean_absolute_error(y, predictions)), 4),
        'historical_station_calendar_baseline_mae': round(float(mean_absolute_error(y, baseline)), 4),
        'zero_net_flow_mae': round(float(mean_absolute_error(y, np.zeros_like(y))), 4),
        'xgb_features': COLS,
        'caution': 'XGBoost uses a fixed subset of earlier station-hours; baseline uses all earlier rows. No weather, zero-activity hours or true inventory. Overnight trip arrivals may extend into early January.',
    }


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--glob', default=str(ROOT / 'data/raw/bikeshare-ridership-2025/**/*.csv'))
    parser.add_argument('--cutoff', default='2025-10-01')
    parser.add_argument('--max-train', type=int, default=950000)
    parser.add_argument('--output', type=Path, default=ROOT / 'reports/offline_calendar_xgboost.json')
    args = parser.parse_args(argv)
    hourly, counts = aggregate_source_files(args.glob)
    report = {**counts, **evaluate_calendar_xgboost(hourly, cutoff=args.cutoff, max_train=args.max_train)}
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2) + '\n', encoding='utf-8')
    print(json.dumps(report, indent=2))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
