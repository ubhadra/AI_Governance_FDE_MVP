from __future__ import annotations

from typing import Any

from .policy import PolicyEngine
from .store import Store


class DataGateway:
    """Applies catalog classifications so roles without PII clearance see masked values."""

    def __init__(self, store: Store, policy: PolicyEngine):
        self.store = store
        self.policy = policy
        self._classes = {
            (r["table_name"], r["column_name"]): r["classification"]
            for r in store.query("SELECT table_name, column_name, classification FROM data_catalog")
        }

    def refresh(self) -> None:
        self._classes = {
            (r["table_name"], r["column_name"]): r["classification"]
            for r in self.store.query("SELECT table_name, column_name, classification FROM data_catalog")
        }

    def mask_row(self, table: str, row: dict[str, Any], role: str) -> dict[str, Any]:
        out: dict[str, Any] = {}
        for key, value in row.items():
            classification = self._classes.get((table, key), "public")
            decision = self.policy.data_access(role, classification)
            if decision.allow:
                out[key] = value
            else:
                out[key] = "[REDACTED]"
        return out

    def catalog(self) -> list[dict[str, Any]]:
        return self.store.query("SELECT * FROM data_catalog ORDER BY table_name, column_name")

    def known_pii_values(self) -> list[str]:
        rows = self.store.query("SELECT email, phone, full_name FROM customers")
        values: list[str] = []
        for row in rows:
            for value in row.values():
                text = str(value or "").strip()
                if not text or text.upper() == "REDACTED" or "redacted@" in text.lower():
                    continue
                values.append(text)
        return values
