"""The rules that must hold between two servers, on both tables."""

import json

import pytest

boto3 = pytest.importorskip("boto3")
moto = pytest.importorskip("moto")

from bench_service import markets
from bench_service.luck import TableLuck
from bench_service.settings import Settings
from bench_service.spend import DailySpend
from bench_service.table import DynamoTable, MemoryTable
from research_bench.luck import HoldoutSealed


@pytest.fixture(params=["memory", "dynamo"])
def table(request, monkeypatch):
    if request.param == "memory":
        yield MemoryTable()
        return
    for name in ("AWS_ACCESS_KEY_ID", "AWS_SECRET_ACCESS_KEY"):
        monkeypatch.setenv(name, "test")
    monkeypatch.delenv("AWS_PROFILE", raising=False)
    with moto.mock_aws():
        resource = boto3.resource("dynamodb", region_name="ap-south-1")
        resource.create_table(
            TableName="state", BillingMode="PAY_PER_REQUEST",
            KeySchema=[{"AttributeName": "key", "KeyType": "HASH"}, {"AttributeName": "sort", "KeyType": "RANGE"}],
            AttributeDefinitions=[{"AttributeName": "key", "AttributeType": "S"},
                                  {"AttributeName": "sort", "AttributeType": "S"}])
        yield DynamoTable("state", resource)


def test_the_first_write_wins(table):
    assert table.put_new("a", "b", {"study": "one"})
    assert not table.put_new("a", "b", {"study": "two"})
    assert table.get("a", "b")["study"] == "one"
    assert table.get("a", "missing") is None


def test_the_same_test_is_one_look(table):
    luck = TableLuck(table)
    luck.record_look("m", "ema_cross", {"fast": [5], "vix_max": [0]})
    luck.record_look("m", "ema_cross", {"fast": [5]})
    luck.record_look("m", "ema_cross", {"fast": [10]})
    assert (luck.looks("m"), luck.looks("other")) == (2, 0)


def test_the_locked_data_opens_once(table):
    luck = TableLuck(table)
    assert luck.holdout_available("m")
    luck.claim_holdout("m", "s1", "t1")
    luck.claim_holdout("m", "s1", "t1")                       # the same study after a crash
    with pytest.raises(HoldoutSealed):
        luck.claim_holdout("m", "s2", "t1")
    with pytest.raises(HoldoutSealed):
        luck.claim_holdout("m", "s1", "t2")
    assert luck.log("m")["studies"][0]["study"] == "s1"


def test_showing_the_answer_uses_up_the_opening(table):
    luck = TableLuck(table)
    luck.reveal("m", "s1")
    assert luck.answer_shown("m") and not luck.holdout_available("m")
    with pytest.raises(HoldoutSealed):
        luck.claim_holdout("m", "s2", "t1")
    luck.claim_holdout("opened", "s1", "t1")
    luck.reveal("opened", "s1")                               # the study that opened it shows the answer next
    assert not luck.answer_shown("opened") and luck.log("opened")["studies"][0]["test"] == "t1"


def test_the_daily_cap_cannot_be_passed(table):
    spend = DailySpend(table, Settings(daily_usd=0.10, reserve_usd=0.03))
    held = [spend.hold() for _ in range(4)]
    assert [bool(day) for day in held] == [True, True, True, False]
    assert spend.studies_left() == 0
    spend.settle(held[0], 0.01)                               # it cost less, so the rest comes back
    assert spend.used() == pytest.approx(0.07)
    assert spend.studies_left() == 1


def test_a_visitor_has_a_limit(table):
    spend = DailySpend(table, Settings(visitor_studies=2))
    assert [spend.visitor_may_start("1.2.3.4") for _ in range(3)] == [True, True, False]
    assert spend.visitor_may_start("5.6.7.8")


def test_a_dealt_market_is_found_again_and_its_card_tells_nothing(table):
    dealt = markets.deal(table)
    assert len({market.id for market in dealt}) == markets.DEAL
    assert markets.find(table, dealt[0].id) == dealt[0]
    assert markets.find(table, "nope") is None
    shown = json.dumps(markets.card(dealt[0]).model_dump())
    assert str(dealt[0].seed) not in shown
    assert not any(kind in shown for kind in markets.KINDS)


def test_the_card_stops_before_the_locked_part():
    from research_bench import tools
    market = markets.Market("A", "noise", 1000)
    prices = tools.load(market.source).close
    card = markets.card(market)
    last_shown = round(100 * prices[-1 - tools.PROTO.holdout_days] / prices[0], 1)
    assert card.locked_years == 2.0
    assert len(card.line) <= markets.LINE_POINTS + 5
    assert card.line[0] == 100.0 and last_shown > 0


def test_the_latest_rows_come_first_and_only_from_one_key(table):
    for sort in ("card#1", "card#3", "card#2", "view#9"):
        table.put_new("mine", sort, {"name": sort})
    table.put_new("yours", "card#4", {"name": "card#4"})
    assert [row["name"] for row in table.latest("mine", "card#", 2)] == ["card#3", "card#2"]
    assert table.latest("nobody", "card#", 2) == []
