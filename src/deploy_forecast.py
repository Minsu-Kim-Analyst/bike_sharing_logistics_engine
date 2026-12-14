"""Persist clearly-labelled hypothetical weather-scenario net-flow estimates.

The model cannot determine whether a station will be empty or full without
observed initial inventory and dock availability.
"""
from __future__ import annotations
import argparse
import datetime as dt
from pathlib import Path
import os
import joblib
import pandas as pd
import psycopg2.extras
from sqlalchemy import create_engine
from sqlalchemy.engine import URL
from dotenv import load_dotenv

ROOT=Path(__file__).resolve().parents[1]
load_dotenv(ROOT/'.env')


def get_engine():
    return create_engine(URL.create('postgresql+psycopg2',username=os.getenv('DB_USER'),password=os.getenv('DB_PASS'),host=os.getenv('DB_HOST','localhost'),port=int(os.getenv('DB_PORT','5432')),database=os.getenv('DB_NAME','bike_share_dw')))


def build_scenario_frame(stations:pd.Series,start:dt.datetime,days:int=3,temp_c:float=32.0)->pd.DataFrame:
    if days<=0 or days>14:raise ValueError('Scenario horizon must be 1–14 days')
    times=pd.date_range(start,periods=days*24,freq='h')
    grid=pd.MultiIndex.from_product([times,stations.dropna().unique()],names=['forecast_datetime','station_id']).to_frame(index=False)
    grid['hour_of_day']=grid['forecast_datetime'].dt.hour
    grid['day_of_week']=grid['forecast_datetime'].dt.dayofweek
    grid['is_weekend']=(grid['day_of_week']>=5).astype(int)
    grid['temperature_celsius']=temp_c
    grid['precipitation_mm']=0.0
    grid['wind_speed_kmh']=5.0
    return grid


def deploy_scenario_forecast(start_date:dt.datetime,days:int=3,temp_c:float=32.0):
    from forecast_validation import FEATURES
    engine=get_engine()
    file=ROOT/'models/validated_calendar_model.joblib'
    if not file.exists():raise FileNotFoundError(f'Run src/train_model.py to create {file}; legacy model is incompatible')
    obj=joblib.load(file)
    if obj.get('features')!=FEATURES:raise ValueError('Saved model feature specification differs from current forecast code')
    stations=pd.read_sql('SELECT station_id FROM dim_stations WHERE capacity > 0',engine)['station_id']
    frame=build_scenario_frame(stations,start_date,days,temp_c)
    frame['predicted_net_inventory_change']=obj['model'].predict(frame[FEATURES]).round(2)
    # Preserve the declared fact_forecasts primary key; never to_sql(replace).
    rows=[(t.to_pydatetime(),int(s),float(v)) for t,s,v in frame[['forecast_datetime','station_id','predicted_net_inventory_change']].itertuples(index=False,name=None)]
    if not rows:raise ValueError('No stations available for scenario')
    conn=engine.raw_connection()
    try:
        with conn.cursor() as cursor:
            psycopg2.extras.execute_values(cursor,'''
                INSERT INTO fact_forecasts(forecast_datetime,station_id,predicted_net_inventory_change)
                VALUES %s
                ON CONFLICT (forecast_datetime,station_id) DO UPDATE
                SET predicted_net_inventory_change=EXCLUDED.predicted_net_inventory_change
            ''',rows,page_size=5000)
        conn.commit()
    except Exception:
        conn.rollback();raise
    finally:conn.close()
    print(f'Stored {len(rows):,} hypothetical station-hour net-flow forecasts (not confirmed stockouts).')


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--start-date',default='2027-07-02',help='Scenario start in YYYY-MM-DD')
    parser.add_argument('--days',type=int,default=3)
    parser.add_argument('--temperature-c',type=float,default=32)
    a=parser.parse_args()
    deploy_scenario_forecast(dt.datetime.fromisoformat(a.start_date),a.days,a.temperature_c)

if __name__=='__main__':main()
