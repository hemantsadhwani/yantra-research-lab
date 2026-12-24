"""The day's money. A study's cost is held before it starts, so two studies cannot both take
the last cents. What it did not use is given back at the end."""

from __future__ import annotations

import datetime as dt
import hashlib

from bench_service.settings import Settings
from bench_service.table import Table


def today() -> str:
    """The UTC day the caps count by."""
    return dt.datetime.now(dt.UTC).date().isoformat()


class DailySpend:
    def __init__(self, table: Table, settings: Settings) -> None:
        self._table = table
        self._settings = settings

    def used(self) -> float:
        """Dollars spent or held today."""
        row = self._table.get(f"spend#{today()}", "total")
        return round(row["total"], 6) if row else 0.0

    def studies_left(self) -> int:
        """How many more studies may start today."""
        room = self._settings.daily_usd - self.used()
        return max(0, int(room / self._settings.reserve_usd + 1e-9))

    def hold(self) -> str | None:
        """Hold one study's money. Returns the day it was held on, or None when the day is spent."""
        day = today()
        held = self._table.add(f"spend#{day}", "total", self._settings.reserve_usd, self._settings.daily_usd)
        return day if held else None

    def settle(self, day: str, usd: float) -> None:
        """Replace the held money by what the study really cost."""
        self._table.add(f"spend#{day}", "total", usd - self._settings.reserve_usd)

    def visitor_may_start(self, visitor: str) -> bool:
        """Count one study for this visitor: an address, or a signed-in person. Stored only as a daily hash."""
        day = today()
        mark = hashlib.sha256(f"{day}|{self._settings.origin_secret}|{visitor}".encode()).hexdigest()[:24]
        return self._table.add(f"visitor#{day}", mark, 1, self._settings.visitor_studies)
