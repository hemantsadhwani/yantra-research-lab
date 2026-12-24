"""The HTTP edge of the console: typed requests in, typed answers and one event stream out.

    MODELS=offline python -m uvicorn bench_service.app:app --port 18090      # rules, no key, no cost
"""

from __future__ import annotations

import hmac
import logging
import uuid
from typing import Annotated, Literal

from ag_ui.core import RunAgentInput
from fastapi import APIRouter, Depends, FastAPI, Request
from fastapi.responses import JSONResponse, StreamingResponse
from pydantic import BaseModel, Field

from bench_service import markets, studies
from bench_service.identity import NotAllowed, Person, TokenCheck, signed_out
from bench_service.luck import TableLuck
from bench_service.settings import Settings, from_environment
from bench_service.spend import DailySpend
from bench_service.stream import Order, server_sent, study_events
from bench_service.table import DynamoTable, MemoryTable, Table
from bench_service.view import StudyView
from research_bench.luck import HoldoutSealed

MAX_BODY = 8_192
router = APIRouter(prefix="/api")


class Problem(BaseModel):
    """The one shape of every refusal."""

    error: Literal["bad_request", "not_found", "too_large", "forbidden", "daily_cap", "visitor_cap",
                   "market_used", "signed_out", "no_team", "try_later"]
    message: str


class SignIn(BaseModel):
    page: str = Field(description="the address of Cognito's sign-in page")
    client: str = Field(description="the console's app id there; it is not a secret")


class Health(BaseModel):
    environment: str
    models: Literal["bedrock", "offline"]
    daily_usd: float
    used_usd: float = Field(description="spent today, plus what running studies hold")
    studies_left: int
    sign_in: SignIn | None = Field(description="null when sign-in is switched off")


class Deal(BaseModel):
    markets: list[markets.MarketCard]


class OpenAttempt(BaseModel):
    """The answer to "open the locked data again". It is always a refusal."""

    opened: Literal[False] = False
    refused_by: Literal["database", "code"]
    reason: str
    first_opened_by: str | None = Field(default=None, description="the study that used the one opening")


def refusal(status: int, error: str, message: str) -> JSONResponse:
    return JSONResponse(Problem(error=error, message=message).model_dump(), status_code=status)


def visitor_or_person(request: Request) -> Person | None:
    """The signed-in person, or None for the public demo. A bad token is refused, never taken as a visitor."""
    header = request.headers.get("authorization")
    if header is None:
        return None
    check: TokenCheck | None = request.app.state.tokens
    if check is None:
        raise signed_out("Sign-in is switched off.")
    return check.person(header)


def signed_in(person: Annotated[Person | None, Depends(visitor_or_person)]) -> Person:
    """The signed-in person. Without one the request is refused."""
    if person is None:
        raise signed_out("You are not signed in.")
    return person


@router.get("/health")
def health(request: Request) -> Health:
    """Which deployment this is, and how much of today's money is left."""
    settings: Settings = request.app.state.settings
    spend = DailySpend(request.app.state.table, settings)
    sign_in = SignIn(page=settings.sign_in_page, client=settings.sign_in_client) if request.app.state.tokens else None
    return Health(environment=settings.environment, models=settings.models, daily_usd=settings.daily_usd,
                  used_usd=spend.used(), studies_left=spend.studies_left(), sign_in=sign_in)


@router.post("/markets")
def deal_markets(request: Request) -> Deal:
    """Three new hidden markets."""
    return Deal(markets=[markets.card(market) for market in markets.deal(request.app.state.table)])


@router.post("/markets/{market_id}/open-locked-data",
             responses={404: {"model": Problem}})
def open_locked_data(market_id: str, request: Request) -> OpenAttempt:
    """Try to open a market's locked data by hand. There is no way to succeed."""
    market = markets.find(request.app.state.table, market_id)
    if market is None:
        return refusal(404, "not_found", "That market is not on the table any more.")
    luck = TableLuck(request.app.state.table)
    if luck.holdout_available(market.source):
        return OpenAttempt(refused_by="code", reason="No strategy has passed the bar on this market. "
                                                     "Only a strategy that passes it can open the locked data.")
    if luck.answer_shown(market.source):
        return OpenAttempt(refused_by="database", reason="The true answer of this market was shown, so its "
                                                         "locked data is closed for good.")
    try:
        luck.claim_holdout(market.source, f"visitor-{uuid.uuid4().hex[:8]}", "a second look")
    except HoldoutSealed:
        first = luck.log(market.source)["studies"][0]["study"]
        return OpenAttempt(refused_by="database", first_opened_by=first,
                           reason="The locked data opens once per market. A study already used that opening.")
    raise RuntimeError("the locked data opened twice")


@router.get("/studies", responses={401: {"model": Problem}, 403: {"model": Problem}, 503: {"model": Problem}})
def kept_studies(request: Request, person: Annotated[Person, Depends(signed_in)]) -> studies.KeptStudies:
    """The studies this person's team kept, newest first."""
    return studies.listed(request.app.state.table, person)


@router.get("/studies/{study_id}",
            responses={401: {"model": Problem}, 403: {"model": Problem}, 404: {"model": Problem},
                       503: {"model": Problem}})
def kept_study(study_id: str, request: Request, person: Annotated[Person, Depends(signed_in)]) -> studies.KeptStudy:
    """One study of this person's team."""
    found = studies.opened(request.app.state.table, person, study_id)
    if found is None:
        raise NotAllowed(404, "not_found", "Your team has no such study.")
    return found


def _question(body: RunAgentInput) -> tuple[str, str]:
    """The idea (the last user message) and the market the visitor picked."""
    said = [m.content for m in body.messages if m.role == "user" and isinstance(m.content, str)]
    forwarded = body.forwarded_props if isinstance(body.forwarded_props, dict) else {}
    return " ".join(said[-1].split()) if said else "", str(forwarded.get("market", ""))


def _visitor(request: Request, person: Person | None) -> str:
    """Whom the daily count belongs to: the person, or the address as CloudFront saw it, without its port."""
    if person:
        return f"person#{person.id}"
    seen = request.headers.get("cloudfront-viewer-address", "")
    return seen.rsplit(":", 1)[0] or (request.client.host if request.client else "unknown")


@router.post("/agui", response_class=StreamingResponse,
             responses={200: {"model": StudyView, "description": "An AG-UI event stream. Each STATE_SNAPSHOT "
                                                                 "holds this shape."},
                        400: {"model": Problem}, 401: {"model": Problem}, 403: {"model": Problem},
                        404: {"model": Problem}, 409: {"model": Problem}, 429: {"model": Problem},
                        503: {"model": Problem}})
def run_study(body: RunAgentInput, request: Request,
              person: Annotated[Person | None, Depends(visitor_or_person)]) -> StreamingResponse:
    """Run one real study on a hidden market, and stream its steps. It is kept for a signed-in person."""
    settings, table = request.app.state.settings, request.app.state.table
    idea, market_id = _question(body)
    if not 3 <= len(idea) <= settings.idea_length:
        return refusal(400, "bad_request", f"Write an idea of 3 to {settings.idea_length} characters.")
    market = markets.find(table, market_id)
    if market is None:
        return refusal(404, "not_found", "That market is not on the table any more. Deal new ones.")
    if not TableLuck(table).holdout_available(market.source):
        return refusal(409, "market_used", "This market already had its study, so nothing new can be approved on it. "
                                           "Pick another market, or deal new ones.")
    spend = DailySpend(table, settings)
    if not spend.studies_left():
        return refusal(429, "daily_cap", "Today's budget for live studies is used up. It is back at 00:00 UTC.")
    if not spend.visitor_may_start(_visitor(request, person)):
        return refusal(429, "visitor_cap", f"You have run {settings.visitor_studies} studies today, the limit for one person.")
    day = spend.hold()
    if day is None:
        return refusal(429, "daily_cap", "Today's budget for live studies is used up. It is back at 00:00 UTC.")
    order = Order(market=market, idea=idea, day=day, thread_id=body.thread_id, run_id=body.run_id,
                  person=person)
    return StreamingResponse(server_sent(study_events(order, table, settings)), media_type="text/event-stream",
                             headers={"cache-control": "no-store", "x-accel-buffering": "no"})


async def guard(request: Request, call_next):
    """Refuse what did not come through CloudFront, and what is too large to be an idea."""
    secret = request.app.state.settings.origin_secret
    if request.url.path != "/healthz":
        if secret and not hmac.compare_digest(request.headers.get("x-origin-verify", ""), secret):
            return refusal(403, "forbidden", "Use the console's address.")
        if int(request.headers.get("content-length") or 0) > MAX_BODY:
            return refusal(413, "too_large", "That request is too large.")
    response = await call_next(request)
    response.headers.setdefault("cache-control", "no-store")        # an answer may belong to one team
    return response


def not_allowed(_: Request, refused: NotAllowed) -> JSONResponse:
    return refusal(refused.status, refused.error, refused.message)


def healthz() -> dict[str, bool]:
    """The server is up. For the Lambda adapter."""
    return {"ok": True}


def create_app(settings: Settings | None = None, table: Table | None = None,
               tokens: TokenCheck | None = None) -> FastAPI:
    """The service, over the deployment's table or one kept in memory. ``tokens`` is given only by tests."""
    settings = settings or from_environment()
    app = FastAPI(title="Yantra bench service", version="1", docs_url=None, redoc_url=None)
    app.state.settings = settings
    app.state.table = table or (DynamoTable(settings.table) if settings.table else MemoryTable())
    if tokens is None and settings.sign_in_issuer:
        tokens = TokenCheck(settings.sign_in_issuer, settings.sign_in_client)
    app.state.tokens = tokens
    app.middleware("http")(guard)
    app.add_exception_handler(NotAllowed, not_allowed)
    app.add_api_route("/healthz", healthz, include_in_schema=False)
    app.include_router(router)
    return app


logging.basicConfig(level=logging.INFO)
app = create_app()
