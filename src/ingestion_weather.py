"""Download a complete year of weather before touching PostgreSQL weather rows."""
from __future__ import annotations
import io
import csv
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
    """Read ECCC hourly CSV, which may begin with metadata/preamble rows.

    Find the real column header rather than assuming it is the first line.
    Refuse non-CSV/server error pages rather than accidentally importing them.
    """
    if not isinstance(body, str) or not body.strip():
        raise ValueError('Empty ECCC response, expected an hourly climate CSV')
    lines = body.lstrip('\ufeff').splitlines(keepends=True)
    header_line = None
    for i, line in enumerate(lines[:150]):
        try:
            headings = next(csv.reader([line]))
        except csv.Error:
            continue
        fields = [str(field).strip().lower() for field in headings]
        if len(fields) >= 2 and any(field.startswith('date/time') for field in fields) and any(
            field.startswith('temp ') or field.startswith('temp(') for field in fields
        ):
            header_line = i
            break
    if header_line is None:
        snippet = ' '.join(body[:250].split())
        raise ValueError(
            f'ECCC response lacks an hourly CSV Date/Time + Temp header. '
            f'Possible API error or changed response format. First characters: {snippet!r}'
        )
    try:
        data = pd.read_csv(io.StringIO(''.join(lines[header_line:])), low_memory=False)
    except pd.errors.ParserError as exc:
        raise ValueError(f'ECCC hourly CSV body is malformed after header line {header_line + 1}: {exc}') from exc
    if data.empty:
        raise ValueError('Empty hourly weather CSV after header')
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
        try:
            frame=normalize_weather_csv(r.content.decode('utf-8-sig',errors='replace'))
        except ValueError as exc:
            raise ValueError(
                f'Cannot parse ECCC station {station_id}, {year}-{month:02d} '
                f'(HTTP {r.status_code}, Content-Type {r.headers.get("content-type", "unknown")!r}): {exc}. '
                'No weather database rows have been changed.'
            ) from exc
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
