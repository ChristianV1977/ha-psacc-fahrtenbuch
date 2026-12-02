"""Laderate-Fallback: liefert die Cloud beim AC-Laden keine charging_rate, aus dem SoC-Anstieg berechnen.

Reine Logik ohne Home-Assistant-Imports. Nur psacc-Daten (Reichweite, SoC, updated_at).
Rate km/h = (dSoC % / dt h) x (Reichweite pro %), Reichweite pro % = Mittel von Reichweite/SoC im Fenster.
Die Basis ist der aelteste Punkt im Fenster (SoC ist ganzzahlig, lange Basis = kleinerer Rundungsfehler).
shortcut: Zustand nur im Speicher; nach einem HA-Neustart beginnt das Fenster neu.
"""
from __future__ import annotations

from datetime import datetime, timedelta
from typing import Any

MIN_BASIS_MIN = 30    # kuerzere Basis: noch kein neuer Wert
WINDOW_MIN = 180      # aelteste Punkte fallen aus dem Fenster
MAX_RATE = 300.0      # km/h, darueber unplausibel


class ChargeRateTracker:
    def __init__(self) -> None:
        self._pts: list[tuple[datetime, float, float]] = []  # (Zeit, Reichweite, SoC)
        self._calc: float | None = None
        self._basis: float | None = None

    def update(self, status: str | None, cloud_rate: Any, rng: float | None, soc: float | None,
               updated_at: datetime | None) -> dict[str, Any]:
        if cloud_rate is not None or status != "in_progress":
            self._pts, self._calc, self._basis = [], None, None
            return {"laderate": cloud_rate, "laderate_quelle": "cloud" if cloud_rate is not None else None,
                    "laderate_basis_min": None, "laderate_methode": None}
        if updated_at is not None and rng is not None and soc is not None and soc > 0 \
                and (not self._pts or updated_at > self._pts[-1][0]):
            self._pts.append((updated_at, rng, soc))
            cut = updated_at - timedelta(minutes=WINDOW_MIN)
            self._pts = [p for p in self._pts if p[0] >= cut]
            self._calculate()
        have = self._calc is not None
        return {"laderate": self._calc, "laderate_quelle": "berechnet" if have else None,
                "laderate_basis_min": self._basis, "laderate_methode": "soc" if have else None}

    def _calculate(self) -> None:
        (t0, _, s0), (t1, _, s1) = self._pts[0], self._pts[-1]
        minutes = (t1 - t0).total_seconds() / 60
        if minutes < MIN_BASIS_MIN or s1 - s0 <= 0:
            return  # letzten gueltigen Wert halten
        km_per_pct = sum(r / s for _, r, s in self._pts) / len(self._pts)
        rate = (s1 - s0) / (minutes / 60) * km_per_pct
        if 0 < rate <= MAX_RATE:
            self._calc, self._basis = round(rate, 1), round(minutes)
