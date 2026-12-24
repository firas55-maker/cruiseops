"""Weather loading, imputation and per-leg aggregation (pure functions)."""
from __future__ import annotations

from datetime import timedelta
from pathlib import Path

import pandas as pd

from src import config

VALUE_COLUMNS = [
    "wave_height", "wave_period", "wave_direction", "wind_wave_height",
    "swell_wave_height", "swell_wave_period", "wind_speed_10m",
    "wind_gusts_10m", "wind_direction_10m",
]


class DataError(Exception):
    """Input data problem with a French message."""


def case_path(case: str, folder: Path | None = None) -> Path:
    """CSV file of a weather case."""
    return (folder or config.PROCESSED) / config.CASE_FILES[case]


def available_cases(folder: Path | None = None) -> list[str]:
    """Cases whose CSV file exists."""
    return [c for c in config.CASE_FILES if case_path(c, folder).exists()]


def load_case(case: str, folder: Path | None = None) -> pd.DataFrame:
    """Read and validate one weather CSV (times are UTC)."""
    path = case_path(case, folder)
    if not path.exists():
        command = config.CALM_COMMAND if case == "calm" else config.STORM_COMMAND
        raise DataError(f"Fichier {path.name} absent. Commande : {command}")
    frame = pd.read_csv(path, parse_dates=["time"])
    missing = {"leg_id", "point_idx", "nm_from_start", "time", *VALUE_COLUMNS} - set(frame.columns)
    if missing:
        raise DataError(f"{path.name} : colonnes manquantes {sorted(missing)}")
    return frame


def impute(frame: pd.DataFrame) -> pd.DataFrame:
    """Fill gaps along the leg (by distance), then in time. Adds `imputed`."""
    out = frame.sort_values(["leg_id", "time", "nm_from_start"]).reset_index(drop=True)
    out["imputed"] = out[VALUE_COLUMNS].isna().sum(axis=1)
    for column in VALUE_COLUMNS:
        if not out[column].isna().any():
            continue
        for _, group in out.groupby(["leg_id", "time"]):
            if group[column].isna().any() and group[column].notna().any():
                series = group.set_index("nm_from_start")[column]
                filled = series.interpolate(method="index", limit_direction="both")
                out.loc[group.index, column] = filled.to_numpy()
        out[column] = out.groupby(["leg_id", "point_idx"])[column].transform(
            lambda s: s.interpolate(limit_direction="both"))
    return out


def replay_offset(frame: pd.DataFrame) -> timedelta:
    """Shift that maps the cruise calendar onto the weather file calendar.

    A storm week from another year is replayed day for day: its first day
    plays the role of 28 June 2026.
    """
    first = frame["time"].min().normalize()
    return first.to_pydatetime() - config.ORIGIN_LOCAL


def window(frame: pd.DataFrame, leg: pd.Series) -> pd.DataFrame:
    """Rows of one leg inside its published sailing window (UTC)."""
    shift = replay_offset(frame)
    start = config.local_to_utc(leg["pub_dep"]) + shift
    end = config.local_to_utc(leg["pub_arr"]) + shift
    mask = (frame.leg_id == leg["leg_id"]) & frame.time.between(start, end)
    return frame[mask]


def leg_stats(frame: pd.DataFrame, legs: pd.DataFrame, severity: float = 1.0) -> pd.DataFrame:
    """Per-leg aggregates. `severity` multiplies wave height only."""
    data = impute(frame)
    rows = []
    for _, leg in legs.iterrows():
        sel = window(data, leg)
        if sel.empty or sel["wave_height"].isna().all():
            raise DataError(f"Pas de météo pour le tronçon {leg['leg_id']} sur sa fenêtre.")
        hs = sel["wave_height"] * severity
        rows.append({
            "leg_id": leg["leg_id"], "hs_mean": hs.mean(), "hs_max": hs.max(),
            "hs_p90": hs.quantile(0.9), "wind_mean": sel["wind_speed_10m"].mean(),
            "wind_max": sel["wind_speed_10m"].max(),
            "gust_max": sel["wind_gusts_10m"].max(),
            "period_mean": sel["wave_period"].mean(),
            "imputed_pct": 100 * sel["imputed"].sum() / (len(sel) * len(VALUE_COLUMNS)),
        })
    return pd.DataFrame(rows)


def point_field(frame: pd.DataFrame, leg: pd.Series, severity: float) -> pd.DataFrame:
    """Mean Hs at every sampling point during the window of one leg."""
    data = impute(frame)
    shift = replay_offset(data)
    start = config.local_to_utc(leg["pub_dep"]) + shift
    end = config.local_to_utc(leg["pub_arr"]) + shift
    sel = data[data.time.between(start, end)]
    field = sel.groupby(["lon", "lat"], as_index=False)["wave_height"].mean()
    field["wave_height"] *= severity
    return field.dropna()
