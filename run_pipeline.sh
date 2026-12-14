#!/usr/bin/env bash
# Fail on every failed command; cannot claim success after a partial run.
set -euo pipefail
cd "$(dirname "$0")"
if [[ ! -f .env ]]; then echo 'Missing local .env (DB_USER/DB_PASS/DB_HOST/DB_PORT/DB_NAME)' >&2; exit 1; fi
set -a
# This file is user-controlled, local and Git-ignored. Do not commit credentials.
source .env
set +a
: "${DB_USER:?DB_USER required}" "${DB_PASS:?DB_PASS required}" "${DB_NAME:?DB_NAME required}"
export PGPASSWORD="$DB_PASS"
DB_HOST="${DB_HOST:-localhost}"
DB_PORT="${DB_PORT:-5432}"
echo 'Step 1/8: Create database tables'
psql -v ON_ERROR_STOP=1 -h "$DB_HOST" -p "$DB_PORT" -U "$DB_USER" -d "$DB_NAME" -f sql/create_tables.sql
echo 'Step 2/8: Load station dimension'
python src/ingestion_stations.py
echo 'Step 3/8: Load historical weather'
python src/ingestion_weather.py
echo 'Step 4/8: Validate and ingest trips'
python src/etl_master_pipeline.py
echo 'Step 5/8: Create reproducible reporting views'
psql -v ON_ERROR_STOP=1 -h "$DB_HOST" -p "$DB_PORT" -U "$DB_USER" -d "$DB_NAME" -f sql/business_metrics.sql
echo 'Step 6/8: Evaluate chronological station-hour model'
python src/train_model.py
echo 'Step 7/8: Generate a hypothetical scenario, NOT stockout forecasts'
python src/deploy_forecast.py --start-date 2027-07-02
echo 'Step 8/8: Export revised BI feeds'
python src/generate_business_metrics.py
echo 'Completed. Inspect reports and refresh external Tableau workbook before sharing.'
