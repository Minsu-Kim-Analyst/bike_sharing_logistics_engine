"""Reproducible, Postgres-free station-hour baseline using 2025 public trips.

This does NOT use future station availability and does not claim missed rides.
It tests whether historical station/weekday/hour patterns explain observed
net flow better than a no-flow baseline on a later chronological quarter.
"""
from __future__ import annotations
import argparse
import glob
import json
from pathlib import Path
import numpy as np
import pandas as pd
from sklearn.metrics import mean_absolute_error
from quality_policy import assess_trips
from forecast_validation import station_calendar_baseline

ROOT=Path(__file__).resolve().parents[1]


def aggregate_source_files(pattern:str,chunk_size:int=120_000)->tuple[pd.DataFrame,dict]:
    files=sorted(glob.glob(pattern,recursive=True))
    if not files:raise FileNotFoundError(f'No source trip CSVs matched {pattern}')
    groups=[]
    counts={'raw_trip_records':0,'accepted_structural_rules':0,'quarantined_structural_rules':0,'short_ride_review_only':0}
    for path in files:
        for chunk in pd.read_csv(path,encoding='latin-1',low_memory=False,chunksize=chunk_size,
                                 usecols=['Trip_Id','Trip_Duration','Start_Station_Id','Start_Time','End_Station_Id','End_Time']):
            chunk.columns=[x.strip().lower() for x in chunk.columns]
            chunk=chunk.rename(columns={'trip_duration':'trip_duration_seconds'})
            accepted,bad,audit=assess_trips(chunk)
            counts['raw_trip_records']+=audit['source_rows']
            counts['accepted_structural_rules']+=audit['accepted_rows']
            counts['quarantined_structural_rules']+=audit['quarantined_rows']
            counts['short_ride_review_only']+=audit['review_only_short_rides_under_60_seconds']
            if accepted.empty:continue
            # Build hour-level aggregate counts, without retaining trip-level IDs.
            out=accepted.groupby([accepted['start_station_id'],accepted['start_time'].dt.floor('h')]).size().rename('outbound')
            incoming=accepted.groupby([accepted['end_station_id'],accepted['end_time'].dt.floor('h')]).size().rename('inbound')
            out.index.names=incoming.index.names=['station_id','demand_hour']
            groups.append(pd.concat([out,incoming],axis=1).fillna(0))
    combined=pd.concat(groups,axis=0)
    hourly=combined.groupby(level=[0,1]).sum().reset_index()
    hourly['net_inventory_change']=hourly['inbound']-hourly['outbound']
    hourly['demand_hour']=pd.to_datetime(hourly['demand_hour'])
    hourly['day_of_week']=hourly['demand_hour'].dt.dayofweek
    hourly['hour_of_day']=hourly['demand_hour'].dt.hour
    return hourly,counts


def evaluate_holdout(hourly:pd.DataFrame,counts:dict,cutoff:str='2025-10-01')->dict:
    cutoff=pd.Timestamp(cutoff)
    train=hourly[hourly['demand_hour']<cutoff].copy()
    test=hourly[hourly['demand_hour']>=cutoff].copy()
    if train.empty or test.empty:raise ValueError('Not enough station-hour data on both sides of cutoff')
    pred=station_calendar_baseline(train,test)
    actual=test['net_inventory_change'].to_numpy(dtype='float64')
    zero=np.zeros(len(actual))
    station_mean=test['station_id'].map(train.groupby('station_id')['net_inventory_change'].mean()).fillna(0).to_numpy()
    return {
      **counts,
      'train_until':str(train['demand_hour'].max()),'test_from':str(test['demand_hour'].min()),
      'train_station_hours_observed':int(len(train)),'test_station_hours_observed':int(len(test)),
      'station_calendar_baseline_mae':round(float(mean_absolute_error(actual,pred)),4),
      'station_only_baseline_mae':round(float(mean_absolute_error(actual,station_mean)),4),
      'zero_net_flow_baseline_mae':round(float(mean_absolute_error(actual,zero)),4),
      'limitation':'Only observed, active station-hours; no true inventory snapshots, missing activity hours, weather controls or financial outcome. Historical holdout baseline only.'
    }


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--glob',default=str(ROOT/'data/raw/bikeshare-ridership-2025/**/*.csv'))
    parser.add_argument('--output',type=Path,default=ROOT/'reports/offline_flow_baseline.json')
    parser.add_argument('--cutoff',default='2025-10-01')
    args=parser.parse_args()
    hourly,counts=aggregate_source_files(args.glob)
    result=evaluate_holdout(hourly,counts,cutoff=args.cutoff)
    args.output.parent.mkdir(parents=True,exist_ok=True)
    args.output.write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8')
    print(json.dumps(result,indent=2))

if __name__=='__main__':main()
