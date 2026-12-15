# Toronto Bike Share — current analytical report (December 2026)

**Status:** The revised 2025 pipeline was successfully run in isolated PostgreSQL database `bike_share_dw_revised` and the redesigned [Tableau Public historical dashboard](https://public.tableau.com/app/profile/minsu.kim1120/viz/Toronto_Bike_Share_Portfolio_Redesigned/012025HistoricalNetwork) was published. This report supersedes the original Word report and its unsupported stockout, lost-revenue and truck-movement conclusions.

## Question and evidence

Which stations and hours have recurring **observed** differences between bike arrivals and departures, and does a complex model beat a simple calendar baseline on later time periods? Twelve 2025 trip CSVs contained **7,812,520** rows. Narrow structural checks excluded **7,133**; **16,709** rides shorter than 60 seconds were retained for review. Station metadata now includes **1,084** currently available IDs and **67** historic IDs with unknown coordinates.

The database-free October-onward holdout included **770,490 observed station-hours**. The station × weekday × hour baseline reached **1.5355 MAE**, beating a sampled calendar-only XGBoost run (**1.6416** in the most recent local rerun; **1.6443** in an older stored run). Three different chronological folds of the PostgreSQL weather/calendar experiment also produced *higher* XGBoost MAE than the calendar baseline. These comparisons do not establish the value of weather because coverage/join diagnostics remain open.

## Findings that are, and are not, supported

- **Supported:** historical departures and arrivals, station-hour net flows, audited trip counts, location discontinuities flagged for investigation, and hypothetical calendar/weather scenario outputs.
- **Not supported:** actual empty/full docks, rider turnaways, lost fares/revenue, verified truck moves, optimized dispatch decisions or a proven model improvement.
- **Limitation:** only station-hours with observed activity are scored, not the full inventory-state panel; historical availability and capacity snapshots are not in the source.

The reporting export `weather.csv` contained only `Missing weather` based on its precipitation classification. This can be caused by missing precipitation values even if temperature and wind joins work. Run [weather-coverage diagnostics](../scripts/diagnose_weather.sql) before interpreting precipitation or weather effects.

## Business recommendation

Use the transparent station-calendar baseline and historical flow visualization for **investigation prioritization** only. Do not treat scenario net flow as stockout probability or economic impact. Obtain availability snapshots and evaluate end-to-end operational outcomes before any real dispatch use.

See [case study](case_study.md), [source methodology](methodology_reassessment.md), [verified pipeline logs](verification/2026-12-14-local-pipeline.md) and [Tableau refresh/review](LOCAL_RUN_AND_TABLEAU.md). The original Word report was removed from the active tree because its claims no longer match the validated project.
