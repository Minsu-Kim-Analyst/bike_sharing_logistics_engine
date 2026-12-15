"""Offline structural-policy regression tests; no local database needed.

Historical DB tests incorrectly rejected all rides under 60 seconds, contrary
to the current review-only policy. CI must discover this file too.
"""
import sys
import unittest
from pathlib import Path
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from quality_policy import assess_trips

class DataQualityContractTests(unittest.TestCase):
    def frame(self):
        return pd.DataFrame([
            dict(trip_id=1, start_station_id=11, end_station_id=12,
                 start_time="2025-01-01 09:00:00", end_time="2025-01-01 09:00:20",
                 trip_duration_seconds=20),
            dict(trip_id=2, start_station_id=11, end_station_id=12,
                 start_time="2025-01-01 09:00:00", end_time="2025-01-01 09:20:00",
                 trip_duration_seconds=1200),
            dict(trip_id=3, start_station_id=11, end_station_id=12,
                 start_time="2025-01-01 09:00:00", end_time="2025-01-01 09:20:00",
                 trip_duration_seconds=-1),
            dict(trip_id=4, start_station_id=None, end_station_id=12,
                 start_time="2025-01-01 09:00:00", end_time="2025-01-01 09:20:00",
                 trip_duration_seconds=1200),
        ])

    def test_short_ride_is_review_only_not_rejected(self):
        clean, quarantine, audit = assess_trips(self.frame())
        self.assertEqual(set(clean["trip_id"]), {1, 2})
        self.assertEqual(set(quarantine["trip_id"]), {3, 4})
        self.assertEqual(audit["review_only_short_rides_under_60_seconds"], 1)

    def test_invalid_time_is_quarantined(self):
        rows = self.frame().iloc[:1].copy()
        rows.loc[rows.index[0], "end_time"] = "2024-12-31 09:00:00"
        good, bad, _ = assess_trips(rows)
        self.assertTrue(good.empty)
        self.assertEqual(bad["quarantine_reason"].iloc[0], "ERR_INVALID_TRIP_TIMESTAMP")

    def test_missing_required_schema_fails(self):
        with self.assertRaisesRegex(ValueError, "Missing required"):
            assess_trips(pd.DataFrame({"x": [1]}))

if __name__ == "__main__":
    unittest.main()
