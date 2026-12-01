"""Laderate-Fallback: liefert die Cloud beim AC-Laden keine charging_rate, aus dem Reichweitenzuwachs berechnen.

Reine Logik ohne Home-Assistant-Imports. Nur psacc-Daten (Reichweite, SoC, updated_at).
shortcut: Zustand nur im Speicher; nach einem HA-Neustart fehlt der erste Wert.
"""
from __future__ import annotations

from datetime import datetime
from typing import Any

MIN_GAP_MIN = 5       # kuerzere Abstaende zwischen Cloud-Updates: weiter sammeln
MAX_GAP_MIN = 180     # laengere Abstaende: unplausibel, Wert halten
MAX_RATE = 300.0      # km/h, darueber unplausibel


class ChargeRateTracker:
    def __init__(self) -> None:
        self._prev: tuple[datetime, float | None, float | None] | None = None
        self._calc: float | None = None
        self._basis: float | None = None

    def update(self, status: str | None, cloud_rate: Any, rng: float | None, soc: float | None,
               updated_at: datetime | None) -> dict[str, Any]:
        if cloud_rate is not None or status != "in_progress":
            self._prev = self._calc = self._basis = None
            return {"laderate": cloud_rate, "laderate_quelle": "cloud" if cloud_rate is not None else None,
                    "laderate_basis_min": None}
        if updated_at is not None:
            if self._prev is None:
                self._prev = (updated_at, rng, soc)
            elif updated_at != self._prev[0]:
                self._step(updated_at, rng, soc)
        return {"laderate": self._calc, "laderate_quelle": "berechnet" if self._calc is not None else None,
                "laderate_basis_min": self._basis}

    def _step(self, at: datetime, rng: float | None, soc: float | None) -> None:
        p_at, p_rng, p_soc = self._prev  # type: ignore[misc]
        minutes = (at - p_at).total_seconds() / 60
        if minutes < MIN_GAP_MIN and minutes > 0:
            return  # zu dicht: Bezugspunkt behalten, bis genug Abstand da ist
        self._prev = (at, rng, soc)
        if minutes <= 0 or minutes > MAX_GAP_MIN:
            return  # Wert halten
        hours = minutes / 60
        rate = None
        if rng is not None and p_rng is not None and rng - p_rng > 0:
            rate = (rng - p_rng) / hours
        if (rate is None or rate > MAX_RATE) and None not in (rng, soc, p_soc) and soc > 0 and soc - p_soc > 0:
            rate = (soc - p_soc) * (rng / soc) / hours  # SoC-Zuwachs x (Reichweite/SoC)
        if rate is not None and 0 < rate <= MAX_RATE:
            self._calc, self._basis = round(rate, 1), round(minutes)
