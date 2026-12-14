"""Regression test for self-contained source-only station-hour benchmark."""
from __future__ import annotations
import csv
import sys
import tempfile
import unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from offline_flow_baseline import aggregate_source_files,evaluate_holdout


class OfflineBaselineTests(unittest.TestCase):
    def test_synthetic_months_are_aggregated_and_split_chronologically(self):
        with tempfile.TemporaryDirectory() as td:
            folder=Path(td)
            fields=['Trip_Id','Trip_Duration','Start_Station_Id','Start_Time','End_Station_Id','End_Time']
            rows=[
                ('1',500,10,'2025-09-29 09:00:00',20,'2025-09-29 09:08:20'),
                ('2',500,10,'2025-09-30 09:00:00',20,'2025-09-30 09:08:20'),
                ('3',500,10,'2025-10-01 09:00:00',20,'2025-10-01 09:08:20'),
                ('4',500,20,'2025-10-02 09:00:00',10,'2025-10-02 09:08:20'),
                ('5',-5,10,'2025-10-02 11:00:00',20,'2025-10-02 11:00:00'),
            ]
            csv_file=folder/'small.csv'
            with csv_file.open('w',newline='',encoding='latin-1') as f:
                writer=csv.writer(f);writer.writerow(fields);writer.writerows(rows)
            hourly,counts=aggregate_source_files(str(folder/'*.csv'),chunk_size=2)
            self.assertEqual(counts['raw_trip_records'],5)
            self.assertEqual(counts['quarantined_structural_rules'],1)
            result=evaluate_holdout(hourly,counts,cutoff='2025-10-01')
            self.assertGreater(result['train_station_hours_observed'],0)
            self.assertGreater(result['test_station_hours_observed'],0)
            self.assertLess(result['train_until'],result['test_from'])
            self.assertGreaterEqual(result['station_calendar_baseline_mae'],0)

    def test_missing_csv_is_explicit_error(self):
        with self.assertRaises(FileNotFoundError):
            aggregate_source_files('/absolutely/missing/open_data/*.csv')

if __name__=='__main__':unittest.main()
