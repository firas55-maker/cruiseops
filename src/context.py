"""Everything one page run needs."""
from __future__ import annotations

from dataclasses import dataclass

import pandas as pd


@dataclass
class Context:
    """Shared data of the current run."""

    repo: object
    legs: pd.DataFrame
    ship: dict
    ports: list
    stats: pd.DataFrame
    results: dict
    comparison: pd.DataFrame
    compliance: pd.DataFrame
    alerts: list
    params: dict
    weights: tuple = ()

    @property
    def result(self):
        """Result of the custom (sidebar) plan."""
        return self.results["Personnalisé"]
