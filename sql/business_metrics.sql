-- Reporting views: metrics describe observed trips and net movements.
-- They do not claim stockouts, truck moves, or lost fare revenue.
DROP VIEW IF EXISTS view_tableau_weather CASCADE;
DROP VIEW IF EXISTS view_tableau_archetypes CASCADE;
DROP VIEW IF EXISTS view_tableau_temporal CASCADE;
DROP VIEW IF EXISTS view_tableau_scorecard CASCADE;
DROP VIEW IF EXISTS view_asset_trajectories CASCADE;
DROP VIEW IF EXISTS view_hourly_inventory_delta CASCADE;

CREATE VIEW view_hourly_inventory_delta AS
WITH outbound AS (
    SELECT start_station_id AS station_id, DATE_TRUNC('hour', start_time) AS demand_hour,
           COUNT(*) AS outbound_volume
    FROM fact_trips GROUP BY 1,2
), inbound AS (
    SELECT end_station_id AS station_id, DATE_TRUNC('hour', end_time) AS demand_hour,
           COUNT(*) AS inbound_volume
    FROM fact_trips GROUP BY 1,2
)
SELECT COALESCE(o.station_id,i.station_id) AS station_id,
       COALESCE(o.demand_hour,i.demand_hour) AS demand_hour,
       COALESCE(i.inbound_volume,0) AS inbound_volume,
       COALESCE(o.outbound_volume,0) AS outbound_volume,
       COALESCE(i.inbound_volume,0)-COALESCE(o.outbound_volume,0) AS net_inventory_change
FROM outbound o FULL OUTER JOIN inbound i
ON o.station_id=i.station_id AND o.demand_hour=i.demand_hour;

-- A mismatch could represent truck rebalancing, recording error, maintenance,
-- or a missing ride. Do not label these records confirmed truck movements.
CREATE VIEW view_asset_trajectories AS
WITH consecutive AS (
    SELECT bike_id,start_station_id,start_time,
      LAG(end_station_id) OVER (PARTITION BY bike_id ORDER BY start_time) AS previous_end_station_id
    FROM fact_trips WHERE bike_id IS NOT NULL
)
SELECT bike_id,start_time,CASE WHEN previous_end_station_id IS NULL THEN 0
     WHEN start_station_id IS DISTINCT FROM previous_end_station_id THEN 1 ELSE 0 END
     AS location_discontinuity_flag
FROM consecutive;

CREATE VIEW view_tableau_scorecard AS
SELECT (SELECT COUNT(*) FROM dim_stations) AS total_network_stations,
       (SELECT COUNT(*) FROM fact_trips) AS total_historical_trips,
       (SELECT COUNT(*) FROM view_asset_trajectories WHERE location_discontinuity_flag=1)
         AS location_discontinuities_review_only,
       COALESCE(SUM(GREATEST(0,-net_inventory_change)),0) AS observed_hourly_net_outflow_activity
FROM view_hourly_inventory_delta;

CREATE VIEW view_tableau_temporal AS
SELECT EXTRACT(HOUR FROM demand_hour)::int AS hour_of_day,
       SUM(GREATEST(0,-net_inventory_change)) AS hourly_net_outflow_activity,
       SUM(outbound_volume) AS observed_departures
FROM view_hourly_inventory_delta GROUP BY 1 ORDER BY 1;

CREATE VIEW view_tableau_archetypes AS
SELECT s.station_id,s.name AS station_name,s.lat AS latitude,s.lon AS longitude,
       SUM(v.net_inventory_change) AS cumulative_net_bike_flow,
       SUM(v.outbound_volume) AS departures,
       SUM(v.inbound_volume) AS arrivals,
       CASE WHEN SUM(v.net_inventory_change)<=-50 THEN 'Historical Net Source'
            WHEN SUM(v.net_inventory_change)>=50 THEN 'Historical Net Sink'
            ELSE 'Historically Balanced Net Flow' END AS observed_flow_group
FROM view_hourly_inventory_delta v JOIN dim_stations s ON v.station_id=s.station_id
GROUP BY 1,2,3,4;

CREATE VIEW view_tableau_weather AS
SELECT CASE WHEN w.precipitation_mm=0 THEN 'Dry'
            WHEN w.precipitation_mm<=2.5 THEN 'Light precipitation'
            WHEN w.precipitation_mm>2.5 THEN 'Heavy precipitation'
            ELSE 'Missing weather' END AS weather_condition,
       SUM(v.outbound_volume) AS observed_departures,
       SUM(GREATEST(0,-v.net_inventory_change)) AS observed_hourly_net_outflow_activity,
       COUNT(*) AS station_hours_observed
FROM view_hourly_inventory_delta v
LEFT JOIN dim_weather w ON v.demand_hour=w.datetime_local
GROUP BY 1;
