"""The provider contract and the helpers every provider shares."""

from __future__ import annotations

import json
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from typing import Any, Literal, Protocol, runtime_checkable

from pydantic import BaseModel, ValidationError

StructuredMode = Literal["native", "json_schema", "prompt", "none"]

REPAIR_TEMPLATE = (
    "Your previous reply was not valid JSON for this schema: {error}. "
    "Reply with only the JSON."
)


class LLMResponse(BaseModel):
    """What every provider returns. ``parsed`` is set iff a schema was requested."""

    text: str
    parsed: Any | None = None
    provider: str
    model: str
    input_tokens: int
    output_tokens: int
    cache_read_tokens: int = 0
    cache_write_tokens: int = 0
    cost_usd: float
    structured_mode: StructuredMode


@runtime_checkable
class Provider(Protocol):
    name: str
    model: str

    def complete(
        self,
        *,
        system: str,
        messages: list[dict],
        max_tokens: int,
        schema: type[BaseModel] | None = None,
        cache_system: bool = True,
    ) -> LLMResponse:
        """One answer, or ``ModelCallFailed`` with what the failed attempts cost."""


class ProviderUnavailable(RuntimeError):
    """The provider cannot run here (no credentials, SDK missing, server unreachable)."""


# Charged when a call went out and no answer came back, because its real cost is then unknown. It is
# more than two full attempts of the dearest priced model at the sizes used here (about $0.004 each).
LOST_CALL_USD = 0.01
_NEVER_SENT = ("NoCredentialsError", "PartialCredentialsError", "ParamValidationError", "UnknownPrice",
               "EndpointConnectionError", "ConnectTimeoutError", "ImportError", "ModuleNotFoundError")


class ModelCallFailed(RuntimeError):
    """A model gave nothing usable. It carries what the attempts cost; ``__cause__`` is the real error."""

    def __init__(self, error: Exception, model: str, input_tokens: int, output_tokens: int, cost_usd: float) -> None:
        super().__init__(f"{type(error).__name__}: {error}")
        self.model = model
        self.input_tokens = input_tokens
        self.output_tokens = output_tokens
        self.cost_usd = cost_usd


def _may_be_billed(error: Exception) -> bool:
    """True when the service may have done the work although no answer arrived."""
    if isinstance(error, ValidationError | ProviderUnavailable) or type(error).__name__ in _NEVER_SENT:
        return False                    # an answer that did not fit is already counted; the others never ran
    status = getattr(error, "status_code", None)
    response = getattr(error, "response", None)
    if status is None and isinstance(response, dict):
        status = response.get("ResponseMetadata", {}).get("HTTPStatusCode", 400)
    return not isinstance(status, int) or status >= 500 or status in (408, 424)


def failure_cost(error: Exception) -> ModelCallFailed:
    """What a failed call cost, whatever the error was. An unknown cost is a fixed charge, never zero."""
    if isinstance(error, ModelCallFailed):
        return error
    return ModelCallFailed(error, "unknown", 0, 0, LOST_CALL_USD if _may_be_billed(error) else 0.0)


@contextmanager
def failures_keep_their_cost(model: str, spent: Callable[[], tuple[int, int, float]],
                             local: bool = False) -> Iterator[None]:
    """Turn any error inside into ``ModelCallFailed`` with the tokens and dollars ``spent`` so far.
    A ``local`` model costs nothing. ``ProviderUnavailable`` passes through: nothing was asked."""
    try:
        yield
    except ProviderUnavailable:
        raise
    except Exception as error:
        input_tokens, output_tokens, cost_usd = spent()
        lost = LOST_CALL_USD if not local and _may_be_billed(error) else 0.0
        raise ModelCallFailed(error, model, input_tokens, output_tokens, cost_usd + lost) from error


def extract_json(text: str) -> str:
    """Best-effort: strip a code fence / preamble and return the outermost ``{...}``.

    Only used on the prompt-mode path, where the model was *asked* for JSON but not
    constrained to it. Returns the input unchanged if no object is found, so the
    schema validator produces the error message the repair round-trip quotes.
    """
    candidate = text.strip()
    if "```" in candidate:
        for part in candidate.split("```"):
            cleaned = part.strip()
            if cleaned.startswith("json"):
                cleaned = cleaned[4:].strip()
            if cleaned.startswith("{"):
                candidate = cleaned
                break
    start, end = candidate.find("{"), candidate.rfind("}")
    if start == -1 or end == -1 or end < start:
        return candidate
    return candidate[start:end + 1]


def validate_text(schema: type[BaseModel], text: str) -> BaseModel:
    """Validate a model reply against ``schema``; raises ``ValidationError``."""
    return schema.model_validate_json(extract_json(text))


def schema_instruction(schema: type[BaseModel]) -> str:
    """The suffix appended to the system prompt when the provider can't constrain output."""
    return (
        "\n\nRespond with ONLY a JSON object (no prose, no code fences) that validates "
        "against this JSON schema:\n" + json.dumps(schema.model_json_schema())
    )


def short_error(err: ValidationError) -> str:
    """A compact error string for the repair prompt (the full one can be very long)."""
    return "; ".join(
        f"{'.'.join(str(p) for p in e['loc']) or '<root>'}: {e['msg']}"
        for e in err.errors()[:5]
    )
