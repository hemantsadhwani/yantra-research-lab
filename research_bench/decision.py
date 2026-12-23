"""The human decision: who decided, what, why and when. Code refuses an unsigned one."""

from __future__ import annotations

import datetime as dt
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, StringConstraints

Filled = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]


class HumanDecision(BaseModel):
    """What the person sends back to a paused study."""

    model_config = ConfigDict(extra="forbid")

    choice: Literal["approve", "reject"]
    by: Filled
    reason: Filled


def decision_record(answer: object) -> dict:
    """The decision with the time added by code. Raises ValueError when the name or the
    reason is missing."""
    decision = HumanDecision.model_validate(answer)
    return {**decision.model_dump(), "at": dt.datetime.now(dt.UTC).isoformat(timespec="seconds")}
