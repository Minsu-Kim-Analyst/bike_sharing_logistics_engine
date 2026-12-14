"""Time-aligned, reproducible station-hour forecasting evaluation.

No shuffled/station-ordered row splitting, and no test-period fitting of missing
weather values. Forecast features require only station, calendar and assumed
weather, permitting proper scenario inference for future hours.
"""
from __future__ import annotations
import numpy as np
import pandas as pd
from sklearn.model_selection import TimeSeriesSplit
from sklearn.metrics import mean_absolute_error
from xgboost import XGBRegressor

FEATURES=['station_id','hour_of_day','day_of_week','is_weekend','temperature_celsius','precipitation_mm','wind_speed_kmh']
WEATHER=['temperature_celsius','precipitation_mm','wind_speed_kmh']


def prepare_features(frame:pd.DataFrame)->pd.DataFrame:
    df=frame.copy()
    df['demand_hour']=pd.to_datetime(df['demand_hour'],errors='raise')
    df=df.sort_values(['demand_hour','station_id']).reset_index(drop=True)
    df['hour_of_day']=df['demand_hour'].dt.hour
    df['day_of_week']=df['demand_hour'].dt.dayofweek
    df['is_weekend']=(df['day_of_week']>=5).astype('int8')
    df['station_id']=pd.to_numeric(df['station_id'],errors='raise')
    for col in WEATHER:
        df[col]=pd.to_numeric(df[col],errors='coerce')
    return df


def fit_weather_values(train:pd.DataFrame,other:pd.DataFrame)->tuple[pd.DataFrame,pd.DataFrame,dict]:
    """Impute with training-only statistics (no future-period leakage)."""
    values={col:float(train[col].median()) if train[col].notna().any() else 0.0 for col in WEATHER}
    return (train[FEATURES].fillna(values),other[FEATURES].fillna(values),values)


def station_calendar_baseline(train: pd.DataFrame, test: pd.DataFrame) -> np.ndarray:
    """Historical station × weekday × hour mean with robust fallbacks.

    Use a vectorized join rather than slow per-row MultiIndex lookups; the
    results are identical to the previous definition on synthetic fixtures.
    Only the training subset is used to calculate the means.
    """
    keys = ['station_id', 'day_of_week', 'hour_of_day']
    by_calendar = (train.groupby(keys, as_index=False)['net_inventory_change']
                   .mean().rename(columns={'net_inventory_change': 'calendar_prediction'}))
    by_station = train.groupby('station_id')['net_inventory_change'].mean()
    overall = float(train['net_inventory_change'].mean())
    lookup = test[keys].reset_index(drop=True).merge(
        by_calendar, on=keys, how='left', sort=False, validate='many_to_one')
    by_station_lookup = test['station_id'].reset_index(drop=True).map(by_station)
    result = lookup['calendar_prediction'].fillna(by_station_lookup).fillna(overall)
    return result.to_numpy(dtype='float64')


def evaluate_time_splits(df:pd.DataFrame,n_splits:int=3)->list[dict]:
    """Split *unique calendar hours*, not contiguous station-grouped rows."""
    if df['demand_hour'].nunique()<n_splits+3:
        raise ValueError('Not enough distinct demand hours for requested time splits')
    times=np.array(sorted(df['demand_hour'].unique()))
    rows=[]
    for fold,(a,b) in enumerate(TimeSeriesSplit(n_splits=n_splits).split(times),start=1):
        train=df[df['demand_hour'].isin(times[a])].copy()
        test=df[df['demand_hour'].isin(times[b])].copy()
        assert train['demand_hour'].max()<test['demand_hour'].min(), 'Temporal overlap in evaluation'
        Xtr,Xte,_=fit_weather_values(train,test)
        model=XGBRegressor(n_estimators=150,max_depth=6,learning_rate=.08,tree_method='hist',n_jobs=4,random_state=42)
        model.fit(Xtr,train['net_inventory_change'])
        predicted=model.predict(Xte)
        baseline=station_calendar_baseline(train,test)
        rows.append({
            'fold':fold,'training_rows':len(train),'evaluation_rows':len(test),
            'train_until':str(train['demand_hour'].max()),'test_from':str(test['demand_hour'].min()),
            'model_mae':round(float(mean_absolute_error(test['net_inventory_change'],predicted)),4),
            'calendar_baseline_mae':round(float(mean_absolute_error(test['net_inventory_change'],baseline)),4),
        })
    return rows
