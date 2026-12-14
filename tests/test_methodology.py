import sys
from pathlib import Path
import unittest
import pandas as pd
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from quality_policy import assess_trips
from forecast_validation import prepare_features,fit_weather_values,station_calendar_baseline,evaluate_time_splits

class TripPolicyTests(unittest.TestCase):
 def test_long_and_short_trip_are_review_only(self):
  rows=[dict(trip_id=i,start_station_id=1,end_station_id=2,start_time='2025-01-01 10:00:00',end_time='2025-01-01 10:45:00',trip_duration_seconds=v) for i,v in enumerate([10,120,150,170,180,100000],1)]
  rows.append(dict(trip_id=7,start_station_id=1,end_station_id=2,start_time='2025-01-01 10:00:00',end_time='2025-01-01 10:45:00',trip_duration_seconds=-1))
  good,bad,s=assess_trips(pd.DataFrame(rows))
  self.assertEqual((len(good),len(bad)),(6,1))
  self.assertEqual(s['review_only_short_rides_under_60_seconds'],1)
  self.assertEqual(s['review_only_iqr_long_rides'],1)
 def test_missing_schema_is_failure(self):
  with self.assertRaises(ValueError):assess_trips(pd.DataFrame({'x':[1]}))

class ValidationTests(unittest.TestCase):
 def test_time_split_is_global_not_station_grouped(self):
  rows=[]
  for day in range(15):
   for station in (1,2,3):
    rows.append(dict(station_id=station,demand_hour=pd.Timestamp('2025-01-01')+pd.Timedelta(days=day),net_inventory_change=day%4-station,temperature_celsius=4,precipitation_mm=0,wind_speed_kmh=5))
  df=prepare_features(pd.DataFrame(rows))
  result=evaluate_time_splits(df,n_splits=2)
  self.assertEqual(len(result),2)
  self.assertTrue(all(x['train_until']<x['test_from'] for x in result))
 def test_weather_missing_filled_using_train_only(self):
  df=prepare_features(pd.DataFrame([
    dict(station_id=1,demand_hour='2025-01-01',net_inventory_change=1,temperature_celsius=12,precipitation_mm=0,wind_speed_kmh=5),
    dict(station_id=1,demand_hour='2025-01-02',net_inventory_change=2,temperature_celsius=100,precipitation_mm=None,wind_speed_kmh=100)]))
  train,test,vals=fit_weather_values(df.iloc[:1],df.iloc[1:])
  self.assertEqual(vals['precipitation_mm'],0)
  self.assertEqual(float(test['precipitation_mm'].iloc[0]),0)
if __name__=='__main__':unittest.main()
