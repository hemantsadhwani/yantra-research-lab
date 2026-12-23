"""What a failed call cost: no provider may lose the tokens of a call that was billed."""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from llm_gateway.anthropic_provider import AnthropicProvider
from llm_gateway.base import LOST_CALL_USD, ModelCallFailed, ProviderUnavailable, failure_cost
from llm_gateway.converse_provider import ATTEMPTS, CONNECT_SECONDS, READ_SECONDS, ConverseProvider
from llm_gateway.tests.test_converse import FakeClient, reply
from llm_gateway.tests.test_router import BAD, Pick, _NoParseClient

ASK = {"system": "s", "messages": [{"role": "user", "content": "q"}], "max_tokens": 50, "schema": Pick}


class ReadTimeoutError(Exception):
    """The name botocore gives a call that went out and never answered."""


class EndpointConnectionError(Exception):
    """The name botocore gives a call that never reached the service."""


class ServiceError(Exception):
    def __init__(self, status: int) -> None:
        super().__init__(f"status {status}")
        self.response = {"Error": {"Code": "X"}, "ResponseMetadata": {"HTTPStatusCode": status}}


def fail(*replies) -> ModelCallFailed:
    with pytest.raises(ModelCallFailed) as caught:
        ConverseProvider("deepseek.v3.2", client=FakeClient(list(replies))).complete(**ASK)
    return caught.value


def test_three_unusable_replies_cost_what_they_cost() -> None:
    bad = reply("not json", i=1000, o=100)
    error = fail(bad, bad, bad)                                     # native, prompt, repair
    assert (error.model, error.input_tokens, error.output_tokens) == ("deepseek.v3.2", 3000, 300)
    assert error.cost_usd == pytest.approx((3000 * 0.74 + 300 * 2.22) / 1e6)
    assert isinstance(error.__cause__, ValidationError) and str(error).startswith("ValidationError: ")


def test_a_call_that_never_answered_is_charged_a_fixed_amount_on_top() -> None:
    known = (1000 * 0.74 + 100 * 2.22) / 1e6
    assert fail(reply("no", i=1000, o=100), ReadTimeoutError()).cost_usd == pytest.approx(known + LOST_CALL_USD)
    assert fail(ServiceError(503)).cost_usd == LOST_CALL_USD


@pytest.mark.parametrize("error", [ServiceError(429), ServiceError(403), EndpointConnectionError()])
def test_a_call_the_service_refused_or_never_saw_costs_nothing(error: Exception) -> None:
    assert fail(error).cost_usd == 0.0


def test_the_anthropic_provider_keeps_the_cost_too() -> None:
    with pytest.raises(ModelCallFailed) as caught:
        AnthropicProvider(client=_NoParseClient([BAD, BAD])).complete(system="s", messages=[], max_tokens=5, schema=Pick)
    assert caught.value.input_tokens == 20 and caught.value.cost_usd > 0


def test_any_error_can_be_asked_what_it_cost() -> None:
    assert failure_cost(ProviderUnavailable("no key")).cost_usd == 0.0
    assert failure_cost(RuntimeError("?")).cost_usd == LOST_CALL_USD
    known = ModelCallFailed(ValueError("x"), "m", 1, 2, 0.5)
    assert failure_cost(known) is known


def test_a_hung_call_ends_long_before_the_function_does() -> None:
    boto3 = pytest.importorskip("boto3")
    provider = ConverseProvider()
    provider._session = boto3.session.Session(aws_access_key_id="test", aws_secret_access_key="test")
    config = provider.client.meta.config
    assert (config.connect_timeout, config.read_timeout) == (CONNECT_SECONDS, READ_SECONDS)
    assert config.retries["total_max_attempts"] == ATTEMPTS
    assert ATTEMPTS * (CONNECT_SECONDS + READ_SECONDS) < 180 / 2     # the console's Lambda stops at 180 s


def test_a_refusal_after_two_replies_costs_the_two_replies() -> None:
    error = fail(reply("x", i=10, o=0), reply("x", i=10, o=0), ServiceError(429))
    assert error.input_tokens == 20
