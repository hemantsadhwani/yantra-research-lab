"""What passes between the parts of the programme. Every record is one of these."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

Entry = Literal["ema_cross", "donchian_breakout", "rsi_reversion", "bollinger_reversion", "fib_pullback"]
Condition = Literal["any", "calm", "stormy", "uptrend", "downtrend"]
Exit = Literal["own", "stop", "quick"]


class Record(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class Goal(Record):
    """Signed once by a person. The limits are read by code; no chooser can change them."""

    text: str
    signed_by: str = Field(min_length=1, description="who set the goal and its limits")
    markets: dict[str, str] = Field(min_length=1, description="public name -> data source")
    max_usd: float = Field(default=0.20, gt=0)
    max_trials: int = Field(default=1500, gt=0)
    max_studies: int = Field(default=10, gt=0)
    max_minutes: float = Field(default=60, gt=0)
    started_at: float = Field(default=0.0, description="seconds since 1970; set by code")
    patience: int = Field(default=6, gt=0, description="stop after this many studies that taught nothing new")


class Proposal(Record):
    """What a chooser returns: one study, made of blocks, and the lessons it came from."""

    market: str
    entry: Entry
    condition: Condition = "any"
    exit: Exit = "own"
    because: list[int] = Field(default_factory=list, max_length=6, description="numbers of the lessons it uses")
    reason: str = Field(default="", max_length=400)
    probability: float | None = Field(default=None, ge=0, le=1, description="chance that it survives")


class Idea(Record):
    """A proposal that code accepted. ``refused`` lists what was turned down on the way."""

    number: int
    proposal: Proposal
    chosen_by: str
    refused: list[str] = Field(default_factory=list)
    usd: float = 0.0


class Study(Record):
    """One study's result, copied from the study graph by code."""

    number: int
    approved: bool
    verdict: str
    score: float | None
    bar: float
    positive_folds: int
    trials: int
    holdout_sharpe: float | None
    regimes: dict[str, float] = Field(default_factory=dict, description="Sharpe in calm, stormy, uptrend, downtrend")


class Lesson(Record):
    """What a study taught. Code writes the facts; a model may only add the sentence."""

    number: int
    market: str
    entry: Entry
    condition: Condition
    exit: Exit
    approved: bool
    score: float | None
    margin: float | None = Field(description="score minus the bar; above zero clears it")
    calm: float | None
    stormy: float | None
    uptrend: float | None
    downtrend: float | None
    note: str


class Decision(Record):
    """A person's signed answer on an approved study."""

    number: int
    choice: Literal["approve", "reject"]
    by: str
    reason: str
    at: str


class Extension(Record):
    """A person's signed answer to a stop: go on, with this much more."""

    number: int
    by: str = Field(min_length=1)
    reason: str = Field(min_length=1)
    more_studies: int = Field(default=0, ge=0)
    more_trials: int = Field(default=0, ge=0)
    more_usd: float = Field(default=0.0, ge=0)
    more_minutes: float = Field(default=0.0, ge=0)
    at: float = Field(default=0.0, description="seconds since 1970; set by code")

    @model_validator(mode="after")
    def _adds_something(self) -> Extension:
        if not (self.more_studies or self.more_trials or self.more_usd or self.more_minutes):
            raise ValueError("an extension must add studies, trials, money or time")
        return self


class Stop(Record):
    """Why the run stopped. It waits here until a person extends it, for days if needed."""

    reason: str
    studies: int
    trials: int
    usd: float
    at: float = Field(default=0.0, description="seconds since 1970; set by code")
