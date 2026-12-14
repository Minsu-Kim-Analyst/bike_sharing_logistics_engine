"""Fetch current station metadata and upsert safely into a pre-created dimension."""
from __future__ import annotations
import os
from pathlib import Path
import requests
import pandas as pd
import psycopg2.extras
from sqlalchemy import create_engine
from sqlalchemy.engine import URL
from dotenv import load_dotenv
ROOT=Path(__file__).resolve().parents[1]
load_dotenv(ROOT/'.env')


def get_engine():
    return create_engine(URL.create('postgresql+psycopg2',username=os.getenv('DB_USER'),password=os.getenv('DB_PASS'),host=os.getenv('DB_HOST','localhost'),port=int(os.getenv('DB_PORT','5432')),database=os.getenv('DB_NAME','bike_share_dw')))



def normalize_station_name(value):
    """Extract a human-readable display name from GBFS v2 or v3 metadata.

    GBFS 3.0 represents translatable names as lists of localized objects.
    Prefer English when present, then the first nonempty translation.
    """
    if isinstance(value, str):
        if value.strip():
            return value.strip()
    elif isinstance(value, list):
        candidates = []
        for entry in value:
            if not isinstance(entry, dict):
                continue
            name = entry.get('text')
            if isinstance(name, str) and name.strip():
                language = str(entry.get('language', '')).lower()
                candidates.append((language, name.strip()))
        for language, name in candidates:
            if language == 'en' or language.startswith('en-'):
                return name
        if candidates:
            return candidates[0][1]
    raise ValueError('Station name must be a nonempty string or GBFS localized-name list')


def fetch_station_data():
    url='https://toronto.publicbikesystem.net/customer/gbfs/v3.0/station_information'
    response=requests.get(url,timeout=35)
    response.raise_for_status()
    stations=response.json()['data']['stations']
    df=pd.DataFrame(stations)[['station_id','name','lat','lon','capacity']].copy()
    df['station_id']=df['station_id'].astype(int)
    df['name']=df['name'].apply(normalize_station_name)
    df['capacity']=df['capacity'].fillna(0).astype(int)
    if df.empty:raise ValueError('Station API returned no stations')
    return df


def upsert_stations(df:pd.DataFrame):
    engine=get_engine();connection=engine.raw_connection()
    rows=[(int(i),normalize_station_name(n),float(lat) if pd.notna(lat) else None,float(lon) if pd.notna(lon) else None,int(cap)) for i,n,lat,lon,cap in df[['station_id','name','lat','lon','capacity']].itertuples(index=False,name=None)]
    try:
        with connection.cursor() as cursor:
            psycopg2.extras.execute_values(cursor,'''
                INSERT INTO dim_stations(station_id,name,lat,lon,capacity) VALUES %s
                ON CONFLICT(station_id) DO UPDATE SET
                 name=EXCLUDED.name,lat=EXCLUDED.lat,lon=EXCLUDED.lon,capacity=EXCLUDED.capacity
            ''',rows,page_size=1000)
        connection.commit()
    except Exception:connection.rollback();raise
    finally:connection.close()


if __name__=='__main__':
    result=fetch_station_data()
    raw=ROOT/'data/raw/dim_stations_raw.csv'
    raw.parent.mkdir(parents=True,exist_ok=True)
    result.to_csv(raw,index=False)
    upsert_stations(result)
    print(f'Upserted {len(result)} active stations without dropping dimension constraints')
