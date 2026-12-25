"""Formatting, verdict, ship position and logbook."""
from __future__ import annotations

from datetime import timedelta

import pandas as pd

from src import config
from src.models.routing import distance_nm

JOURS = ["dim. 28 juin", "lun. 29 juin", "mar. 30 juin", "mer. 1 juil.", "jeu. 2 juil.",
         "ven. 3 juil.", "sam. 4 juil.", "dim. 5 juil."]


def fr(value: float, digits: int = 0) -> str:
    """French number formatting."""
    return f"{value:,.{digits}f}".replace(",", " ").replace(".", ",")


def kpi_items(tot: dict, alerts: list[dict]) -> list[tuple[str, str, str, str]]:
    """The six headline cards."""
    active = sum(a["level"] != "info" for a in alerts)
    info = len(alerts) - active
    if not tot:
        return [("alert", "Résultat", "aucun", "Plan irréalisable avec ces paramètres")]
    return [
        ("fuel", "Carburant", f"{fr(tot['fuel_t'], 1)} t", "propulsion"),
        ("cost", "Coût", f"{fr(tot['cost_usd'])} $", f"soit {fr(tot['cost_eur'])} €"),
        ("co2", "CO2", f"{fr(tot['co2_t'])} t", "soumis à l'ETS"),
        ("time", "Durée en mer", f"{fr(tot['duration_h'], 1)} h", "6 tronçons"),
        ("comfort", "Confort", f"{fr(tot['comfort'], 1)} /100", "moyenne des tronçons"),
        ("alert", "Alertes actives", str(active), f"+ {info} conseil(s)"),
    ]


def stat_items(tot: dict, ref: dict) -> list[tuple[str, str, str, str]]:
    """Bottom stat row of the dashboard: delta vs the reference schedule."""
    def delta(key: str, lower_is_better: bool = True) -> tuple[str, str]:
        diff = tot[key] - ref[key]
        pct = 100 * diff / ref[key] if ref[key] else 0.0
        if abs(pct) < 0.05:
            return "0 %", "flat"
        good = (diff < 0) == lower_is_better
        return f"{fr(abs(pct), 1)} %", ("up" if good else "down")
    out = []
    for key, label, unit, digits in (("fuel_t", "Carburant", "t", 1), ("co2_t", "CO2", "t", 0),
                                      ("cost_usd", "Coût", "$", 0), ("duration_h", "Durée en mer", "h", 1)):
        text, direction = delta(key, key != "comfort")
        out.append((text, direction, f"{fr(tot[key], digits)} {unit}", label))
    return out


def progress_rows(tot: dict, ref: dict, plan: pd.DataFrame, alerts: list[dict],
                  service: float) -> list[tuple[str, str, float, str]]:
    """Progress bars: only real ratios, no invented targets."""
    clean = len(plan) - len({a["leg_id"] for a in alerts if a["level"] != "info"})
    mean_speed = float(plan["speed"].mean())
    return [
        ("Confort moyen", f"{fr(tot['comfort'], 1)} / 100", tot["comfort"], "#0d6efd"),
        ("Tronçons sans alerte", f"{clean} / {len(plan)}", 100 * clean / len(plan), "#198754"),
        ("Vitesse moyenne / vitesse de service", f"{fr(mean_speed, 1)} / {fr(service, 0)} kn",
         100 * mean_speed / service, "#ffc107"),
        ("Carburant / référence", f"{fr(100 * tot['fuel_t'] / ref['fuel_t'], 1)} %",
         100 * tot["fuel_t"] / ref["fuel_t"], "#dc3545"),
    ]


def verdict(tot: dict, ref: dict, plan: pd.DataFrame, alerts: list[dict]) -> list[str]:
    """Three-line French recommendation."""
    saved = ref["fuel_t"] - tot["fuel_t"]
    word = "économise" if saved >= 0 else "consomme en plus"
    fastest = plan.loc[plan["speed"].idxmax()]
    critical = sorted({a["leg_id"] for a in alerts if a["level"] == "critique"})
    return [
        f"Ce plan {word} {fr(abs(saved), 1)} t de carburant "
        f"({fr(100 * abs(saved) / ref['fuel_t'], 1)} %) par rapport à l'horaire de référence.",
        f"Tronçon le plus exigeant : {fastest['leg_id']} {fastest['from']} - {fastest['to']} "
        f"à {fr(fastest['speed'], 1)} nœuds.",
        (f"Vigilance sur {', '.join(critical)} : consultez l'onglet Météo & alertes."
         if critical else "Aucune alerte critique : le plan peut être suivi tel quel."),
    ]


def _along(line: list[tuple[float, float]], fraction: float) -> tuple[float, float]:
    lengths = [distance_nm(a, b) for a, b in zip(line[:-1], line[1:])]
    target = fraction * sum(lengths)
    for a, b, length in zip(line[:-1], line[1:], lengths):
        if target <= length and length > 0:
            f = target / length
            return a[0] + f * (b[0] - a[0]), a[1] + f * (b[1] - a[1])
        target -= length
    return line[-1]


def ship_position(plan: pd.DataFrame, day: float) -> tuple[tuple[float, float] | None, str]:
    """Position and French description `day` days after the first departure."""
    if plan.empty:
        return None, "Aucun plan disponible."
    moment = config.load_legs()["pub_dep"].iloc[0] + timedelta(days=float(day))
    stamp = moment.strftime("%d/%m %H:%M")
    previous = plan.iloc[0]["from"]
    line_end = config.leg_waypoints(plan.iloc[0]["leg_id"])[0]
    for row in plan.itertuples():
        line = config.leg_waypoints(row.leg_id)
        if moment < row.dep:
            return line[0], f"{stamp} : à quai à {previous}."
        if moment <= row.arr:
            fraction = (moment - row.dep) / (row.arr - row.dep)
            return _along(line, fraction), f"{stamp} : en mer, {row.leg_id} vers {row.to}."
        previous, line_end = row.to, line[-1]
    return line_end, f"{stamp} : à quai à {previous}."


def logbook(plan: pd.DataFrame, stats: pd.DataFrame, alerts: list[dict]) -> list[tuple[str, str]]:
    """Day by day: port, ETA, weather, alerts."""
    if plan.empty:
        return []
    hs = stats.set_index("leg_id")["hs_mean"]
    out = []
    for index, label in enumerate(JOURS):
        day = (config.ORIGIN_LOCAL + timedelta(days=index)).date()
        parts = []
        for row in plan.itertuples():
            if row.arr.date() == day:
                count = sum(a["leg_id"] == row.leg_id and a["level"] != "info" for a in alerts)
                parts.append(f"Arrivée à {row.to} vers {row.arr:%H:%M} · mer {fr(hs[row.leg_id], 2)} m "
                             f"sur {row.leg_id} · {count} alerte(s)")
            if row.dep.date() == day:
                parts.append(f"Départ vers {row.to} à {row.dep:%H:%M}")
        out.append((label, " | ".join(parts) or "Journée en mer"))
    return out
