-- Read-only diagnostic for the December 2026 "Missing weather" CSV.
-- Run on the revised isolated database; no data are modified.
-- A null precipitation value is NOT equivalent to 0 mm ("Dry").
SELECT COUNT(*) AS weather_hours,
       COUNT(temperature_celsius) AS temp_hours,
       COUNT(precipitation_mm) AS precip_hours,
       COUNT(wind_speed_kmh) AS wind_hours,
       MIN(datetime_local) AS first_weather_hour,
       MAX(datetime_local) AS last_weather_hour
FROM dim_weather;

WITH coverage AS (
 SELECT COUNT(*)::bigint AS observed_station_hours,
        COUNT(w.datetime_local)::bigint AS joined_station_hours,
        COUNT(w.temperature_celsius)::bigint AS joined_temp_hours,
        COUNT(w.precipitation_mm)::bigint AS joined_precip_hours,
        COUNT(w.wind_speed_kmh)::bigint AS joined_wind_hours
 FROM view_hourly_inventory_delta v
 LEFT JOIN dim_weather w ON v.demand_hour = w.datetime_local
)
SELECT *,
       ROUND(100.0 * joined_station_hours / NULLIF(observed_station_hours,0),2) AS joined_pct,
       ROUND(100.0 * joined_temp_hours / NULLIF(observed_station_hours,0),2) AS temp_pct,
       ROUND(100.0 * joined_precip_hours / NULLIF(observed_station_hours,0),2) AS precip_pct,
       ROUND(100.0 * joined_wind_hours / NULLIF(observed_station_hours,0),2) AS wind_pct
FROM coverage;

-- Display the actual precipitation labels, including a missing-data bucket.
-- Do not report weather effects unless the missingness and join coverage
-- are acceptable and the temporal evaluation is rerun on verified fields.
SELECT * FROM view_tableau_weather ORDER BY weather_condition;
