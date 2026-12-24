"""The studies a team keeps. Every row starts with the team's space, so one question to the table
can never reach two teams. A study is two rows: a small card for the list, and the whole study."""

from __future__ import annotations

import datetime as dt

from pydantic import BaseModel, Field

from bench_service.identity import Person
from bench_service.table import Table
from bench_service.view import StudyView

KEEP_DAYS = 365
LISTED = 50


class StudyCard(BaseModel):
    """One line of the list."""

    id: str
    at: str = Field(description="when it ended, in UTC")
    by: str = Field(description="who ran it")
    idea: str
    market: str
    decision: str = Field(description="survived, rejected or stopped")


class KeptStudies(BaseModel):
    space: str | None = Field(description="the team's name; null for a person without a team")
    studies: list[StudyCard]


class KeptStudy(BaseModel):
    at: str
    by: str
    study: StudyView


def _key(person: Person) -> str:
    return f"studies#{person.space}"


def keep(table: Table, person: Person, view: StudyView) -> str:
    """Save a finished study in the person's space. Returns its id, which sorts by time."""
    now = dt.datetime.now(dt.UTC)
    kept = f"{now:%Y%m%dT%H%M%S%f}-{view.study}"
    row = {"at": now.isoformat(timespec="seconds"), "by": person.name}
    # The whole study first: a card never points to nothing.
    table.put_new(_key(person), f"view#{kept}", {**row, "study": view.model_dump_json()}, KEEP_DAYS)
    card = {"id": kept, "idea": view.idea, "market": view.market, "decision": view.verdict.decision if view.verdict else ""}
    table.put_new(_key(person), f"card#{kept}", {**row, **card}, KEEP_DAYS)
    return kept


def listed(table: Table, person: Person) -> KeptStudies:
    """The latest studies of the person's space, newest first."""
    rows = table.latest(_key(person), "card#", LISTED)
    return KeptStudies(space=person.team, studies=[StudyCard.model_validate(row) for row in rows])


def opened(table: Table, person: Person, kept: str) -> KeptStudy | None:
    """One study, or None. Another team's study and one that never was look the same."""
    row = table.get(_key(person), f"view#{kept}")
    return KeptStudy(at=row["at"], by=row["by"], study=StudyView.model_validate_json(row["study"])) if row else None
