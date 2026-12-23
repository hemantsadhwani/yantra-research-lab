"""Print the service's contract as OpenAPI, with the saved-data shapes added. The console's types
are generated from it, so nobody types a response shape by hand.

    python -m bench_service.contract > web/openapi.json
"""

from __future__ import annotations

import json
import sys

from pydantic.json_schema import models_json_schema

from bench_service import saved
from bench_service.app import create_app
from bench_service.settings import Settings

SAVED = [saved.SavedStudies, saved.RecordedRun, saved.SavedProgrammes, saved.Scorecard]


def contract() -> dict:
    """The OpenAPI document of the service plus the saved-data models."""
    document = create_app(Settings()).openapi()
    _, extra = models_json_schema([(model, "serialization") for model in SAVED],
                                  ref_template="#/components/schemas/{model}")
    document["components"]["schemas"] = {**extra["$defs"], **document["components"]["schemas"]}
    return document


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", newline="\n")
    print(json.dumps(contract(), indent=1, sort_keys=True))
