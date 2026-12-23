"""The shapes of the saved data the console shows: recorded studies, one recorded programme run,
and the scorecard. ``scripts/record_console_data.py`` writes them; the page only draws them."""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field

from bench_service.markets import MarketCard
from bench_service.view import StudyView


class SavedStudy(BaseModel):
    seconds: float
    study: StudyView


class SavedStudies(BaseModel):
    recorded: str = Field(description="the day all of them ran")
    studies: list[SavedStudy]


class TimedEvent(BaseModel):
    at_ms: int
    event: dict[str, Any] = Field(description="one AG-UI event, as the live stream sent it")


class RecordedRun(BaseModel):
    """A live study, saved event by event, to play when today's budget is used up."""

    recorded: str
    idea: str
    market: MarketCard
    events: list[TimedEvent]


class SavedIdea(BaseModel):
    number: int
    market: str
    words: str
    because: list[int] = Field(description="the earlier ideas whose lessons it used")
    chance: float | None = Field(description="the chooser's probability that it survives")
    trials: int
    score: float | None
    bar: float
    survived: bool
    planted: bool = Field(description="this market really holds a pattern")


class SavedProgramme(BaseModel):
    goal: str
    chooser: str
    max_studies: int
    max_trials: int
    trials: int
    stopped: str
    waiting: list[int] = Field(description="survivors that wait for a person")
    ideas: list[SavedIdea]


class SavedProgrammes(BaseModel):
    recorded: str
    studies: int
    real_survivors: int
    lucky_survivors: int = Field(description="survivors on markets that hold nothing")
    runs: list[SavedProgramme]


class Share(BaseModel):
    """A count out of a total, with its 95% range in percent."""

    count: int
    of: int
    percent: float
    low: float | None = None
    high: float | None = None


class RuleRow(BaseModel):
    rule: str
    noise_approved: Share
    patterns_found: Share


class BenchmarkRow(BaseModel):
    who: str
    found: str
    noise: str
    trials: int
    usd: float


class ChooserRow(BaseModel):
    who: str
    goals: int
    per_1000_trials: float
    times_the_rule: float
    low: float
    high: float
    noise_percent: float


class Scorecard(BaseModel):
    date: str
    rules: list[RuleRow]
    benchmark: list[BenchmarkRow]
    choosers: list[ChooserRow]
    chooser_mark: float = Field(description="times the rule; written down before the test")
    said_percent: float
    happened_percent: float
