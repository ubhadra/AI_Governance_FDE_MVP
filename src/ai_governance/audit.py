from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any

from .store import Store


def _now() -> str:
    return datetime.now(UTC).strftime("%Y-%m-%d %H:%M:%S")


def _hash(prev: str, event: str, actor: str, payload: str, ts: str) -> str:
    material = f"{prev}|{ts}|{event}|{actor}|{payload}".encode()
    return hashlib.sha256(material).hexdigest()


@dataclass(frozen=True)
class ChainStatus:
    valid: bool
    entries: int
    first_invalid_seq: int | None


class AuditLog:
    def __init__(self, store: Store):
        self.store = store

    def append(self, event: str, actor: str, payload: dict[str, Any] | None = None) -> dict[str, Any]:
        payload = payload or {}
        body = json.dumps(payload, sort_keys=True, default=str)
        prev = self.store.one("SELECT entry_hash FROM audit_log ORDER BY seq DESC LIMIT 1")
        prev_hash = prev["entry_hash"] if prev else "0" * 64
        ts = _now()
        entry_hash = _hash(prev_hash, event, actor, body, ts)
        self.store.execute(
            "INSERT INTO audit_log(ts, event, actor, payload_json, prev_hash, entry_hash) VALUES (?, ?, ?, ?, ?, ?)",
            (ts, event, actor, body, prev_hash, entry_hash),
        )
        row = self.store.one("SELECT * FROM audit_log ORDER BY seq DESC LIMIT 1")
        assert row is not None
        return dict(row)

    def entries(self, limit: int = 100) -> list[dict[str, Any]]:
        return self.store.query("SELECT * FROM audit_log ORDER BY seq DESC LIMIT ?", (limit,))

    def verify(self) -> ChainStatus:
        rows = self.store.query("SELECT * FROM audit_log ORDER BY seq ASC")
        prev = "0" * 64
        for row in rows:
            expected = _hash(prev, row["event"], row["actor"], row["payload_json"], row["ts"])
            if row["prev_hash"] != prev or row["entry_hash"] != expected:
                return ChainStatus(False, len(rows), int(row["seq"]))
            prev = row["entry_hash"]
        return ChainStatus(True, len(rows), None)
