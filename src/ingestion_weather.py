"""Download a complete year of weather before touching PostgreSQL weather rows."""
from __future__ import annotations
import io
import os
from pathlib import Path
import pandas as pd
import requests
import psycopg2.extras
from sqlalchemy import create_engine
from sqlalchemy.engine import URL
from dotenv import load_dotenv
ROOT=Path(__file__).resolve().parents[1]
load_dotenv(ROOT/'.env')


def get_engine():
    return create_engine(URL.create('postgresql+psycopg2',username=os.getenv('DB_USER'),password=os.getenv('DB_PASS'),host=os.getenv('DB_HOST','localhost'),port=int(os.getenv('DB_PORT','5432')),database=os.getenv('DB_NAME','bike_share_dw')))


def normalize_weather_csv(body:str)->pd.DataFrame:
    data=pd.read_csv(io.StringIO(body))
    if data.empty:raise ValueError('Empty weather result')
    data.columns=[str(c).strip().lower().replace(' ','_') for c in data.columns]
    mapping={
        'temp_(°c)':'temperature_celsius',
        'precip._amount_(mm)':'precipitation_mm',
        'wind_spd_(km/h)':'wind_speed_kmh',
        'stn_press_(kpa)':'station_pressure_kpa',
    }
    time_col=next((x for x in data.columns if x.startswith('date/time')),None)
    if time_col is None:raise ValueError('Missing date/time field in weather CSV')
    data=data.rename(columns={time_col:'datetime_local',**mapping})
    if 'temperature_celsius' not in data:raise ValueError('Missing temperature field')
    for col in mapping.values():
        if col not in data:data[col]=None
    data=data[['datetime_local',*mapping.values()]]
    data['datetime_local']=pd.to_datetime(data['datetime_local'],errors='coerce')
    data=data.dropna(subset=['datetime_local'])
    for col in mapping.values():data[col]=pd.to_numeric(data[col],errors='coerce')
    return data


def ingest_full_year_weather(year:int=2025,station_id:int=51459):
    url='https://climate.weather.gc.ca/climate_data/bulk_data_e.html'
    parts=[]
    for month in range(1,13):
        r=requests.get(url,params={'format':'csv','stationID':station_id,'Year':year,'Month':month,'Day':1,'timeframe':1},timeout=90)
        r.raise_for_status()
        frame=normalize_weather_csv(r.content.decode('utf-8-sig',errors='replace'))
        if frame.empty:raise ValueError(f'No weather rows for {year}-{month:02d}; no DB rows changed')
        parts.append(frame)
    weather=pd.concat(parts,ignore_index=True).drop_duplicates('datetime_local',keep='last')
    if len(weather)<8000:raise ValueError(f'Incomplete year ({len(weather)} hourly rows); database not modified')
    rows=[]
    for time,temp,rain,wind,pressure in weather.itertuples(index=False,name=None):
        def number(v):return float(v) if pd.notna(v) else None
        rows.append((time.to_pydatetime(),number(temp),number(rain),number(wind),number(pressure)))
    conn=get_engine().raw_connection()
    try:
        with conn.cursor() as cur:
            psycopg2.extras.execute_values(cur,'''
              INSERT INTO dim_weather(datetime_local,temperature_celsius,precipitation_mm,wind_speed_kmh,station_pressure_kpa)
              VALUES %s ON CONFLICT (datetime_local) DO UPDATE SET
               temperature_celsius=EXCLUDED.temperature_celsius,
               precipitation_mm=EXCLUDED.precipitation_mm,
               wind_speed_kmh=EXCLUDED.wind_speed_kmh,
               station_pressure_kpa=EXCLUDED.station_pressure_kpa
            ''',rows,page_size=3000)
        conn.commit()
    except Exception:conn.rollback();raise
    finally:conn.close()
    print(f'Upserted {len(rows)} hourly records for {year}; missing precipitation remains null (not assumed dry).')

if __name__=='__main__':ingest_full_year_weather()
