"""The state table: four operations over DynamoDB, or over a dictionary for tests and local runs.

Every rule that must hold between two servers is one conditional write here, so the database
decides, not the server that asked first.
"""

from __future__ import annotations

import threading
import time
from decimal import Decimal
from typing import Any, Protocol

KEEP_SECONDS = 14 * 24 * 3600     # rows expire after two weeks

Row = dict[str, Any]


class Table(Protocol):
    def put_new(self, key: str, sort: str, row: Row) -> bool:
        """Write the row unless one is there. True when this call wrote it."""

    def get(self, key: str, sort: str) -> Row | None:
        """The row, or None."""

    def count(self, key: str, prefix: str) -> int:
        """How many rows of ``key`` have a sort key that starts with ``prefix``."""

    def add(self, key: str, sort: str, amount: float, limit: float | None = None) -> bool:
        """Add to the row's total in one step. False, and nothing added, if it would pass ``limit``."""


class MemoryTable:
    """The same four operations in one process. It forgets everything at exit."""

    def __init__(self) -> None:
        self._rows: dict[tuple[str, str], Row] = {}
        self._lock = threading.Lock()

    def put_new(self, key: str, sort: str, row: Row) -> bool:
        with self._lock:
            if (key, sort) in self._rows:
                return False
            self._rows[(key, sort)] = dict(row)
            return True

    def get(self, key: str, sort: str) -> Row | None:
        with self._lock:
            row = self._rows.get((key, sort))
            return dict(row) if row else None

    def count(self, key: str, prefix: str) -> int:
        with self._lock:
            return sum(1 for k, s in self._rows if k == key and s.startswith(prefix))

    def add(self, key: str, sort: str, amount: float, limit: float | None = None) -> bool:
        with self._lock:
            row = self._rows.setdefault((key, sort), {"total": 0.0})
            total = round(row["total"] + amount, 6)
            if limit is not None and total > limit:
                return False
            row["total"] = total
            return True


def _to_dynamo(row: Row) -> Row:
    return {name: Decimal(str(value)) if isinstance(value, float) else value for name, value in row.items()}


def _from_dynamo(row: Row) -> Row:
    return {name: float(value) if isinstance(value, Decimal) else value for name, value in row.items()}


class DynamoTable:
    """The table of a deployment. Keys: ``key`` and ``sort``; rows expire by ``expires``."""

    def __init__(self, name: str, resource: Any = None) -> None:
        if resource is None:
            import boto3
            resource = boto3.resource("dynamodb")
        self._table = resource.Table(name)
        self._refused = resource.meta.client.exceptions.ConditionalCheckFailedException

    def put_new(self, key: str, sort: str, row: Row) -> bool:
        item = {**_to_dynamo(row), "key": key, "sort": sort, "expires": int(time.time()) + KEEP_SECONDS}
        try:
            self._table.put_item(Item=item, ConditionExpression="attribute_not_exists(#k)",
                                 ExpressionAttributeNames={"#k": "key"})
        except self._refused:
            return False
        return True

    def get(self, key: str, sort: str) -> Row | None:
        row = self._table.get_item(Key={"key": key, "sort": sort}, ConsistentRead=True).get("Item")
        return _from_dynamo(row) if row else None

    def count(self, key: str, prefix: str) -> int:
        from boto3.dynamodb.conditions import Key
        found = self._table.query(KeyConditionExpression=Key("key").eq(key) & Key("sort").begins_with(prefix),
                                  Select="COUNT", ConsistentRead=True)
        return int(found["Count"])

    def add(self, key: str, sort: str, amount: float, limit: float | None = None) -> bool:
        request: Row = {
            "Key": {"key": key, "sort": sort},
            "UpdateExpression": "ADD #t :amount SET #e = :expires",
            "ExpressionAttributeNames": {"#t": "total", "#e": "expires"},
            "ExpressionAttributeValues": {":amount": Decimal(str(round(amount, 6))),
                                          ":expires": int(time.time()) + KEEP_SECONDS},
        }
        if limit is not None:
            request["ConditionExpression"] = "attribute_not_exists(#t) OR #t <= :room"
            request["ExpressionAttributeValues"][":room"] = Decimal(str(round(limit - amount, 6)))
        try:
            self._table.update_item(**request)
        except self._refused:
            return False
        return True
