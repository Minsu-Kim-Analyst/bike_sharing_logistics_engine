# 2026 Bike Share methodological reassessment

## Evidence inspected
The uploaded local project archive contains 12 monthly source files for 2025, totaling **7,812,520 raw trip rows**. The old pipeline excluded 544,342 records with monthly-duration IQR cutoffs and a 60-second lower bound. This is not evidence that all 544,342 were corrupted sensor readings: unusually long and very short trips can be real.

An offline recheck using the revised conservative rules found **7,133 structurally invalid rows**, **7,805,387 accepted rows**, plus **16,709 rides under 60 seconds flagged for review only**. These figures are source-derived, not official operator statistics. IQR review counts are computed separately for each processing batch and should not be interpreted as proven defects. The isolated `bike_share_dw_revised` PostgreSQL warehouse was **rebuilt on December 14, 2026**; the legacy `bike_share_dw` database was preserved. A revised Tableau Public workbook was published, and the original workbook is retained as historical only.

## Fully reproducible raw-CSV holdout baseline

The new `src/offline_flow_baseline.py` aggregates station-hour net movement directly from the uploaded 2025 trip files without PostgreSQL or an external weather API. It fits a station × weekday × hour historical-mean benchmark on January–September records and evaluates October–December, with no chronological overlap. On **770,490 observed held-out station-hours** it achieved MAE **1.5355 bikes**, versus **1.6455** for a station-only mean and **1.6321** for a zero-net-flow baseline. Train had 2,516,387 observed station-hours. These are empirical aggregate benchmarks, **not** results from the unretrained weather-XGBoost model, and not validated stockout prediction. Missing zero-activity station hours are excluded by design.

Run `python src/offline_flow_baseline.py` to regenerate `reports/offline_flow_baseline.json` from the same public monthly CSVs.

## Revised objective
Instead of claiming that an individual station will *certainly* stock out or that the system will lose a particular fare, this project estimates **station-hour net bike flow** from trip observations and projects net flow under a **hypothetical calendar/weather scenario**. The output is a workload prioritization indicator, *not* a probability of empty/full docks.

## Forecast validation
Earlier code was ordered by station first and used `TimeSeriesSplit` over row indexes, which did not give a genuinely global chronological holdout. Revised `src/forecast_validation.py` splits **unique demand hours** and asserts no overlap. It compares an XGBoost model against a station × weekday × hour historical-mean baseline. Weather imputation uses training-period values only. 

The revised feature set uses station, calendar and weather only; it removes the previous lagged demand feature because its realized future values are unavailable for a 72-hour hypothetical scenario. The local rebuilt-warehouse rerun on December 14, 2026 produced three folds where weather/calendar XGBoost **did not beat** the station-calendar baseline (model/baseline MAE: 1.7636/1.7039, 2.0155/1.8703, 1.6079/1.5328). Weather coverage has not been independently cleared; see `scripts/diagnose_weather.sql`. The saved historical `xgboost_inventory_model.pkl` is incompatible with the revised feature definition and must not be used with the new inference script.

## Limits of conclusions
- Net departures are not lost demand. Confirmed missed rentals require true inventory/dock availability snapshots, assumptions about latent demand and rebalancing observations.
- Differing end/start stations across successive trips of the same bicycle show a *location discontinuity*, which could reflect truck relocation, a missing record or data entry error. It is not verified fleet truck movement.
- `view_tableau_*` views now use descriptive fields such as `observed_hourly_net_outflow_activity`; they remove the prior unsupported `$4.50 × net outflow` calculation.
- The **legacy** Tableau dashboard remains outdated; it was replaced for portfolio use by the [redesigned published dashboard](https://public.tableau.com/app/profile/minsu.kim1120/viz/Toronto_Bike_Share_Portfolio_Redesigned/012025HistoricalNetwork). Only the historical view was screenshot-reviewed; the hypothetical scenario tab and interactive controls still require verification.
- Hourly modelling currently includes station-hours with at least one observed departure/arrival. A complete station-hour panel (including inactive hours) and evaluation using historical station status would improve accuracy.
- Weather records are downloaded from a single climate station, not observed at each bike dock. Future scenarios assume specified weather rather than observed future outcomes.
- On-the-fly station metadata may not represent 2025 capacity for closed/reconfigured docks. Historical station placeholders have **null coordinates**, avoiding the old practice of moving all missing IDs to downtown Toronto on a map.

## Reproduction
Run after installing corrected requirements, creating a local PostgreSQL database, placing the public 2025 source CSV files under `data/raw/bikeshare-ridership-2025/`, and configuring Git-ignored `.env`:

```bash
python -m unittest discover -s tests -p 'test_methodology.py' -v
./run_pipeline.sh
cat reports/bike_forecast_validation.json
```

The orchestrator now fails on pipeline errors, creates schema and views in order, upserts station metadata, and runs retraining before any scenario insertion. It does not publish an updated Tableau workbook automatically. No raw trips, credentials or full datasets should be added to Git.
