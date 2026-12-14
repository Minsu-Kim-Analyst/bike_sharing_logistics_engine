"""Separate demonstrably invalid bike-share rows from review-only anomalies.

Long or short rides are not inherently corrupted sensor readings. This module
keeps them for sensitivity analysis while quarantining invalid keys, times or
negative durations.
"""
from __future__ import annotations
import pandas as pd

REQUIRED = ('trip_id','trip_duration_seconds','start_station_id','end_station_id','start_time','end_time')


def assess_trips(frame: pd.DataFrame) -> tuple[pd.DataFrame,pd.DataFrame,dict]:
    missing=set(REQUIRED)-set(frame.columns)
    if missing:
        raise ValueError(f'Missing required trip fields: {sorted(missing)}')
    df=frame.copy()
    duration=pd.to_numeric(df['trip_duration_seconds'],errors='coerce')
    start=pd.to_datetime(df['start_time'],errors='coerce')
    end=pd.to_datetime(df['end_time'],errors='coerce')
    invalid_id=pd.to_numeric(df['trip_id'],errors='coerce').isna() | pd.to_numeric(df['start_station_id'],errors='coerce').isna() | pd.to_numeric(df['end_station_id'],errors='coerce').isna()
    invalid_time=start.isna() | end.isna() | (end<start)
    bad_duration=duration.isna() | duration.lt(0)
    reasons=pd.Series(pd.NA,index=df.index,dtype='string')
    reasons.loc[invalid_id]='ERR_MISSING_TRIP_OR_STATION_ID'
    reasons.loc[reasons.isna() & invalid_time]='ERR_INVALID_TRIP_TIMESTAMP'
    reasons.loc[reasons.isna() & bad_duration]='ERR_INVALID_DURATION'
    rejected=reasons.notna()
    q=df.loc[rejected].copy()
    q['quarantine_reason']=reasons.loc[rejected]
    clean=df.loc[~rejected].copy()
    clean['trip_duration_seconds']=duration.loc[~rejected]
    clean['start_time']=start.loc[~rejected]
    clean['end_time']=end.loc[~rejected]
    # Informational flags are non-exclusive, not exclusion criteria.
    valid_dur=duration.loc[~rejected]
    if len(valid_dur):
        q1,q3=valid_dur.quantile([0.25,0.75]);upper=q3+1.5*(q3-q1)
    else:upper=float('nan')
    stats={
        'source_rows':int(len(df)),
        'accepted_rows':int(len(clean)),
        'quarantined_rows':int(len(q)),
        'primary_rejection_reasons':{str(k):int(v) for k,v in reasons.dropna().value_counts().items()},
        'review_only_short_rides_under_60_seconds':int((valid_dur<60).sum()),
        'review_only_iqr_long_rides':int((valid_dur>upper).sum()),
        'duration_upper_iqr_seconds':float(upper),
        'policy':'Duration IQR and short rides are review-only; they are not labelled corrupted.',
    }
    return clean,q,stats
