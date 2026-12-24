"""Who may come in, and what each team may see. The tokens are signed with a key made here."""

import json
import time

import pytest

pytest.importorskip("ag_ui")
pytest.importorskip("httpx")
jwt = pytest.importorskip("jwt")
rsa = pytest.importorskip("cryptography.hazmat.primitives.asymmetric.rsa")

from fastapi.testclient import TestClient

from bench_service.app import create_app
from bench_service.identity import TokenCheck
from bench_service.settings import Settings
from bench_service.table import MemoryTable
from bench_service.tests.test_service import DIPS, NOISE, ask, read, seat

POOL, APP = "https://cognito.example/pool", "console-app"
KEY = rsa.generate_private_key(public_exponent=65537, key_size=2048)
OTHER_KEY = rsa.generate_private_key(public_exponent=65537, key_size=2048)
SIGN_IN = Settings(sign_in_issuer=POOL, sign_in_client=APP, sign_in_page="https://sign-in.example")


def token(who="asha", *groups, key=KEY, algorithm="RS256", **changes):
    claims = {"sub": f"id-of-{who}", "username": who, "iss": POOL, "client_id": APP, "token_use": "access",
              "iat": int(time.time()), "exp": int(time.time()) + 600, "cognito:groups": list(groups)}
    claims |= changes
    return jwt.encode({name: value for name, value in claims.items() if value is not None}, key, algorithm=algorithm)


def signed(who="asha", *groups, **changes):
    return {"authorization": f"Bearer {token(who, *groups, **changes)}"}


@pytest.fixture
def table():
    return MemoryTable()


@pytest.fixture
def client(table):
    return TestClient(create_app(SIGN_IN, table, TokenCheck(POOL, APP, key_for=lambda _: KEY.public_key())))


def run(client, table, market, headers=None):
    """One whole study. Returns the id it was kept under, or None."""
    seat(table, market)
    events = read(client.post("/api/agui", json=ask("Buy oversold dips", market.id), headers=headers or {}))
    assert events[-1]["type"] == "RUN_FINISHED"
    return next((event["value"]["id"] for event in events if event["type"] == "CUSTOM"), None)


def listed(client, headers):
    return [card["id"] for card in client.get("/api/studies", headers=headers).json()["studies"]]


REFUSED = {
    "no token": {},
    "nonsense": {"authorization": "Bearer nonsense"},
    "another way of signing in": {"authorization": f"Basic {token()}"},
    "changed": {"authorization": f"Bearer {token()[:-6]}AAAAAA"},
    "signed by someone else": signed(key=OTHER_KEY),
    "signed with a shared word": signed(key="a shared word that is long enough", algorithm="HS256"),
    "not signed": signed(key=None, algorithm="none"),
    "expired": signed(exp=int(time.time()) - 120),
    "an ID token": signed(token_use="id"),
    "another app": signed(client_id="another-app"),
    "another pool": signed(iss="https://cognito.example/other"),
    "nobody": signed(sub=None),
}


@pytest.mark.parametrize("why", REFUSED)
def test_a_bad_token_is_refused_everywhere(client, table, why):
    seat(table, NOISE)
    for answer in (client.get("/api/studies", headers=REFUSED[why]), client.get("/api/studies/x", headers=REFUSED[why])):
        assert (answer.status_code, answer.json()["error"]) == (401, "signed_out")
    if why != "no token":                                   # without one it is the public demo
        assert client.post("/api/agui", json=ask("Buy dips", NOISE.id), headers=REFUSED[why]).status_code == 401


@pytest.mark.parametrize("groups", [("team-north", "team-south"), ("team-",), ("team-a#b",)])
def test_the_service_never_guesses_a_team(client, groups):
    answer = client.get("/api/studies", headers=signed("asha", *groups))
    assert (answer.status_code, answer.json()["error"]) == (403, "no_team")


@pytest.mark.parametrize("groups", [[1], 5, "team-north", {"team-north": 1}])
def test_teams_in_a_shape_we_do_not_know_are_refused(client, groups):
    answer = client.get("/api/studies", headers=signed(**{"cognito:groups": groups}))
    assert (answer.status_code, answer.json()["error"]) == (403, "no_team")


@pytest.mark.parametrize("trouble", [jwt.PyJWKClientConnectionError("no answer"), ValueError("not JSON")])
def test_when_the_keys_cannot_be_read_nobody_enters_and_nobody_is_signed_out(table, trouble):
    def broken(_):
        raise trouble
    client = TestClient(create_app(SIGN_IN, table, TokenCheck(POOL, APP, key_for=broken)))
    answer = client.get("/api/studies", headers=signed())
    assert (answer.status_code, answer.json()["error"]) == (503, "try_later")


def test_a_team_sees_its_own_studies_and_nobody_else_does(client, table):
    asha, ravi, meera = signed("asha", "team-north"), signed("ravi", "team-north"), signed("meera", "team-south")
    kept = run(client, table, DIPS, asha)
    assert listed(client, asha) == listed(client, ravi) == [kept]
    card = client.get("/api/studies", headers=ravi).json()
    assert (card["space"], card["studies"][0]["by"]) == ("north", "asha")
    opened = client.get(f"/api/studies/{kept}", headers=ravi).json()
    assert opened["study"]["truth"] and opened["study"]["idea"] == "Buy oversold dips"
    assert listed(client, meera) == []
    guessed = client.get(f"/api/studies/{kept}", headers=meera)
    missing = client.get("/api/studies/nothing-here", headers=meera)
    assert (guessed.status_code, guessed.json()) == (missing.status_code, missing.json()) == (404, guessed.json())


def test_a_team_name_in_the_request_changes_nothing(client, table):
    run(client, table, DIPS, signed("asha", "team-north"))
    meera = {**signed("meera", "team-south"), "x-team": "north"}
    assert client.get("/api/studies?team=north&space=north", headers=meera).json()["studies"] == []


def test_a_person_without_a_team_is_alone(client, table):
    kept = run(client, table, NOISE, signed("asha"))
    assert listed(client, signed("asha")) == [kept]
    assert listed(client, signed("ravi")) == []
    assert client.get("/api/studies", headers=signed("asha")).json()["space"] is None


def test_a_person_named_like_a_team_is_not_that_team(client, table):
    run(client, table, DIPS, signed("asha", "team-north"))
    for name in ("north", "team#north", "team-north"):
        assert listed(client, signed("x", sub=name)) == []


def test_the_public_demo_keeps_nothing(client, table):
    assert run(client, table, NOISE) is None
    assert not [key for key, _ in table._rows if key.startswith("studies#")]


def test_the_newest_study_comes_first(client, table):
    first = run(client, table, DIPS, signed())
    second = run(client, table, NOISE, signed())
    assert sorted([first, second], reverse=True) == listed(client, signed())


def test_each_person_has_an_own_daily_count(table):
    settings = Settings(**{**SIGN_IN.__dict__, "visitor_studies": 1})
    client = TestClient(create_app(settings, table, TokenCheck(POOL, APP, key_for=lambda _: KEY.public_key())))
    run(client, table, DIPS, signed("asha"))
    seat(table, NOISE)
    body = ask("Buy dips", NOISE.id)
    assert client.post("/api/agui", json=body, headers=signed("asha")).json()["error"] == "visitor_cap"
    assert client.post("/api/agui", json=body, headers=signed("ravi")).status_code == 200


def test_a_study_that_could_not_be_kept_still_ends(client, table, monkeypatch):
    def broken(*_):
        raise RuntimeError("the table is away")
    monkeypatch.setattr("bench_service.stream.keep", broken)
    seat(table, NOISE)
    events = read(client.post("/api/agui", json=ask("Buy dips", NOISE.id), headers=signed()))
    assert events[-1]["type"] == "RUN_FINISHED"
    assert [event["value"] for event in events if event["type"] == "CUSTOM"] == [{"id": None}]


def test_the_page_learns_where_to_sign_in(client):
    assert client.get("/api/health").json()["sign_in"] == {"page": "https://sign-in.example", "client": APP}


def test_with_sign_in_switched_off_only_the_public_demo_is_left(table):
    client = TestClient(create_app(Settings(), table))
    assert client.get("/api/health").json()["sign_in"] is None
    assert client.get("/api/studies", headers=signed()).status_code == 401
    assert run(client, table, NOISE) is None


def test_no_answer_may_be_stored_on_the_way(client):
    assert client.get("/api/studies", headers=signed()).headers["cache-control"] == "no-store"
    assert json.loads(client.get("/api/health").text)
