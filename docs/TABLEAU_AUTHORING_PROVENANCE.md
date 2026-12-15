# Tableau authoring and reproducibility — Bike Share

## Current published deliverable

[2025 Historical Network — redesigned Tableau Public](https://public.tableau.com/app/profile/minsu.kim1120/viz/Toronto_Bike_Share_Portfolio_Redesigned/012025HistoricalNetwork). The author opened and published the extracted workbook locally on macOS; the historical view was screenshot-reviewed. **The hypothetical scenario tab, interaction, tooltips and privacy remain to be checked manually.**

The source-controlled repository **does not yet include the complete editable TWBX/Hyper payload**. That limitation must be disclosed until source packaging is committed and rebuilt independently; do not present the case-study infographic as a screenshot.

## Data, authoring and publication lineage

1. Run `./run_pipeline.sh` on the isolated warehouse and verify `data/processed/tableau_feeds/` contains `scorecard.csv`, `temporal.csv`, `archetypes.csv`, `weather.csv`, `forecast_map.csv`.
2. The previously supplied local **BikeShare_Tableau_Public_Extract_Converter** bundle contained a CSV-backed `Toronto_Bike_Share_Tableau_Dashboard_Fixed.twbx` authoring candidate and `convert_bike_tableau_to_extracts.py`. It converted 11 worksheet-oriented sources into actual Hyper extracts using `tableauhyperapi`; Tableau Public requires extracts for publication.
3. The previously supplied **Tableau_Bike_Share_Redesign_Kit** contained `redesign_tableau_layout.py`, which rewrote dashboard geometry while retaining all 11 Hyper sources. The resulting local artifact was `Toronto_Bike_Share_Portfolio_Redesigned.twbx`.
4. Open the resulting TWBX with Tableau Public on macOS; verify both dashboards and tooltips. Publish, then inspect the public link as an anonymous viewer.
5. Data refresh is manual; changing the CSVs or GitHub repository does **not** update the published workbook. Keep the exact input TWBX, generated TWBX and converter/redesign scripts together in a local versioned release folder.

The complete extractor/authoring scripts were delivered as local downloadable release bundles in this conversation, **not** yet independently reproducible from GitHub alone. No secret credential or trip-level data should be committed. Model/warehouse scripts are in `src/`; the public dashboard is a separate visualization artifact.

## Verify the scenario and no unsupported claims

- All scenario numbers are hypothetical station-hour *net trip flow*, not measured stockouts, trucks, missed demand or revenue.
- Archived station placeholders have null coordinates; make sure they do not appear at invented map points.
- Check axes and truncation on narrow screens, tooltips, both dashboards and every filter.
- The precipitation-based weather feed showed only `Missing weather`. Diagnose with [weather SQL](../scripts/diagnose_weather.sql); do not produce dry-versus-rainy interpretations prematurely.
- Confirm no row-level bike identifier, raw trip records, private data or database credentials are embedded.
