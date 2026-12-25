# Changelog

## 1.0.0 - 2026-12-08
- First complete build: data files, graph seeding, 8 Cypher queries, local fallback.
- Models A (CP-SAT), B (routing), C (compliance); scenarios S1-S4 and custom.
- French Streamlit dashboard with 7 tabs, warm theme, optional animations.
- Unit, app and Neo4j integration tests; Windows PowerShell scripts.
- Fuel coefficient and EU ETS share corrected compared with the earlier assumptions note.
- `download_weather.py` unchanged.
- Not yet verified: PowerShell scripts on Windows, queries against a live Neo4j, real storm data, online map background.

## 2.0 (UI redesign)
- AdminLTE-style dark theme: sidebar page navigation, icon info boxes, cards, progress bars.
- Animated ApexCharts (served locally from static/, CDN fallback) on the dashboard page.
- Engine, models, Neo4j repo and data untouched; tests now open each page first.

## 2.1
- Calme vs tempête comparison page, sensitivity (tornado) page.
- Excel and printable HTML report export from the dashboard.
- Map: auto-play ship animation. Graph: click a node for properties, relations and Cypher.
- New dependency: openpyxl.
