"""The programme's memory: records that are written once and never replaced.

The loop keeps nothing in memory between steps. It reads the records, does the next missing
step and writes one record. So a run killed at any point continues where it stopped, and two
workers racing for the same step cannot both win. The store is one
SQLite file. A version on DynamoDB is planned (stage 5), not built.
"""

from __future__ import annotations

import sqlite3
import threading
from pathlib import Path
from typing import TypeVar

from research_programme.schemas import Decision, Extension, Goal, Idea, Lesson, Record, Stop, Study

R = TypeVar("R", bound=Record)


class Store:
    """Records of many programmes in one SQLite file."""

    def __init__(self, path: str | Path = ":memory:") -> None:
        if path != ":memory:":
            Path(path).parent.mkdir(parents=True, exist_ok=True)
        self._connection = sqlite3.connect(str(path), check_same_thread=False)
        self._lock = threading.Lock()
        with self._connection:
            self._connection.execute(
                "CREATE TABLE IF NOT EXISTS records (programme TEXT, kind TEXT, number INTEGER, body TEXT, "
                "PRIMARY KEY (programme, kind, number))")

    def add(self, programme: str, record: Record, number: int = 0) -> bool:
        """Write a record. False when that place is already taken; the first record stays."""
        row = (programme, type(record).__name__, number, record.model_dump_json())
        with self._lock, self._connection:
            return self._connection.execute("INSERT OR IGNORE INTO records VALUES (?, ?, ?, ?)", row).rowcount == 1

    def all(self, programme: str, kind: type[R]) -> list[R]:
        """Every record of one kind, in order."""
        with self._lock:
            rows = self._connection.execute(
                "SELECT body FROM records WHERE programme = ? AND kind = ? ORDER BY number",
                (programme, kind.__name__)).fetchall()
        return [kind.model_validate_json(body) for (body,) in rows]


def extended(goal: Goal, extensions: list[Extension]) -> Goal:
    """The goal with every signed extension added to its limits."""
    return goal.model_copy(update={
        "max_studies": goal.max_studies + sum(extension.more_studies for extension in extensions),
        "max_trials": goal.max_trials + sum(extension.more_trials for extension in extensions),
        "max_usd": goal.max_usd + sum(extension.more_usd for extension in extensions),
        "max_minutes": goal.max_minutes + sum(extension.more_minutes for extension in extensions)})


class History:
    """Everything one programme has recorded so far. Choosers and stop rules read only this."""

    def __init__(self, store: Store, programme: str) -> None:
        goals = store.all(programme, Goal)
        if not goals:
            raise KeyError(f"no programme named {programme!r}")
        self.extensions = store.all(programme, Extension)
        self.goal = extended(goals[0], self.extensions)
        self.ideas = store.all(programme, Idea)
        self.studies = store.all(programme, Study)
        self.lessons = store.all(programme, Lesson)
        self.decisions = store.all(programme, Decision)
        self.stops = store.all(programme, Stop)
        # Each extension answers one stop. A stop without an answer holds the run.
        self.stop = self.stops[-1] if len(self.stops) > len(self.extensions) else None

    @property
    def waiting(self) -> list[Study]:
        """Approved studies no person has decided on yet. They never hold the run up."""
        decided = {decision.number for decision in self.decisions}
        return [study for study in self.studies if study.approved and study.number not in decided]

    @property
    def waited(self) -> float:
        """Seconds the run stood still until a person answered. They do not count as working time."""
        return sum(extension.at - stop.at for stop, extension in zip(self.stops, self.extensions, strict=False))

    @property
    def usd(self) -> float:
        """Model money spent so far."""
        return round(sum(idea.usd for idea in self.ideas), 6)

    @property
    def trials(self) -> int:
        """Backtests run so far."""
        return sum(study.trials for study in self.studies)
