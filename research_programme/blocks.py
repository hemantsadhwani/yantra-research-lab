"""The blocks an idea is built from. An idea is one market, one entry, one condition and one exit.

Five entries, five conditions and three exits give 75 ideas on every market: too many to try in
one night, so choosing well matters. All blocks are fixed code, checked for looking ahead; no
chooser can write a new one.
"""

from __future__ import annotations

import itertools
from functools import lru_cache
from typing import get_args

from quant_engine.templates import EXTRA_FILTERS, FILTER_SPACE, TEMPLATES
from research_bench import tools
from research_programme.schemas import Condition, Entry, Exit, Proposal

CONDITIONS: dict[str, dict[str, list[float]]] = {
    "any": {},
    "calm": {"vix_max": [20]},
    "stormy": {"vix_min": [20]},
    "uptrend": {"trend_ema": [200]},
    "downtrend": {"trend_below": [200]},
}
EXITS: dict[str, dict[str, list[float]]] = {"own": {}, "stop": {"atr_stop": [2.0]}, "quick": {"max_hold": [5]}}

ENTRY_WORDS = {
    "ema_cross": "follow the trend when a fast average crosses a slow one",
    "donchian_breakout": "buy a break above the recent high",
    "rsi_reversion": "buy a dip when RSI is oversold",
    "bollinger_reversion": "buy a dip below the lower Bollinger band",
    "fib_pullback": "buy a pullback in an uptrend",
}
CONDITION_WORDS = {"any": "", "calm": ", only when volatility is low", "stormy": ", only when volatility is high",
                   "uptrend": ", only above the 200-day average", "downtrend": ", only below the 200-day average"}
EXIT_WORDS = {"own": "", "stop": ", with a stop-loss", "quick": ", and sell within five days"}


def catalogue() -> dict:
    """The bench's catalogue plus the extra filters the blocks use."""
    return {name: {**entry, "filters": {**FILTER_SPACE, **EXTRA_FILTERS}} for name, entry in tools.catalogue().items()}


def params(proposal: Proposal) -> dict[str, list[float]]:
    """The parameter lists a study runs for this idea: the entry's full grid under one condition and exit."""
    return {**TEMPLATES[proposal.entry].space, **CONDITIONS[proposal.condition], **EXITS[proposal.exit]}


@lru_cache(maxsize=None)
def block_trials(entry: Entry, condition: Condition, exit_: Exit) -> int:
    """How many parameter sets these blocks cost, on any market."""
    return tools.n_trials(params(Proposal(market="any", entry=entry, condition=condition, exit=exit_)))


def trials(proposal: Proposal) -> int:
    """How many parameter sets the idea costs."""
    return block_trials(proposal.entry, proposal.condition, proposal.exit)


def words(proposal: Proposal) -> str:
    """The idea in one plain sentence."""
    text = f"{ENTRY_WORDS[proposal.entry]}{CONDITION_WORDS[proposal.condition]}{EXIT_WORDS[proposal.exit]}"
    return f"On {proposal.market}: {text}."


def key(proposal: Proposal) -> tuple[str, str, str, str]:
    """What makes two ideas the same study."""
    return proposal.market, proposal.entry, proposal.condition, proposal.exit


@lru_cache(maxsize=256)
def all_proposals(markets: tuple[str, ...]) -> tuple[Proposal, ...]:
    """Every idea that can be built for these markets, in a fixed order: simple ones first."""
    choices = itertools.product(get_args(Exit), get_args(Condition), get_args(Entry), markets)
    return tuple(Proposal(market=market, entry=entry, condition=condition, exit=exit_)
                 for exit_, condition, entry, market in choices)
