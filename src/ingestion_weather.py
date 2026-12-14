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


GEOMET_HOURLY_URL = 'https://api.weather.gc.ca/collections/climate-hourly/items'
# Toronto International A/Pearson. Legacy Historical Climate Data stationID 51459
# corresponds to permanent seven-digit CLIMATE_IDENTIFIER 6158731 in GeoMet.
KNOWN_CLIMATE_IDS = {51459: '6158731'}


def normalize_geomet_hourly(payload, climate_identifier: str, year: int, month: int) -> pd.DataFrame:
    """Validate station/month and normalize GeoMet OGC GeoJSON hourly features."""
    if not isinstance(payload, dict) or not isinstance(payload.get('features'), list):
        raise ValueError('GeoMet did not return a GeoJSON FeatureCollection with features')
    features = payload['features']
    if not features:
        raise ValueError(f'GeoMet returned zero features for {climate_identifier} {year}-{month:02d}')
    matched = payload.get('numberMatched')
    if isinstance(matched, int) and matched > len(features):
        raise ValueError(
            f'GeoMet response truncated: {len(features)} returned but {matched} matched; '
            'pagination is required rather than importing partial weather'
        )
    rows = []
    for feature in features:
        props = feature.get('properties') if isinstance(feature, dict) else None
        if not isinstance(props, dict):
            raise ValueError('GeoMet returned a feature without properties')
        if str(props.get('CLIMATE_IDENTIFIER', '')) != str(climate_identifier):
            raise ValueError(f'Unexpected GeoMet station identifier {props.get("CLIMATE_IDENTIFIER")!r}')
        rows.append({
            'datetime_local': props.get('LOCAL_DATE'),
            'temperature_celsius': props.get('TEMP'),
            'precipitation_mm': props.get('PRECIP_AMOUNT'),
            'wind_speed_kmh': props.get('WIND_SPEED'),
            'station_pressure_kpa': props.get('STATION_PRESSURE'),
        })
    data = pd.DataFrame(rows)
    data['datetime_local'] = pd.to_datetime(data['datetime_local'], errors='coerce')
    if data['datetime_local'].isna().any():
        raise ValueError(f'GeoMet returned invalid LOCAL_DATE timestamps for {year}-{month:02d}')
    if not ((data['datetime_local'].dt.year == year) & (data['datetime_local'].dt.month == month)).all():
        raise ValueError(f'GeoMet returned observations outside requested month {year}-{month:02d}')
    if data['datetime_local'].duplicated().any():
        raise ValueError(f'Duplicate local station-hour observations for {year}-{month:02d}')
    for col in ('temperature_celsius', 'precipitation_mm', 'wind_speed_kmh', 'station_pressure_kpa'):
        data[col] = pd.to_numeric(data[col], errors='coerce')
    if data['temperature_celsius'].notna().sum() == 0:
        raise ValueError(f'GeoMet provided no temperature readings for {year}-{month:02d}')
    if len(data) < 600:
        raise ValueError(f'Incomplete month {year}-{month:02d}: only {len(data)} station-hours')
    return data


def fetch_month_geomet(year: int, month: int, climate_identifier: str) -> pd.DataFrame:
    """Use official GeoMet OGC API, not legacy bulk_data_e.html HTML responses."""
    cql_filter = (
        f"properties.CLIMATE_IDENTIFIER = '{climate_identifier}' "
        f"AND properties.LOCAL_YEAR = {year} AND properties.LOCAL_MONTH = {month}"
    )
    response = requests.get(
        GEOMET_HOURLY_URL,
        params={'filter': cql_filter, 'f': 'json', 'lang': 'en', 'limit': 1000},
        timeout=90,
    )
    response.raise_for_status()
    media_type = response.headers.get('content-type', '').lower()
    if 'json' not in media_type:
        raise ValueError(
            f'GeoMet returned {media_type or "unknown content type"} for '
            f'{year}-{month:02d}, not JSON (HTTP {response.status_code}). '
            f'First characters: {" ".join(response.text[:120].split())!r}'
        )
    try:
        payload = response.json()
    except ValueError as exc:
        raise ValueError(f'GeoMet response contained invalid JSON for {year}-{month:02d}') from exc
    return normalize_geomet_hourly(payload, climate_identifier, year, month)


def ingest_full_year_weather(year: int = 2025, station_id: int = 51459):
    """Fully validate all 12 months before changing dim_weather."""
    if station_id not in KNOWN_CLIMATE_IDS:
        raise ValueError(f'No verified GeoMet climate identifier mapping for legacy station {station_id}')
    climate_identifier = KNOWN_CLIMATE_IDS[station_id]
    parts = []
    for month in range(1, 13):
        try:
            frame = fetch_month_geomet(year, month, climate_identifier)
        except Exception as exc:
            raise RuntimeError(
                f'Failed GeoMet hourly fetch for {year}-{month:02d}, '
                f'legacy station {station_id}, climate ID {climate_identifier}; '
                'weather database is unchanged'
            ) from exc
        print(f'Fetched {year}-{month:02d}: {len(frame)} GeoMet station-hours')
        parts.append(frame)
    weather = pd.concat(parts, ignore_index=True).sort_values('datetime_local')
    if weather['datetime_local'].duplicated().any():
        raise ValueError('Duplicate weather station-hours across months; database unchanged')
    if len(weather) < 8000:
        raise ValueError(f'Incomplete year ({len(weather)} hourly rows); database not modified')
    rows = []
    for time, temp, rain, wind, pressure in weather.itertuples(index=False, name=None):
        def number(v):
            return float(v) if pd.notna(v) else None
        rows.append((time.to_pydatetime(), number(temp), number(rain), number(wind), number(pressure)))
    conn = get_engine().raw_connection()
    try:
        with conn.cursor() as cur:
            psycopg2.extras.execute_values(cur, '''
              INSERT INTO dim_weather(datetime_local,temperature_celsius,precipitation_mm,wind_speed_kmh,station_pressure_kpa)
              VALUES %s ON CONFLICT (datetime_local) DO UPDATE SET
               temperature_celsius=EXCLUDED.temperature_celsius,
               precipitation_mm=EXCLUDED.precipitation_mm,
               wind_speed_kmh=EXCLUDED.wind_speed_kmh,
               station_pressure_kpa=EXCLUDED.station_pressure_kpa
            ''', rows, page_size=3000)
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()
    print(
        f'Upserted {len(rows)} local-standard-time weather hours for {year} '
        f'(Toronto Intl A, CLIMATE_IDENTIFIER {climate_identifier}); '
        'missing precipitation remains null.'
    )

if __name__=='__main__':ingest_full_year_weather()
