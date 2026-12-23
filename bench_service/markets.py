"""Hidden markets. Each one is made up, new, and dealt once. What is planted in it stays here
until the verdict; the page gets a name and a price line."""

from __future__ import annotations

import random
import secrets
from dataclasses import dataclass

from pydantic import BaseModel, Field

from bench_service.table import Table
from research_bench import tools

DEAL = 3
KINDS = ("noise", "noise", "trend", "meanrev")          # half of the markets hold nothing
FIRST_SEED, LAST_SEED = 10_000_000, 99_999_999          # far from every seed used to build or test the rules
LINE_POINTS = 120


@dataclass(frozen=True)
class Market:
    id: str
    kind: str
    seed: int

    @property
    def source(self) -> str:
        """The engine's name for it. It holds the answer, so it never leaves the service early."""
        return f"synthetic:{self.kind}:{self.seed}"

    @property
    def name(self) -> str:
        return f"Market {self.id}"


class MarketCard(BaseModel):
    """What a visitor may see of a market before the verdict."""

    id: str
    name: str
    line: list[float] = Field(description="closing prices before the locked part, thinned, first = 100")
    years: float = Field(description="years of prices a study may look at")
    locked_years: float = Field(description="years at the end that stay locked")


def deal(table: Table, dice: random.Random | None = None) -> list[Market]:
    """Make new markets and remember what is planted in each."""
    dice = dice or secrets.SystemRandom()
    markets = []
    while len(markets) < DEAL:
        market = Market(secrets.token_hex(3).upper(), dice.choice(KINDS), dice.randint(FIRST_SEED, LAST_SEED))
        if table.put_new(f"market#{market.id}", "card", {"kind": market.kind, "seed": str(market.seed)}):
            markets.append(market)
    return markets


def find(table: Table, market_id: str) -> Market | None:
    """A market dealt before, or None."""
    row = table.get(f"market#{market_id}", "card")
    return Market(market_id, row["kind"], int(row["seed"])) if row else None


def card(market: Market) -> MarketCard:
    """The public face of a market: the open part of its prices, nothing of the locked part."""
    prices = tools.load(market.source).close
    open_part = prices[: len(prices) - tools.PROTO.holdout_days]
    step = max(1, len(open_part) // LINE_POINTS)
    return MarketCard(id=market.id, name=market.name,
                      line=[round(100 * price / open_part[0], 1) for price in open_part[::step]],
                      years=round(len(open_part) / 252, 1),
                      locked_years=round(tools.PROTO.holdout_days / 252, 1))
