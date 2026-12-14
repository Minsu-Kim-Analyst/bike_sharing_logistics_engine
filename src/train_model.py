"""Train a calendar/weather scenario model with globally chronological validation.

Predicted station net flow is not an observed stockout or lost-revenue metric.
"""
from __future__ import annotations
import json
from pathlib import Path
import pandas as pd
import joblib
from sqlalchemy import create_engine
from sqlalchemy.engine import URL
import os
from dotenv import load_dotenv
from forecast_validation import FEATURES, WEATHER, prepare_features, fit_weather_values, evaluate_time_splits

ROOT=Path(__file__).resolve().parents[1]
load_dotenv(ROOT/'.env')


def get_engine():
    return create_engine(URL.create('postgresql+psycopg2',username=os.getenv('DB_USER'),password=os.getenv('DB_PASS'),host=os.getenv('DB_HOST','localhost'),port=int(os.getenv('DB_PORT','5432')),database=os.getenv('DB_NAME','bike_share_dw')))


def train_inventory_optimization_model():
    engine=get_engine()
    query='''SELECT v.station_id, v.demand_hour, v.net_inventory_change,
                    w.temperature_celsius, w.precipitation_mm, w.wind_speed_kmh
             FROM view_hourly_inventory_delta v
             LEFT JOIN dim_weather w ON v.demand_hour = w.datetime_local
             ORDER BY v.demand_hour, v.station_id'''
    df=prepare_features(pd.read_sql(query,engine))
    folds=evaluate_time_splits(df,n_splits=3)
    for fold in folds:
        print(f"Fold {fold['fold']}: model MAE {fold['model_mae']:.3f}; historical calendar baseline {fold['calendar_baseline_mae']:.3f} bikes/station-hour")
    # Distinct future-time blocks were used for validation; now train on
    # all available historical periods for a separately labelled scenario.
    from xgboost import XGBRegressor
    values={name:float(df[name].median()) if df[name].notna().any() else 0.0 for name in WEATHER}
    X=df[FEATURES].fillna(values)
    y=df['net_inventory_change']
    model=XGBRegressor(n_estimators=150,max_depth=6,learning_rate=.08,tree_method='hist',n_jobs=4,random_state=42)
    model.fit(X,y)
    model_path=ROOT/'models/validated_calendar_model.joblib'
    model_path.parent.mkdir(parents=True,exist_ok=True)
    joblib.dump({'model':model,'weather_fill':values,'features':FEATURES,'purpose':'station-hour scenario net flow, not stockout prediction'},model_path)
    report={'folds':folds,'feature_set':FEATURES,'forecast_horizon_note':'Only calendar and assumed weather inputs are used; not actual future trip volumes.',
            'sampling_note':'Only station-hours occurring in fact_trips are evaluated; all-zero activity hours require a full station-time panel to model.',
            'caution':'Do not reuse the old reported MAE until new evaluation is independently verified.'}
    path=ROOT/'reports/bike_forecast_validation.json'
    path.parent.mkdir(parents=True,exist_ok=True)
    path.write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8')
    print(f'Wrote {path} and {model_path}')
    return report

if __name__=='__main__':train_inventory_optimization_model()
