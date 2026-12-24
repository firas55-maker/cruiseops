"""
download_weather.py
Téléchargement de la météo marine et du vent (Open-Meteo, historique) le long des
tronçons de la croisière MSC Splendida (Barcelone A/R, 28 juin 2026).

Installation :
    pip install requests pandas searoute

Utilisation, depuis la racine du projet (dans cet ordre) :
    1) python scripts/download_weather.py legs
         -> calcule les routes maritimes, les distances et les points d'échantillonnage
            (data/processed/legs.csv et data/processed/legs_points.csv). Pas d'accès réseau.
    2) python scripts/download_weather.py fetch --case calm --start 2026-06-28 --end 2026-07-05
         -> télécharge la météo du cas calme (data/processed/weather_calm.csv)
    3) python scripts/download_weather.py scan --years 2023 2024 2025
         -> classe les semaines les plus agitées pour choisir le cas tempête
    4) python scripts/download_weather.py fetch --case storm --start AAAA-MM-JJ --end AAAA-MM-JJ
         -> télécharge la période de tempête choisie (data/processed/weather_storm.csv)

Les réponses brutes sont mises en cache dans data/raw/weather/ : relancer une commande
ne refait pas les appels déjà effectués (résultats reproductibles).
"""
import argparse
import bisect
import json
import math
import time
from datetime import date, timedelta
from pathlib import Path

import pandas as pd
import requests

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "data" / "raw" / "weather"
PROC = ROOT / "data" / "processed"

MARINE_URL = "https://marine-api.open-meteo.com/v1/marine"
WIND_URL = "https://archive-api.open-meteo.com/v1/archive"
MARINE_VARS = [
    "wave_height", "wave_period", "wave_direction",
    "wind_wave_height", "swell_wave_height", "swell_wave_period",
]
WIND_VARS = ["wind_speed_10m", "wind_gusts_10m", "wind_direction_10m"]

# Coordonnées approximatives des ports (lon, lat). À vérifier avec le World Port Index.
PORTS = {
    "Barcelona": (2.17, 41.35),
    "Marseille": (5.35, 43.30),
    "Livorno": (10.30, 43.55),
    "Cagliari": (9.12, 39.20),
    "Palermo": (13.37, 38.13),
    "Valletta": (14.52, 35.90),
}

# Tronçons de la croisière du 28 juin 2026 (voir docs/cruise_itinerary.md)
LEGS = [
    ("L1", "Barcelona", "Marseille"),
    ("L2", "Marseille", "Livorno"),
    ("L3", "Livorno", "Cagliari"),
    ("L4", "Cagliari", "Palermo"),
    ("L5", "Palermo", "Valletta"),
    ("L6", "Valletta", "Barcelona"),
]

SAMPLE_STEP_NM = 60      # un point de mesure météo environ tous les 60 nm
COMFORT_THRESHOLD_M = 2.5  # seuil de confort (hauteur de vague), voir Décision 4


# ----------------------------------------------------------------------------
# Géométrie
# ----------------------------------------------------------------------------
def hav_nm(lon1, lat1, lon2, lat2):
    """Distance grand cercle en milles nautiques."""
    r = 3440.065
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dphi = p2 - p1
    dl = math.radians(lon2 - lon1)
    a = math.sin(dphi / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(math.sqrt(a))


def sample_along(coords, n):
    """n points régulièrement répartis (au milieu de n sous-tronçons) le long d'une ligne.
    On évite les extrémités (les ports) car la maille marine y est souvent terrestre."""
    cum = [0.0]
    for (x1, y1), (x2, y2) in zip(coords[:-1], coords[1:]):
        cum.append(cum[-1] + hav_nm(x1, y1, x2, y2))
    total = cum[-1]
    out = []
    for i in range(n):
        target = (i + 0.5) / n * total
        j = min(bisect.bisect_right(cum, target) - 1, len(coords) - 2)
        seg = cum[j + 1] - cum[j]
        f = (target - cum[j]) / seg if seg > 0 else 0.0
        (x1, y1), (x2, y2) = coords[j], coords[j + 1]
        out.append((x1 + f * (x2 - x1), y1 + f * (y2 - y1), target))
    return out


# ----------------------------------------------------------------------------
# Accès API avec cache
# ----------------------------------------------------------------------------
def get_json(url, params, cache_file):
    if cache_file.exists():
        return json.loads(cache_file.read_text(encoding="utf-8"))
    for attempt in range(5):
        r = requests.get(url, params=params, timeout=60)
        if r.status_code == 200:
            data = r.json()
            cache_file.parent.mkdir(parents=True, exist_ok=True)
            cache_file.write_text(json.dumps(data), encoding="utf-8")
            time.sleep(0.3)  # reste poli avec l'API gratuite
            return data
        if r.status_code == 429:  # trop de requêtes
            time.sleep(5 * (attempt + 1))
            continue
        raise RuntimeError(f"Erreur {r.status_code} : {r.text[:200]}")
    raise RuntimeError("Trop de tentatives (limite de requêtes atteinte)")


def load_points():
    f = PROC / "legs_points.csv"
    if not f.exists():
        raise SystemExit("Fichier legs_points.csv absent : lance d'abord la commande 'legs'.")
    return pd.read_csv(f)


# ----------------------------------------------------------------------------
# Commande 1 : legs
# ----------------------------------------------------------------------------
def cmd_legs(args):
    import searoute as sr  # import ici pour ne l'exiger que pour cette commande

    PROC.mkdir(parents=True, exist_ok=True)
    legs_rows, pts_rows = [], []
    for leg_id, a, b in LEGS:
        route = sr.searoute(list(PORTS[a]), list(PORTS[b]), units="naut")
        coords = route["geometry"]["coordinates"]
        dist = float(route["properties"]["length"])
        n = max(2, round(dist / SAMPLE_STEP_NM))
        legs_rows.append({"leg_id": leg_id, "from": a, "to": b,
                          "distance_nm": round(dist, 1), "n_points": n})
        for i, (lon, lat, at_nm) in enumerate(sample_along(coords, n)):
            pts_rows.append({"leg_id": leg_id, "point_idx": i, "lon": round(lon, 4),
                             "lat": round(lat, 4), "nm_from_start": round(at_nm, 1)})
    legs = pd.DataFrame(legs_rows)
    legs.to_csv(PROC / "legs.csv", index=False)
    pd.DataFrame(pts_rows).to_csv(PROC / "legs_points.csv", index=False)
    print(legs.to_string(index=False))
    print(f"\nDistance totale : {legs['distance_nm'].sum():.0f} nm, "
          f"{len(pts_rows)} points d'échantillonnage")
    print(f"Fichiers écrits dans {PROC}")


# ----------------------------------------------------------------------------
# Commande 2 : fetch
# ----------------------------------------------------------------------------
def cmd_fetch(args):
    pts = load_points()
    frames = []
    for _, p in pts.iterrows():
        tag = f"{args.case}_{p.leg_id}_{int(p.point_idx)}_{args.start}_{args.end}"
        common = {"latitude": p.lat, "longitude": p.lon, "start_date": args.start,
                  "end_date": args.end, "timezone": "UTC"}
        marine = get_json(MARINE_URL, {**common, "hourly": ",".join(MARINE_VARS)},
                          RAW / args.case / f"{tag}_marine.json")
        wind = get_json(WIND_URL, {**common, "hourly": ",".join(WIND_VARS),
                                   "wind_speed_unit": "kn"},
                        RAW / args.case / f"{tag}_wind.json")
        dm = pd.DataFrame(marine["hourly"])
        dw = pd.DataFrame(wind["hourly"])
        df = dm.merge(dw, on="time", how="left")
        df.insert(0, "nm_from_start", p.nm_from_start)
        df.insert(0, "lat", p.lat)
        df.insert(0, "lon", p.lon)
        df.insert(0, "point_idx", int(p.point_idx))
        df.insert(0, "leg_id", p.leg_id)
        frames.append(df)
        n_null = int(df["wave_height"].isna().sum())
        flag = "  <-- données marines manquantes" if n_null == len(df) else ""
        print(f"{p.leg_id} point {int(p.point_idx)} ({p.lat}, {p.lon}) : OK{flag}")
    out = pd.concat(frames, ignore_index=True)
    out.insert(0, "case", args.case)
    PROC.mkdir(parents=True, exist_ok=True)
    f = PROC / f"weather_{args.case}.csv"
    out.to_csv(f, index=False)
    print(f"\n{len(out)} lignes écrites dans {f}")
    print(f"Hauteur de vague max sur la période : {out['wave_height'].max():.2f} m")
    share = (out["wave_height"] > COMFORT_THRESHOLD_M).mean() * 100
    print(f"Part des mesures au-dessus de {COMFORT_THRESHOLD_M} m : {share:.1f} %")


# ----------------------------------------------------------------------------
# Commande 3 : scan des tempêtes
# ----------------------------------------------------------------------------
def cmd_scan(args):
    pts = load_points()
    y0, y1 = min(args.years), max(args.years)
    start = f"{y0}-01-01"
    end = min(date(y1, 12, 31), date.today() - timedelta(days=7)).isoformat()
    series = []
    for _, p in pts.iterrows():
        params = {"latitude": p.lat, "longitude": p.lon, "start_date": start,
                  "end_date": end, "daily": "wave_height_max", "timezone": "UTC"}
        cache = RAW / "scan" / f"{p.leg_id}_{int(p.point_idx)}_{start}_{end}.json"
        d = get_json(MARINE_URL, params, cache)
        s = pd.Series(d["daily"]["wave_height_max"],
                      index=pd.to_datetime(d["daily"]["time"]), dtype="float")
        series.append(s)
        print(f"{p.leg_id} point {int(p.point_idx)} : OK")
    # hauteur max journalière tous points confondus
    daily = pd.concat(series, axis=1).max(axis=1)
    daily = daily.reindex(pd.date_range(daily.index.min(), daily.index.max()))
    excess = (daily - COMFORT_THRESHOLD_M).clip(lower=0)

    n = args.days
    rows = []
    for i in range(len(daily) - n + 1):
        w, e = daily.iloc[i:i + n], excess.iloc[i:i + n]
        if w.isna().any():
            continue
        rows.append({"start": w.index[0].date(), "end": w.index[-1].date(),
                     "max_hs_m": round(w.max(), 2),
                     "days_above_threshold": int((w > COMFORT_THRESHOLD_M).sum()),
                     "score": round(e.sum(), 2)})
    res = pd.DataFrame(rows)

    def top(df, k):
        chosen, taken = [], []
        for _, r in df.sort_values("score", ascending=False).iterrows():
            if all(abs((pd.Timestamp(r.start) - t).days) >= n for t in taken):
                chosen.append(r)
                taken.append(pd.Timestamp(r.start))
            if len(chosen) == k:
                break
        return pd.DataFrame(chosen)

    PROC.mkdir(parents=True, exist_ok=True)
    res.to_csv(PROC / "storm_scan_all_windows.csv", index=False)
    print(f"\nTop {args.top} fenêtres de {n} jours, toute l'année :")
    print(top(res, args.top).to_string(index=False))
    months = pd.to_datetime(res["start"]).dt.month
    season = res[(months >= 5) & (months <= 10)]
    print(f"\nTop {args.top} fenêtres de {n} jours, saison de croisière (mai à octobre) :")
    print(top(season, args.top).to_string(index=False))
    print("\nscore = somme des dépassements du seuil de confort sur la fenêtre (en mètres).")
    print("Choisis une fenêtre, puis lance : fetch --case storm --start ... --end ...")


# ----------------------------------------------------------------------------
def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)

    sub.add_parser("legs", help="routes, distances et points d'échantillonnage")

    f = sub.add_parser("fetch", help="télécharge la météo d'une période")
    f.add_argument("--case", required=True, help="nom du cas : calm, storm, ...")
    f.add_argument("--start", required=True, help="AAAA-MM-JJ")
    f.add_argument("--end", required=True, help="AAAA-MM-JJ")

    s = sub.add_parser("scan", help="cherche les semaines les plus agitées")
    s.add_argument("--years", nargs="+", type=int, default=[2023, 2024, 2025])
    s.add_argument("--days", type=int, default=8, help="durée de la fenêtre (jours)")
    s.add_argument("--top", type=int, default=5)

    args = ap.parse_args()
    {"legs": cmd_legs, "fetch": cmd_fetch, "scan": cmd_scan}[args.cmd](args)


if __name__ == "__main__":
    main()
