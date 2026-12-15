# Case study | Toronto Bike Share station-flow analytics

## One-minute executive briefing

**Problem.** In an urban bike-share system, demand varies by station and time. Operators need data-driven hypotheses about where to monitor demand and consider redistribution. Public trip logs show what riders did, but **do not** establish missed rentals, real-time dock occupancy or operational costs.

**Question.** Can we describe observed hourly station net flow (arrivals minus departures), validate source quality without unjustified exclusions, and benchmark future-period prediction against simple historical patterns?

**Approach.** Audit 12 public 2025 CSVs, transform valid trip events into station-hour arrivals and departures, keep ambiguous-duration rides for review, build SQL descriptive views, and evaluate a genuinely chronological October-onward holdout. Use simple transparent baselines before testing a more complex XGBoost variant.

**Finding.** The station × weekday × hour historical-mean benchmark reached **1.5355 bikes MAE** on **770,490 observed holdout station-hours**. The tested **calendar-only XGBoost variant (1.6443 MAE)** was worse; complexity did not justify itself on this comparison. A separate weather/calendar XGBoost pipeline was later run on the rebuilt local PostgreSQL warehouse. Its three chronological folds also trailed the historical calendar baseline, but weather-feature coverage must be checked before interpreting the experiment as a reliable test of meteorological effects. The holdout includes a few overnight arrivals in early January 2026 from December trips.

**Decision.** Prefer the interpretable station-calendar baseline as the first empirical comparator. Treat forecasted net movement as a potential trigger for *additional inspection* rather than a claim of actual stockout, truck dispatch, or revenue impact.

## Reproducible audit and measured results

| Metric | Result | Source |
|---|---:|---|
| Raw 2025 rows | 7,812,520 | 12 trip CSVs |
| Accepted by narrow structural rules | 7,805,387 | `src/quality_policy.py` |
| Structurally excluded | 7,133 | ID, timestamp or negative/invalid duration |
| Very short trips (<60 sec), *review only* | 16,709 | Not automatically corrupted |
| Observed station-hours for training | 2,516,387 | Jan–Sep 2025 plus real arrival timestamps |
| Observed station-hours on holdout | 770,490 | Oct 2025 onward; a few overnight spillovers |
| Station-calendar mean MAE | **1.5355** | Best tested baseline |
| Station-only mean MAE | 1.6455 | Comparator |
| Zero-net-flow MAE | 1.6321 | Comparator |
| Calendar-only XGBoost MAE | 1.6443 | Separate experiment; 950,000 sampled training rows |

Detailed aggregate JSON is checked into `docs/verification/` and can be recreated using `src/offline_flow_baseline.py` and `src/evaluate_calendar_xgboost_offline.py` with the original CSVs.

### Method details and what they rule out

1. **Quality:** The narrow rules identify missing IDs and implausible timestamps/durations. Very short, very long and IQR-outlying trips are informative sensitivity/review cases; IQR alone does not prove a broken dock.
2. **Measurement:** Every accepted departure reduces observed hourly station net flow by one; every accepted arrival increases it by one. Missing historical trip events, system rebalancing, and status snapshots are not measured.
3. **No temporal leakage:** Baseline and calendar-only model train on earlier station-hour observations only. The holdout contains later timestamps. The reported headline MAEs are computed on station-hours with observed travel activity—not all possible station-hours.
4. **No hidden future features:** Calendar-only XGBoost receives station ID, month, hour, weekday and cyclic calendar indicators. It does not use realized holdout net flow as an input, or weather that would not be known for a hypothetical future scenario.
5. **Evaluation fairness caveat:** The XGBoost variant fits on a reproducible 950,000-row sample of the training period while the station-calendar mean uses the full training period. The comparison establishes performance of *these two configurations*, not the best possible gradient-boosted model.
6. **No false inventory claims:** Aggregate net flow cannot be turned into confirmed station occupancy, missed fares or dock overflows without a stateful inventory model and observed station status.

### Business interpretation

This study supports **station-hour demand pattern exploration and monitoring prioritization**. Before implementing operational dispatch decisions, obtain historical station availability and capacity snapshots, review seasonal station changes, establish an action threshold and evaluate false alarms and missed service events. Only then can capacity constraints or economic outcomes be assessed.

## Published visualization

**[Toronto Bike Share | Historical Flow Analytics — Tableau Public](https://public.tableau.com/app/profile/minsu.kim1120/viz/Toronto_Bike_Share_Portfolio_Redesigned/012025HistoricalNetwork)**. Published using Hyper extracts derived from the five warehouse CSV feeds; historical flows and hypothetical scenario are distinct. Weather classification remains unresolved, and net flows are not confirmed stockouts, truck moves or lost revenue.

## Technical architecture

`CSV + current station metadata + climate history` → conservative ETL → PostgreSQL fact/dimensions → observed hourly SQL views → chronological validation + baselines → hypothetical future scenarios → Tableau-oriented exported CSV.

The database-free baseline and the DB-dependent weather pipeline are separate experiments with **different datasets, time splits, and validation status**. The DB-dependent model was retrained locally December 14, 2026; its serialized artifact remains local and Git-ignored. See [local pipeline evidence](verification/2026-12-14-local-pipeline.md).

## Why the first prototype changed

The original repository used an IQR duration cutoff to quarantine approximately 544K rows as supposedly corrupted, sorted training observations by station before a row-based time split, and multiplied net outflow by a fixed fare as if it were measured lost revenue. Those are not defensible without additional evidence. Revised methodology makes exclusions narrow, evaluation chronological and the business question descriptive rather than overclaiming confirmed operational impact.

## What remains before an operational stockout study

- Full historical station availability snapshots and capacity changes.
- A complete station-hour panel, including zero-activity station-hours.
- Diagnose weather-feature availability/join coverage and rerun a properly documented weather-ablation comparison. The weather/calendar XGBoost was run locally but has not established a benefit over the historical calendar baseline.
- A well-defined, out-of-sample availability-aware stockout metric, plus tests of actual actions and costs.
- Independent visual/interactivity review of the [published Tableau dashboard](https://public.tableau.com/app/profile/minsu.kim1120/viz/Toronto_Bike_Share_Portfolio_Redesigned/012025HistoricalNetwork); confirm field labels, tooltips, maps and privacy. The author's screenshot confirms the revised historical dashboard renders with visible KPI cards and chart panels; long station labels, raw field names, coordinate-only scatter map and interactive behavior remain potential polish items.

See [local execution and Tableau refresh steps](LOCAL_RUN_AND_TABLEAU.md).
