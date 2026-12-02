from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from .store import Store


class ModelRegistry:
    def __init__(self, store: Store):
        self.store = store

    def list(self) -> list[dict[str, Any]]:
        return self.store.query("SELECT * FROM model_registry ORDER BY name, registered_at DESC")

    def get(self, name: str, version: str | None = None) -> dict[str, Any] | None:
        if version:
            return self.store.one("SELECT * FROM model_registry WHERE name = ? AND version = ?", (name, version))
        return self.store.one(
            "SELECT * FROM model_registry WHERE name = ? AND stage = 'production' ORDER BY registered_at DESC LIMIT 1",
            (name,),
        )

    def promote(self, name: str, version: str, stage: str, actor: str) -> dict[str, Any]:
        if stage not in {"staging", "production", "archived"}:
            raise ValueError(f"Unknown stage '{stage}'")
        row = self.get(name, version)
        if row is None:
            raise KeyError(f"Model {name}@{version} not found")
        if stage == "production":
            # Only one production version per name.
            self.store.execute(
                "UPDATE model_registry SET stage = 'archived' WHERE name = ? AND stage = 'production' AND version != ?",
                (name, version),
            )
        self.store.execute(
            "UPDATE model_registry SET stage = ? WHERE name = ? AND version = ?",
            (stage, name, version),
        )
        updated = self.get(name, version)
        assert updated is not None
        updated = dict(updated)
        updated["promoted_by"] = actor
        updated["promoted_at"] = datetime.now(UTC).strftime("%Y-%m-%d %H:%M:%S")
        return updated
