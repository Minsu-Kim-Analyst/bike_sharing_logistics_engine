# Toronto Bike Share — Operational Flow Analytics and Scenario Modelling

**Python · PostgreSQL · XGBoost · SQL · Tableau.** An independent portfolio study using publicly available 2025 bike-share trip records, climate observations and station metadata. This is a **batch research pipeline and hypothetical scenario generator**, not an operating fleet dispatch system.

## The question
How do different stations gain or lose bicycles over the day, how do weather and calendar patterns relate to those movements, and what station-hours may merit closer operational attention?

## What is implemented

- Modular ingestion of public 2025 trip CSVs, station metadata and hourly climate data.
- A conservative data-quality gateway that rejects structural/timestamp errors, while preserving very long/short rides as **review cases**, rather than automatically calling them corrupted.
- PostgreSQL trip and station dimensions, hourly movement views, historical flow archetypes, and Tableau-oriented aggregate exports.
- Calendar/weather XGBoost **net-flow scenario** model, evaluated on global chronological time blocks against a simple station-calendar baseline.
- Model tests and GitHub Actions; generated forecasts use transactional **upserts**, not destructive `to_sql(replace)` operations.

## Verified local input audit

| Measure | Value |
|---|---:|
| 2025 trip rows in the uploaded local archive | **7,812,520** |
| Accepted by revised narrow structural checks | **7,805,387** |
| Quarantined for structural/timestamp errors | **7,133** |
| Short rides under 60 seconds, review only | **16,709** |

The older report of **544,342 “corrupted” rows** resulted from IQR/short-trip exclusion rules and is a **legacy policy outcome, not proof of corruption**. The old ~1.7-bike forecast MAE also needs to be rerun under correctly chronological validation; it is **not** the verified score of the revised model. See [methodological reassessment](docs/methodology_reassessment.md).

## Reproducible source-only holdout baseline (no database required)

A separate pure-Python pipeline computes aggregated station-hour flows directly from the raw 2025 trip files and **trains using only January–September, evaluating October–December**. On **770,490 observed station-hours** in the held-out quarter:

- **Station × weekday × hour historical mean MAE: 1.5355 bikes**.
- Station-only historical mean MAE: 1.6455 bikes.
- No-change (zero net movement) MAE: 1.6321 bikes.

This validates a transparent *baseline*, not the revised weather-XGBoost model. Station-hours with no recorded trips aren't included; the measurement is not a stockout score. Reproduce locally using `python src/offline_flow_baseline.py` and review `reports/offline_flow_baseline.json`. See [the methodological reassessment](docs/methodology_reassessment.md).

## Why net flow is not stockout risk

Observed hourly `arrivals − departures` is an interpretable station movement metric; it does not reveal whether a dock was actually empty or full. The reporting code therefore **does not calculate measured missed fares, guaranteed truck moves or confirmed stockouts**. Those require actual station capacity/availability snapshots and documented assumptions. The old $4.50 × negative net-flow “lost revenue” proxy has been removed from the SQL reporting views.

## Source layout

| Path | Role |
|---|---|
| `src/quality_policy.py` | Structural rejection vs review-only anomalies |
| `src/etl_master_pipeline.py` | Historical trip validation and database loading |
| `src/ingestion_stations.py` | Station API fetch and safe PostgreSQL upsert |
| `src/ingestion_weather.py` | Complete-year download then weather upsert |
| `sql/create_tables.sql` | Database schema and constraints |
| `sql/business_metrics.sql` | Honest observed activity and movement metrics |
| `src/forecast_validation.py` | Time-aligned evaluation and no-skill baseline |
| `src/offline_flow_baseline.py` | Fully reproducible raw-CSV chronological benchmark |
| `src/train_model.py` | Model training, validation JSON, and artifact export |
| `src/deploy_forecast.py` | Assumption-labelled future scenario; safe forecast upsert |
| `src/generate_business_metrics.py` | Local CSV feeds for Tableau |
| `tests/test_methodology.py` | Synthetic methodology tests |
| `docs/methodology_reassessment.md` | Assumptions, changes and limitations |

## Run locally

1. Install Python dependencies: `pip install -r requirements.txt`.
2. Ensure `psql` and a local PostgreSQL database are available. Add your own Git-ignored `.env` with `DB_USER`, `DB_PASS`, `DB_HOST`, `DB_PORT`, and `DB_NAME`.
3. Place publicly obtained 2025 trip logs in `data/raw/bikeshare-ridership-2025/`.
4. Run `python -m unittest discover -s tests -p 'test_methodology.py' -v`.
5. Run `./run_pipeline.sh` and inspect `reports/bike_forecast_validation.json` before describing predictive performance.
6. The external [Tableau dashboard](https://public.tableau.com/app/profile/minsu.kim8285/viz/ProactiveBikeShareLogisticsEngine/Sheet1) **currently depicts the legacy analysis**. It requires a manual data refresh and field relabelling and must not be cited as the revised result yet.

**Scope:** Educational analytics on historic open data. Neither financial losses nor a live operational rollout have been independently established.
