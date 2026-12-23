"""The luck budget on the state table: the same methods as ``research_bench.luck.LuckLedger``,
and ``reveal``, which only the console needs.

Many servers share one budget here, because each rule is one conditional write in the table.
"""

from __future__ import annotations

import time

from bench_service.table import Table
from research_bench.luck import REVEALED, HoldoutSealed, strategy_key


class TableLuck:
    def __init__(self, table: Table) -> None:
        self._table = table

    def record_look(self, source: str, template: str, space: dict) -> None:
        """Count one test. The same test on the same market counts once."""
        self._table.put_new(f"luck#{source}", f"look#{strategy_key(template, space)}", {"at": time.time()})

    def looks(self, source: str) -> int:
        """How many different tests this market has had, over all studies."""
        return self._table.count(f"luck#{source}", "look#")

    def holdout_available(self, source: str) -> bool:
        """True until some study opens this market's locked data."""
        return self._table.get(f"luck#{source}", "holdout") is None

    def reveal(self, source: str, study: str) -> None:
        """Close this market for good, because its true answer is about to be shown. It takes the one
        opening, so nobody can take it later; an opening already used stays as it is."""
        self._table.put_new(f"luck#{source}", "holdout", {"study": study, "test": REVEALED, "at": time.time()})

    def answer_shown(self, source: str) -> bool:
        """True when the opening went to the answer, not to a strategy."""
        row = self._table.get(f"luck#{source}", "holdout")
        return bool(row) and row["test"] == REVEALED

    def claim_holdout(self, source: str, study: str, test: str) -> None:
        """Take the one opening. The table keeps the first row, so only its owner may read on."""
        key = f"luck#{source}"
        if self._table.put_new(key, "holdout", {"study": study, "test": test, "at": time.time()}):
            return
        owner = self._table.get(key, "holdout") or {}
        if (owner.get("study"), owner.get("test")) != (study, test):
            raise HoldoutSealed("the locked data of this market was already opened; it opens once")

    def log(self, source: str) -> dict:
        """Who opened this market's locked data, and when."""
        row = self._table.get(f"luck#{source}", "holdout")
        studies = [{"study": row["study"], "test": row["test"], "at": round(row["at"])}] if row else []
        return {"source": source, "openings": len(studies), "studies": studies}
