# CruiseOps Graph

Decision-support dashboard for the MSC Splendida cruise (Barcelona round trip, 28 June to 5 July 2026). Operations Research project, ESSAI. Interface in French.

## Quick start (Windows PowerShell, in this folder)
If scripts are blocked, run once: `Set-ExecutionPolicy -Scope Process Bypass`

1. `.\setup.ps1` : creates `.venv` (Python 3.11 or 3.12) and installs pinned packages.
2. Open `.env` and fill in your Neo4j credentials.
3. `.\inspect.ps1` : checks the connection and prints what is in the database.
4. `.\seed.ps1` : loads the graph (safe to run twice). `.\seed.ps1 --reset` deletes only `project="cruiseops"` nodes, after confirmation.
5. `.\run.ps1` : opens the dashboard.
6. `.\test.ps1` : runs the tests (Neo4j tests run only when `.env` is filled and the graph is seeded).

Without Neo4j the app still works in local mode, with an orange badge and the reason.

## Storm case
```
.venv\Scripts\python scripts\download_weather.py fetch --case storm_extreme --start 2024-12-19 --end 2024-12-26
```
Then reload the page (and run `.\seed.ps1` again to add storm statistics to the weather zones).

## Data sources
- Itinerary: `docs/cruise_itinerary.md` (CruiseSheet).
- Weather: Open-Meteo historical marine and wind APIs, downloaded once.
- Distances: `searoute`.
- Regulations: IMO, European Commission, Lloyd's Register (links in `data/regulations.json`).

## Models (details in `docs/math_model.md`)
- A: speed and schedule per leg, OR-Tools CP-SAT, five criteria, Pareto fronts.
- B: weather routing of one leg, NetworkX Dijkstra.
- C: regulatory compliance through Cypher Q8.

## Graph
`Ship, Port, Regulation, WeatherZone, Route, Leg`; relationships `HAS_LEG, DEPARTS_FROM, ARRIVES_AT, CROSSES, SUBJECT_TO, APPLIES_TO, SAILS, COMPATIBLE_WITH`. Queries in `queries/`.

## Assumptions and limits
See `docs/assumptions.md`. Main limits: approximate ship and port values, propulsion fuel only, coarse zones and coastlines, routing is a demonstration.
