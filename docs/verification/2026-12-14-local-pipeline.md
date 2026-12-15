# Local Bike Share verification — December 14, 2026

> These figures come from the user's successful macOS Terminal run and the five Tableau CSV feeds uploaded for workbook preparation. This does not establish independently verified Tableau visual rendering, stockout detection or business savings. The author subsequently shared a published Tableau Public workbook link.

## Source and warehouse

| Measure | Result | Interpretation |
|---|---:|---|
| Raw 2025 trips | 7,812,520 | Twelve public monthly CSV files |
| Accepted structural checks | 7,805,387 | Exactly matches `scorecard.csv` warehouse total in this run |
| Structural quarantines | 7,133 | Narrow schema/validity checks |
| Short rides, review only | 16,709 | Retained |
| Current stations imported | 1,084 | GBFS v3 metadata at pipeline execution time |
| Historical placeholders added | 67 | Historic station identifiers without trustworthy coordinates |
| Total station rows in scorecard | 1,151 | Includes 67 placeholder records; **not** 1,151 active stations |
| Historical weather hours ingested | 8,760 | Toronto International A/Pearson, 2025; GeoMet `CLIMATE_IDENTIFIER=6158731` |
| Scenario station-hours | 77,976 | Hypothetical July 2027 net-flow outputs, **not** stockouts |
| Tableau exports | 5 CSV files | scorecard, temporal, archetypes, weather, forecast_map |

The local workflow used the separate `bike_share_dw_revised` PostgreSQL 18 database, so the older original `bike_share_dw` database was not the target. All eight pipeline stages were completed, with the final exporter executed separately after a driver fix. CI unit tests do not substitute for a production data audit.

## Weather/calendar XGBoost vs historical calendar baseline

Three globally chronological cross-validation folds were reported by the local run (MAE, bikes per **observed station-hour**):

| Fold | Weather/calendar XGBoost MAE | Station-calendar baseline MAE | Result |
|---|---:|---:|---|
| 1 | 1.764 | 1.704 | Baseline better |
| 2 | 2.015 | 1.870 | Baseline better |
| 3 | 1.608 | 1.533 | Baseline better |

These displayed figures are rounded Terminal logs; the local `reports/bike_forecast_validation.json` has full numerical precision. The model comparison does **not** establish that actual future weather forecasts, bike availability or lost revenue were accurately predicted.

Separately, the source-only October-onward calendar baseline was 1.5355 MAE on 770,490 observed station-hours. A newer local calendar-only XGBoost run reported 1.6416 MAE (the earlier source-controlled verification file records 1.6443); the sample and software versions should be retained when discussing this small difference.

## Unresolved data-quality limitation

The uploaded `weather.csv` had **one row only**, with `weather_condition = Missing weather` and all 7,805,387 departures assigned to it. This label is based on `precipitation_mm` in the reporting SQL, so it does **not by itself prove** that the hourly weather-time join completely failed. It may also mean hourly precipitation is unavailable at the selected station. Diagnose timestamp matching and non-null temperature, wind and precipitation coverage before claiming that weather improves (or does not improve) the model or charting dry-versus-wet performance.

## Tableau and public status

The revised workbook contains two dashboards, 12 worksheets and eleven Hyper-extracted sources derived from the exported CSVs and derived chart subsets. The author created the Hyper extracts locally and supplied a [published Tableau Public link](https://public.tableau.com/app/profile/minsu.kim1120/viz/Toronto_Bike_Share_Portfolio_Redesigned/012025HistoricalNetwork). Earlier versions initially failed XML layout validation and Tableau Public's extract requirement; both were addressed before publishing. The author subsequently provided a screenshot of the redesigned historical dashboard: KPI numbers, horizontal-bar charts and the station latitude/longitude scatter render. However, the chart labels remain technical, the point colors have no visible legend in the screenshot, some station names are truncated, and interactivity, tooltips, the scenario tab and privacy still require review. The previous public workbook is legacy.

To investigate missing precipitation without conflating it with missing joins, run [scripts/diagnose_weather.sql](../../scripts/diagnose_weather.sql) against `bike_share_dw_revised`. No post-diagnostic results have been asserted. For local data-source and publication steps, see [LOCAL_RUN_AND_TABLEAU.md](../LOCAL_RUN_AND_TABLEAU.md).
