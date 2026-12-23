"""The luck budget: what a market has already given away, across every study.

Each test an agent reads and reacts to leaks a little of the market's future into its choices.
So two things are counted per market, not per study:

* looks: every different test run on it. The pass bar rises with the count.
* the holdout: the locked last two years. It opens once, for one study, ever.

SQLite keeps both across restarts. Running the same test twice adds nothing, so a crashed study
can be run again without being charged twice. In the same way, a study that crashed right after
its opening gets that same opening back; another study, or another strategy, does not.
"""

from __future__ import annotations

import json
import sqlite3
import threading
import time
from pathlib import Path

REVEALED = "the true answer was shown"      # kept in place of a test: the opening went to nobody


class HoldoutSealed(RuntimeError):
    """This market's holdout was already opened."""


def strategy_key(template: str, space: dict) -> str:
    """One text per different test, whatever order the parameters came in. A filter that is off
    ([0]) is left out, so naming it or not makes no difference."""
    used = {name: values for name, values in space.items() if list(values) != [0]}
    return json.dumps([template, used], sort_keys=True)


class LuckLedger:
    """Counts looks and guards the holdout. ``":memory:"`` forgets everything at exit."""

    def __init__(self, path: str | Path = ":memory:") -> None:
        if path != ":memory:":
            Path(path).parent.mkdir(parents=True, exist_ok=True)
        self._connection = sqlite3.connect(str(path), check_same_thread=False)
        self._lock = threading.Lock()
        with self._connection:
            self._connection.execute(
                "CREATE TABLE IF NOT EXISTS looks (source TEXT, test TEXT, at REAL, PRIMARY KEY (source, test))")
            self._connection.execute(
                "CREATE TABLE IF NOT EXISTS holdouts (source TEXT PRIMARY KEY, study TEXT, test TEXT, at REAL)")

    def record_look(self, source: str, template: str, space: dict) -> None:
        """Count one test. The same test on the same market counts once."""
        test = strategy_key(template, space)
        with self._lock, self._connection:
            self._connection.execute("INSERT OR IGNORE INTO looks VALUES (?, ?, ?)", (source, test, time.time()))

    def looks(self, source: str) -> int:
        """How many different tests this market has had, over all studies."""
        with self._lock:
            row = self._connection.execute("SELECT COUNT(*) FROM looks WHERE source = ?", (source,)).fetchone()
        return row[0]

    def holdout_available(self, source: str) -> bool:
        """True until some study opens this market's holdout."""
        return not self.log(source)["openings"]

    def claim_holdout(self, source: str, study: str, test: str) -> None:
        """Take the one opening. The database keeps the first row and ignores later ones, so a
        caller owns the opening only if the row kept is its own."""
        with self._lock, self._connection:
            self._connection.execute(
                "INSERT OR IGNORE INTO holdouts VALUES (?, ?, ?, ?)", (source, study, test, time.time()))
            owner = self._connection.execute(
                "SELECT study, test FROM holdouts WHERE source = ?", (source,)).fetchone()
        if owner != (study, test):
            raise HoldoutSealed(f"holdout of {source!r} already opened; it opens once")

    def log(self, source: str) -> dict:
        """Who opened this market's holdout, and when."""
        with self._lock:
            rows = self._connection.execute(
                "SELECT study, test, at FROM holdouts WHERE source = ?", (source,)).fetchall()
        studies = [{"study": study, "test": test, "at": round(at)} for study, test, at in rows]
        return {"source": source, "openings": len(studies), "studies": studies}
