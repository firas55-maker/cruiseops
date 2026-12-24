# Assumptions and decisions

## Case study and schedule
- Departure from Barcelona on 28 June 2026 at 18:00 local: **not published**, assumed.
- Schedule times are CEST (UTC+2); Open-Meteo hours are UTC. Conversion is explicit and tested.
- Arrival: no later than published + tolerance (earlier is allowed). Departure: within published ± tolerance. Default 1 h, slider 0 to 2 h.
- Minimum port stay 7 h (the published window is 8 h). It lets the tolerance be used without cutting the call by more than 1 h.
- Port opening hours (06:00-22:00) are stored in the graph; they are checked through the quiet-hours rule, not forced in the solver.

## Distances
- From `searoute` (`legs.csv`), the only distance source. They may be slightly above the real route, especially L3 and L5.

## Ship and ports (approx., public sources, to verify)
- 333 m x 38 m, draft 8.2 m, GT 137,900, about 3,300 passengers, 10 / 21 / 23 kn.
- Fuel price 550 USD/t, EUA 80 EUR/t CO2, 1 EUR = 1.08 USD, CO2 factor 3.114.
- All port draft/length limits are placeholders to verify with the World Port Index. The values of Villefranche-sur-Mer and Portofino are set below the ship's size to demonstrate the graph filter.

## Fuel model
- `fuel = k * v^3 * t * (1 + a * Hs^b)` with **k = 0.00075** (21 kn gives about 6.9 t/h, 167 t/day), a = 0.05, b = 1.5.
- An earlier draft used k = 0.000145, which gives about 32 t/day, not the 80 t/day it stated. It was replaced.
- Propulsion only: hotel load and at-berth emissions are not modelled.

## Rounding rule
- Sailing minutes = ceil(60 * distance / speed), in integer arithmetic, so a plan is never optimistic. Fuel uses these rounded minutes. Speeds are on a 0.1 kn grid.
- Consequence: at 0 h tolerance the optimised plan is about equal to, or slightly above, the reference S1 (which uses exact, non-grid speeds). "S2 saves fuel versus S1" is therefore checked at 1 h tolerance.
- The savings come from using the tolerance (more sailing time), plus the choice of how to share it between legs.

## Comfort, safety, objective
- Comfort (0-100) = `100 * exp(-0.5*max(0,H90-1.5)*sqrt(t/12)) * exp(-max(0,v-18)/3) * exp(-max(0,H90-2.5)*max(0,v-15)/5)`. The first term is a motion dose growing with exposure time, so going faster through rough water can improve comfort. H90 is the 90th percentile of wave height.
- Above 2.5 m the choice is a **comfort penalty**, not a hard speed limit, so the schedule stays feasible.
- Safety penalty = `50 * (clip((Hmax-1.5)/2.5, 0, 1.5) + clip((gust-20)/15, 0, 1.5)) * (v/vmax)^2`.
- Hard limits for alerts: Hs 4 m, gusts 35 kn (parametric).
- Weighted sum of five criteria, each normalised by its achievable range. Fuel cost and ETS cost are proportional, so they do not trade off. A very small fuel term breaks ties; departures stay close to the published time when it costs nothing.
- Calm weather has little roughness, so the cost/comfort front covers a narrow comfort range. That is a real property of this data.

## Weather
- Per leg: all sampling points of the leg, all hours of the **published** sailing window (it does not move with the optimised times).
- Gaps are interpolated along the leg by distance, then in time. The calm file has no gap (0 % imputed).
- Severity slider multiplies wave height only, not wind.
- Storm case: file `weather_storm_extreme.csv` (19-26 December 2024). Its first day plays the role of 28 June 2026. It is a stress test, not a December cruise plan. The app never generates weather and never calls a weather API.

## Regulations
| Code | Status |
|---|---|
| MARPOL_ECA | Mediterranean SOx ECA, 0.10 % S, effective 1 May 2025. VLSFO (0.50 %) alone is not compliant there: an exhaust gas cleaning system or 0.10 % fuel is **assumed**. To verify. |
| EU_ETS | 100 % surrender for 2026 emissions (40 % for 2024, 70 % for 2025), 100 % of intra-EU voyage emissions. Only CO2 at sea is modelled. |
| NWMED_PSSA_VSR | IMO **voluntary** 10-13 kn where large cetaceans are reported. Shown as advice, never imposed. |
| PELAGOS_CAP | 21 kn leg average: **modelling assumption, not law**. A hard 13 kn cap would make L2 and L3 infeasible. |
| APPROACH_CAP | 22 kn leg average: modelling assumption. |
| COMFORT_HS | H90 <= 2.5 m: assumed company policy. |
| QUIET_HOURS | No arrival or departure 22:00-06:00: modelling assumption. |

Weather zones and land polygons are coarse rectangles and polygons.

## Routing (model B)
- Lattice around the searoute-based waypoints (offsets up to 40 nm), Dijkstra, edge weight = length * (1 + 0.14 * Hs^2).
- Waves are interpolated from points located on the reference route, so off-route values are weak. Demonstration only, not for navigation.

## Interface and animation policy
- CSS only, classes `.co-*`; charts and the map are never inside an animated element. "Tab fade-in" is applied to each tab's heading, not to the tab panel.
- The sidebar toggle removes every custom animation; `prefers-reduced-motion` is respected.
- The number ticker is a CSS digit roll: the iframe version produced browser console warnings and was removed.
- `width="stretch"` replaces `use_container_width`, and no `components.v1` call is used (both deprecated in Streamlit 1.68).
- Two style rules touch Streamlit: body font/page padding, and the shimmer on the run button (through its widget key class).
- The map background (carto-positron) needs an internet connection. Routes and markers use the project palette.
- Storm file name is `weather_storm_extreme.csv` (not `weather_storm.csv`).
- Added files beyond the requested structure: `config.py`, `context.py`, `engine.py`, `graph_data.py`, `local_repo.py`, `tabs_explore.py`, `tabs_analyse.py`.

## Solver
- CP-SAT, one worker, seed 42, time limit from the sidebar (default 10 s). Pareto sweeps: 15 epsilon values, at most 2 s each.
