"""Every setting of the service, read from the environment in this one place."""

from __future__ import annotations

import os
from dataclasses import dataclass


@dataclass(frozen=True)
class Settings:
    """The limits are dollars and counts per UTC day. No request can change one."""

    environment: str = "local"
    table: str = ""                 # DynamoDB table; empty keeps everything in memory
    origin_secret: str = ""         # CloudFront sends it; a request without it is refused
    models: str = "offline"         # "bedrock", or "offline" for rules in place of the models
    daily_usd: float = 0.20
    study_usd: float = 0.02         # the study stops asking models at this point
    reserve_usd: float = 0.03       # held before a study starts: its cap, and its last call and report
    visitor_studies: int = 6
    idea_length: int = 300


def from_environment() -> Settings:
    """The settings of this deployment."""
    value = os.environ.get
    return Settings(
        environment=value("YANTRA_ENV", "local"),
        table=value("STATE_TABLE", ""),
        origin_secret=value("ORIGIN_SECRET", ""),
        models=value("MODELS", "offline"),
        daily_usd=float(value("DAILY_USD", "0.20")),
        visitor_studies=int(value("VISITOR_STUDIES", "6")),
    )
