# Toronto Bike Share — Station-Flow Analytics

<p align="center">
  <img src="assets/bike_case_study.svg" alt="Verified case-study overview: 2025 bike-share trip audit, time-ordered station-hour model comparison and scope limitations" width="100%" />
</p>

<p align="center"><strong>Python · PostgreSQL · SQL · XGBoost · Tableau · Data Quality · Time-Based Evaluation</strong></p>

> **[Open the published Tableau dashboard](https://public.tableau.com/app/profile/minsu.kim1120/viz/Toronto_Bike_Share_Portfolio_Redesigned/012025HistoricalNetwork)** · [Read the case study](docs/case_study.md) · [Validation evidence](docs/verification/2026-12-14-local-pipeline.md)

> **The business question:** Which stations experience predictable imbalances in **observed arrivals versus departures**, and can a model forecast this net movement better than a transparent historical baseline?

**Independent analytical portfolio study**, not a city-operated dispatch system. Its outputs measure *station-hour net flow* (arrivals minus departures). They **do not** establish that a dock was empty, that a rider was turned away, that a truck moved a bike, or that revenue was lost. A rendered PNG is also generated at [`assets/dashboard_preview.png`](assets/dashboard_preview.png) from the same source-controlled SVG. **[View the revised Tableau Public dashboard](https://public.tableau.com/app/profile/minsu.kim1120/viz/Toronto_Bike_Share_Portfolio_Redesigned/012025HistoricalNetwork)** — historical 2025 station activity and a separately labeled hypothetical scenario. This replaces the [legacy workbook](https://public.tableau.com/app/profile/minsu.kim8285/viz/ProactiveBikeShareLogisticsEngine/Sheet1) for portfolio use. A screenshot of the newly published 2025 Network view confirms the KPI values and chart panels render, but the second dashboard and interactive controls have **not** been independently checked.

## At a glance — outcomes verified on the supplied 2025 CSVs

| Measure | Result | Interpretation |
|---|---:|---|
| Raw trip records audited | **7,812,520** | 12 monthly 2025 Bike Share Toronto CSV exports |
| Narrow structural-rule exclusions | **7,133** | Invalid identifiers, durations or timestamps under [documented policy](docs/methodology_reassessment.md); not all possible bad data |
| Short rides flagged for *review* | **16,709** | Retained, not assumed to be broken sensors |
| Observed station-hours in chronological holdout | **770,490** | Test from 2025-10-01; includes overnight arrivals into 2026-01-01 |
| Station × weekday × hour baseline MAE | **1.5355 bikes** | Trained on earlier hours; best **of the evaluated methods** |
| Zero-net-flow baseline MAE | **1.6321 bikes** | No movement assumed |
| Calendar-only XGBoost MAE | **1.6443 bikes** | Earlier documented reference run; **did not outperform** the station-calendar baseline. A newer local rerun reported **1.6416**; see run notes |

**Model comparison:** The baseline uses all 2,516,387 earlier observed station-hours; the XGBoost experiment uses a fixed 950,000-row training sample from that period to bound memory. This is an exploratory comparison, not a claim that all XGBoost configurations are inferior. Both evaluations are **database-free** and directly reproducible from public trip CSVs. The full PostgreSQL pipeline and three-fold weather/calendar model evaluation were subsequently run on a separate local 2025 warehouse (December 14, 2026). Across all three folds, model MAE was higher than the historical calendar baseline; **see the new [local run evidence](docs/verification/2026-12-14-local-pipeline.md)**. Weather association remains an open data-quality check because the exported precipitation-based weather classification was entirely `Missing weather`. See [model evidence and limitations](docs/case_study.md).

## Evidence-first workflow

```text
2025 monthly trip files (raw; never committed)
        |
        v
Source schema + timestamp + ID checks ----> Quarantine demonstrably invalid rows
        |                                    Review very short/long trips separately
        v
Hourly station arrivals and departures
        |                                    Net flow = arrivals - departures
        v
Jan–Sep historical training         Oct–Dec chronological holdout
        |                                    No future-period labels in training
        v
Station × weekday × hour baseline   Calendar-only XGBoost experiment
        |                                    Compare the same holdout MAE
        v
Operational diagnostics / hypothetical net-flow scenarios
        |
        v
BI feed / presentation — NO confirmed stockout or revenue-loss claims
```

## What is built

| Layer | Relevant implementation |
|---|---|
| Source validation | [`src/quality_policy.py`](src/quality_policy.py): structural rejection and review-only duration flags |
| Transaction ETL | [`src/etl_master_pipeline.py`](src/etl_master_pipeline.py): schema normalization, station metadata, PostgreSQL loading |
| Relational model | [`sql/create_tables.sql`](sql/create_tables.sql) and [`sql/business_metrics.sql`](sql/business_metrics.sql): trip, station, weather and descriptive movement views |
| Reproducible holdout | [`src/offline_flow_baseline.py`](src/offline_flow_baseline.py): public CSVs → station-hours → historical baselines |
| Model comparison | [`src/evaluate_calendar_xgboost_offline.py`](src/evaluate_calendar_xgboost_offline.py): separate database-free calendar-only XGBoost check |
| Weather-model evaluation | [`src/train_model.py`](src/train_model.py): chronological folds and training-only weather imputation; run locally on PostgreSQL in December 2026, but weather completeness and joins need further inspection |
| Hypothetical scenario | [`src/deploy_forecast.py`](src/deploy_forecast.py): uses assumed future weather for net movement only |
| BI export | [`src/generate_business_metrics.py`](src/generate_business_metrics.py): local CSVs; **not** an automatic Tableau Public publication |
| Quality assurance | [`tests/`](tests) and [GitHub Actions](.github/workflows/tests.yml) |

## Reproduce the verified figures without PostgreSQL

```bash
python -m venv .venv
source .venv/bin/activate            # Windows: .venv\Scripts\activate
pip install -r requirements.txt

# Place the source 2025 CSV files under data/raw/bikeshare-ridership-2025/
python src/offline_flow_baseline.py
python src/evaluate_calendar_xgboost_offline.py
python -m unittest discover -s tests -p 'test_methodology.py' -v
python -m unittest discover -s tests -p 'test_offline_flow_baseline.py' -v
python -m unittest discover -s tests -p 'test_offline_calendar_model.py' -v
```

The first two commands generate Git-ignored aggregate JSON reports. The values in [`docs/verification/`](docs/verification) are documented results of the supplied archives and are **not** a substitute for rerunning against your copy of the underlying CSVs. Data source and cutoffs are specified in [the case study](docs/case_study.md).

## Full local warehouse and refreshed Tableau

**Completed locally December 14, 2026:** 1,084 current stations upserted, 8,760 ECCC Toronto Pearson hourly observations ingested, 7,812,520 source trips checked, 7,805,387 accepted trips stored, three model-vs-baseline folds evaluated, 77,976 hypothetical station-hour forecasts stored and five Tableau CSV feeds exported. The exported scorecard has 1,151 total station records, including 67 archived-station placeholders without verified coordinates. These are **local user-reported run results, not a deployed production service**. The [revised Tableau workbook](https://public.tableau.com/app/profile/minsu.kim1120/viz/Toronto_Bike_Share_Portfolio_Redesigned/012025HistoricalNetwork) was published to Tableau Public after creating Hyper extracts; precipitation-based weather categorization still needs diagnosis. The historical view has been visually reviewed from an author-provided screenshot, although the scatterplot still uses coordinate axes rather than a true basemap and interactivity has not been independently verified. See [evidence and cautions](docs/verification/2026-12-14-local-pipeline.md) and [Tableau publishing guide](docs/LOCAL_RUN_AND_TABLEAU.md).

## Repository integrity and authored Tableau assets

- The obsolete notebook outlier plot and Word report were removed from the current tree because they labelled anomalies as proven dock failures or lost revenue. They remain retrievable in Git history for provenance.
- The source-only tests now include the trip quality contract in CI. Use `python -m unittest discover -s tests -p 'test_*.py' -v` to run all current tests.
- The public Tableau output is **not** itself a complete source-controlled editable workbook. Preserve your local `.twbx` and Hyper extract generator/redesign scripts; see [Tableau authoring provenance](docs/TABLEAU_AUTHORING_PROVENANCE.md).
- Weather-availability checks can be run using [SQL diagnostics](scripts/diagnose_weather.sql); precipitation effects are **not** established.

## Read more

- [Full case study: objective → decision → model evidence → limitations](docs/case_study.md)
- [Methodology reassessment and audit policy](docs/methodology_reassessment.md)
- [Verified source-only baseline report](docs/verification/offline_flow_baseline.json)
- [Verified experimental XGBoost comparison](docs/verification/holdout_calendar_xgboost.json)
- **[View the redesigned Tableau Public dashboard](https://public.tableau.com/app/profile/minsu.kim1120/viz/Toronto_Bike_Share_Portfolio_Redesigned/012025HistoricalNetwork)**
- [Original Tableau workbook — historical/legacy only](https://public.tableau.com/app/profile/minsu.kim8285/viz/ProactiveBikeShareLogisticsEngine/Sheet1)

**Practical interpretation:** The model can help prioritize *which time-of-day and station patterns deserve an availability-data investigation*. It does not independently prescribe truck dispatches, quantify ROI, or predict actual dock availability.
