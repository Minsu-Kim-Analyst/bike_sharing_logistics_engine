# Local run and Tableau refresh — Bike Share

**Status as of December 14, 2026:** Full PostgreSQL/weather ingestion, model evaluation, hypothetical scenario creation and five CSV exports were **successfully completed on the user's Mac**, using PostgreSQL 18 and an isolated `bike_share_dw_revised` database. A revised `.twbx` workbook was packaged with Hyper extracts and the author provided the [published Tableau Public link](https://public.tableau.com/app/profile/minsu.kim1120/viz/Toronto_Bike_Share_Portfolio_Redesigned/012025HistoricalNetwork); the historical network view was inspected in an author-provided screenshot, while interactive functionality and the scenario tab have not been independently verified. See [local verification notes](verification/2026-12-14-local-pipeline.md).

## A. Fast verification: no database or Tableau required

From the repository root in a terminal (macOS or Linux):

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m unittest discover -s tests -p 'test_*.py' -v
```

Place the 12 public Bike Share Toronto 2025 monthly ride CSV files at `data/raw/bikeshare-ridership-2025/*.csv`. Do **not** commit these files. Then run:

```bash
python src/offline_flow_baseline.py
python src/evaluate_calendar_xgboost_offline.py
cat reports/offline_flow_baseline.json
cat reports/offline_calendar_xgboost.json
```

Compare your local aggregate output with `docs/verification/`. These scripts operate on historic trip records and need no API credentials, database, weather download or Tableau account. They evaluate **observed activity hours only**, and they do not establish dock occupancy or real lost revenue. The offline XGBoost variant intentionally uses a 950K-record historical training sample; the baseline uses all earlier station-hour observations.

## B. Reproduce the completed full PostgreSQL/weather pipeline (macOS)

1. Install and start local PostgreSQL (Homebrew example):

```bash
brew install postgresql@18
brew services start postgresql@18
# Add the PostgreSQL bin directory to PATH if needed; existing PostgreSQL 18 works.
psql --version
```

2. In a terminal connected to the local database superuser, create a *new, empty* analysis database. Replace the placeholder password yourself and don't paste real credentials into GitHub or AI chat:

```sql
CREATE ROLE bike_app LOGIN PASSWORD 'CHOOSE_A_NEW_LOCAL_PASSWORD';
CREATE DATABASE bike_share_dw_revised OWNER bike_app;
```

Run those SQL statements with `psql -d postgres`, or use `createuser`/`createdb` if you prefer. Confirm you can connect with `psql -h localhost -U bike_app -d bike_share_dw_revised`.

3. Create a Git-ignored `.env` in the project root:

```dotenv
DB_USER=bike_app
DB_PASS='CHOOSE_A_NEW_LOCAL_PASSWORD'
DB_HOST=localhost
DB_PORT=5432
DB_NAME=bike_share_dw_revised
```

The `run_pipeline.sh` script sources `.env` as Bash; quote special characters appropriately, and use a unique value. The Python modules use the same credentials. If database connection fails, first check whether PostgreSQL is running, the role/password are correct and port 5432 is available.

4. Ensure the 2025 source CSVs are in the correct folder, then run:

```bash
chmod +x run_pipeline.sh
./run_pipeline.sh
```

The orchestrator initializes schema, fetches station metadata and 2025 historical weather, loads validated trips, creates descriptive SQL views, trains the **weather model**, generates a clearly hypothetical scenario and exports Tableau CSVs. It requires internet connectivity for the public station and climate data sources. If one of those APIs changes, update the parsing code; do not silently substitute different dates or static weather. **A pipeline failure is not a successful rerun.**

5. Verify outputs before describing any new result:

```bash
ls -lh reports/bike_forecast_validation.json models/validated_calendar_model.joblib
cat reports/bike_forecast_validation.json
ls -lh data/processed/tableau_feeds/
psql -h localhost -U bike_app -d bike_share_dw_revised -c "SELECT COUNT(*) FROM fact_trips;"
psql -h localhost -U bike_app -d bike_share_dw_revised -c "SELECT COUNT(*) FROM fact_forecasts;"
```

**Validation protocol:** Read each chronological fold's `model_mae` alongside `calendar_baseline_mae`. If XGBoost does not beat the baseline, report that result plainly. Station IDs appearing after training, missing weather, end-of-year arrivals and rows omitted by primary-key deduplication may explain some divergence from the raw CSV benchmark.

## C. Published Tableau workbook and refresh guidance

**Revised dashboard:** [Toronto Bike Share | Historical Flow Analytics](https://public.tableau.com/app/profile/minsu.kim1120/viz/Toronto_Bike_Share_Portfolio_Redesigned/012025HistoricalNetwork). The author published this **redesigned** workbook after converting its data sources to Hyper extracts in December 2026. Its historical view now displays the values and chart panels in the supplied screenshot; raw axis labels and the coordinate-only geographic scatter remain optional polish items. The steps below are kept for future refreshes; updating CSVs does not automatically update Tableau Public.

### For subsequent refreshes, avoid confusing historical and scenario data

1. Open the **new packaged `.twbx` workbook** in Tableau Desktop/Public. It contains two dashboards and embedded Hyper extracts (converted locally from the five BI-feed CSVs). The original Tableau Public workbook remains a clearly marked legacy publication, not the current portfolio deliverable.
2. Verify the packaged Hyper extract connections (or use **Data → New Data Source → Text file** if a connection needs repair). These files are **local** and are not automatically synchronized with Tableau Public:

| File | Recommended Tableau worksheet | Relevant fields |
|---|---|---|
| `scorecard.csv` | Historical network overview | `total_historical_trips`, `total_network_stations`, `observed_hourly_net_outflow_activity` |
| `temporal.csv` | Hour-of-day demand | `hour_of_day`, `hourly_net_outflow_activity`, `observed_departures` |
| `archetypes.csv` | Observed source/sink patterns | `latitude`, `longitude`, `observed_flow_group`, `cumulative_net_bike_flow` |
| `weather.csv` | **Diagnostics only until fixed** | The December 14 export had just one category, `Missing weather`; do not claim weather effects until precipitation availability and time joins are checked |
| `forecast_map.csv` | Hypothetical *scenario* movement | `latitude`, `longitude`, `demand_hour`, `net_inventory_change`, `risk_category` |

3. Inspect the new workbook for old fields or tooltips named `Estimated Lost Revenue`, `Lost Fare Revenue`, `Stockout Risk`, `Truck Moves`, `Proven Rebalancing`, or any calculation that multiplies net outflow by a fixed fare. Those concepts **aren't measured** by trip flows.
4. Use three explicitly labelled dashboard sections: **Observed 2025 movements**, **Data-quality and diagnostics**, and **Hypothetical weather scenario**. For the map tooltip, use wording such as `Scenario net flow (bikes/hour)` rather than `Predicted station inventory`.
5. For each map, confirm that archived stations with missing coordinates are filtered rather than plotted at a default downtown location. Document that station metadata was gathered later and may not represent 2025 capacity.
6. Set dashboard title to `Toronto Bike Share | Historical Flow Analytics` and add a small footer: `Portfolio study. Net movement ≠ confirmed stockout, dispatch action or lost revenue. Weather scenario is hypothetical.`
7. For future revisions, **File → Save to Tableau Public** (or equivalent) with compatible Hyper extracts. Verify the updated public URL works in a private/incognito browser and that no raw, personal or credential-bearing fields appear. The README now links to the author's published workbook.

If you don't have the original `.twb`/`.twbx` workbook locally, you can rebuild from these CSV feeds rather than trying to edit the online published screenshot; a static PNG cannot update a Tableau workbook.

## D. Common blockers

- **`psql: command not found`**: Install PostgreSQL, start service and add its bin directory to `PATH`.
- **`ModuleNotFoundError`**: Activate the `.venv` and run `pip install -r requirements.txt`.
- **`password authentication failed`**: Verify `.env`, PostgreSQL role and TCP host settings.
- **`file not found`**: Keep CSV names and the specified `data/raw/bikeshare-ridership-2025/` directory; don't upload the raw files to GitHub.
- **API 404/403/empty months**: The station or climate source changed or is unavailable. Do not mark the full pipeline complete; inspect the failing module and rerun only after confirming data identity.
- **Train vs baseline score worse**: Not a code failure. Record it as part of the result and prefer the better measured comparator.
- **Tableau looks outdated**: Publishing the source-code repository never changes an external Tableau workbook. You must replace its data sources, relabel invalid metrics, and republish manually.
