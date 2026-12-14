"""Synthetic tests; no raw source, API or PostgreSQL required."""
import sys
import unittest
from pathlib import Path
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'src'))
from forecast_validation import station_calendar_baseline
from evaluate_calendar_xgboost_offline import make_calendar_features, evaluate_calendar_xgboost


class CalendarBenchmarkTests(unittest.TestCase):
    def test_vectorized_baseline_and_train_only_fallback(self):
        train = pd.DataFrame({'station_id': [1,1,1,2], 'day_of_week': [0,0,1,0],
                              'hour_of_day': [8,8,8,8], 'net_inventory_change': [-2,-4,2,3]})
        test = pd.DataFrame({'station_id': [1,1,2,999], 'day_of_week': [0,4,0,0],
                             'hour_of_day': [8,8,8,8]})
        # Pair-specific historic mean, station mean, pair mean, overall mean.
        self.assertTrue(np.allclose(station_calendar_baseline(train,test), [-3,-4/3,3,-.25]))

    def test_calendar_features_do_not_use_realized_target(self):
        base = pd.DataFrame({'station_id': [1,1], 'demand_hour': pd.to_datetime(['2025-01-01 10:00','2025-01-02 18:00']),
                             'hour_of_day': [10,18], 'day_of_week': [2,3], 'net_inventory_change': [-100,100]})
        altered = base.copy(); altered['net_inventory_change'] = [0,9999]
        a=make_calendar_features(base)
        b=make_calendar_features(altered)
        self.assertTrue(a[['month','hour_sin','hour_cos','day_sin','day_cos']].equals(b[['month','hour_sin','hour_cos','day_sin','day_cos']]))

    def test_holdout_rejects_empty_period(self):
        only_train = pd.DataFrame({'station_id':[1], 'demand_hour':pd.to_datetime(['2025-01-01']),
                                   'hour_of_day':[12], 'day_of_week':[2], 'net_inventory_change':[1]})
        with self.assertRaisesRegex(ValueError, 'Both earlier'):
            evaluate_calendar_xgboost(only_train)

if __name__ == '__main__':
    unittest.main()
