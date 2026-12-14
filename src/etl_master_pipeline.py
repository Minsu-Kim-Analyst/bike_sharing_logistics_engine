"""Chunked, idempotent 2025 trip ingestion with conservative data-quality rules.

No source data or borrower-like identifiers are uploaded to the repository.
"""
from __future__ import annotations
import glob
import os
from pathlib import Path
import pandas as pd
import psycopg2.extras
from dotenv import load_dotenv
from sqlalchemy import create_engine
from sqlalchemy.engine import URL
from quality_policy import assess_trips

ROOT=Path(__file__).resolve().parents[1]
load_dotenv(ROOT/'.env')
COLUMN_MAP={'trip__duration':'trip_duration_seconds','trip_duration':'trip_duration_seconds','duration':'trip_duration_seconds'}
COLUMNS=['trip_id','trip_duration_seconds','start_station_id','start_time','end_station_id','end_time','bike_id','user_type','bike_model']


def get_engine():
    return create_engine(URL.create('postgresql+psycopg2',username=os.getenv('DB_USER'),password=os.getenv('DB_PASS'),host=os.getenv('DB_HOST','localhost'),port=int(os.getenv('DB_PORT','5432')),database=os.getenv('DB_NAME','bike_share_dw')))


def normalize_batch(df:pd.DataFrame)->pd.DataFrame:
    df=df.copy()
    df.columns=[str(col).strip().lower().replace(' ','_') for col in df.columns]
    df=df.rename(columns=COLUMN_MAP)
    missing=set(COLUMNS[:6])-set(df)
    if missing:raise ValueError(f'Missing required trip fields: {sorted(missing)}')
    for optional in COLUMNS[6:]:
        if optional not in df:df[optional]=None
    return df[COLUMNS]


def insert_trips(engine,frame:pd.DataFrame)->None:
    if frame.empty:return
    prepared=frame[COLUMNS].astype(object).where(pd.notna(frame[COLUMNS]),None)
    records=list(prepared.itertuples(index=False,name=None))
    conn=engine.raw_connection()
    try:
        with conn.cursor() as cursor:
            psycopg2.extras.execute_values(cursor,'''
                INSERT INTO fact_trips(trip_id,trip_duration_seconds,start_station_id,start_time,
                                       end_station_id,end_time,bike_id,user_type,bike_model)
                VALUES %s ON CONFLICT(trip_id) DO NOTHING
            ''',records,page_size=5000)
        conn.commit()
    except Exception:conn.rollback();raise
    finally:conn.close()


def run_etl_pipeline(chunk_size:int=100_000)->dict:
    engine=get_engine()
    files=sorted(glob.glob(str(ROOT/'data/raw/bikeshare-ridership-2025/**/*.csv'),recursive=True))
    if not files:raise FileNotFoundError('Missing public 2025 trip source CSV files')
    try:
        active=set(pd.read_sql('SELECT station_id FROM dim_stations',engine)['station_id'].astype(int))
    except Exception as exc:
        raise RuntimeError('Initialize SQL and ingest stations before trip ETL; dimensions will never be replaced') from exc
    if not active:raise ValueError('Station dimension is empty: load station metadata first')
    qdir=ROOT/'data/quarantine/quality_v2'
    qdir.mkdir(parents=True,exist_ok=True)
    totals={'source_rows':0,'accepted_rows_before_dedup':0,'structural_quarantine_rows':0,'short_rides_review_only':0,'historical_station_placeholders':0}
    for source in files:
        qfile=qdir/('quarantine_'+Path(source).name)
        qfile.unlink(missing_ok=True)  # remove stale output for this input file
        for part,chunk in enumerate(pd.read_csv(source,chunksize=chunk_size,low_memory=False,encoding='latin-1'),start=1):
            df=normalize_batch(chunk)
            clean,q,audit=assess_trips(df)
            totals['source_rows']+=audit['source_rows']
            totals['accepted_rows_before_dedup']+=audit['accepted_rows']
            totals['structural_quarantine_rows']+=audit['quarantined_rows']
            totals['short_rides_review_only']+=audit['review_only_short_rides_under_60_seconds']
            if not q.empty:
                q.to_csv(qfile,index=False,mode='a',header=not qfile.exists())
            if clean.empty:continue
            clean['trip_id']=pd.to_numeric(clean['trip_id'],errors='raise').astype('int64')
            clean['start_station_id']=clean['start_station_id'].astype(int)
            clean['end_station_id']=clean['end_station_id'].astype(int)
            referenced=set(clean['start_station_id']).union(clean['end_station_id'])
            missing=referenced-active
            if missing:
                # Unknown historic stations have no assumed geolocation; prevents
                # fictitious downtown Toronto cluster from entering map feeds.
                placeholders=pd.DataFrame({'station_id':sorted(missing),'name':'Archived Station - Location Unknown',
                                           'lat':None,'lon':None,'capacity':0})
                placeholders.to_sql('dim_stations',engine,if_exists='append',index=False)
                active.update(missing)
                totals['historical_station_placeholders']+=len(missing)
            insert_trips(engine,clean)
        print('Processed',Path(source).name)
    print('ETL completed (accepted counts are pre-primary-key deduplication):',totals)
    return totals


if __name__=='__main__':run_etl_pipeline()
