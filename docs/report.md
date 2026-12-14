# Operational Flow Analytics — Revised Research Note

The initial report described a proposed stockout prediction, lost-revenue estimates, and trucking interventions. Those conclusions are **not proven by trip transaction records alone**. This revision preserves the project as a station-hour flow analytics and hypothetical-scenario study.

The 2025 local archive contains 7,812,520 trip rows; narrowly defined structural rules reject 7,133, while 16,709 very short trips are retained for quality review. IQR durations are review-only and must not be characterized as broken docks without external validation.

The data warehouse groups arrivals and departures into hourly station-level net changes. The revised forecast script evaluates station/calendar/weather features on **chronological** held-out calendar hours, comparing XGBoost to a simple station-hour historical-mean baseline, with no realized future lag features in the scenario model. No revised MAE is stated until the rebuilt local database is used to rerun model validation.

Aggregate departures, arrivals, net outflow, flow archetypes, and location discontinuities can inform *hypotheses* about balancing priorities. Actual stockout/overflow probabilities, customer demand not served, vehicle relocation, cost savings, or revenue impacts require additional observed inventory data and assumptions.

**Published dashboard status:** The existing Tableau Public dashboard and screenshots still contain the older, overstated revenue and risk labels. They should be refreshed against the new SQL exports and appropriately renamed before being treated as current.

See [methodology_reassessment.md](methodology_reassessment.md) for definitions, reproducibility instructions, and limitations.
