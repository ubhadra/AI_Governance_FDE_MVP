from __future__ import annotations

from dataclasses import dataclass
from importlib import resources
from pathlib import Path
from typing import Any

import yaml

from ..store import Store


@dataclass(frozen=True)
class Decision:
    allow: bool
    path: str
    reason: str
    inputs: dict[str, Any]


class PolicyEngine:
    """In-process policy hub. Same engine is queried for identity, model, route, tool and data checks."""

    def __init__(self, store: Store, rules_path: Path | None = None):
        self.store = store
        if rules_path is None:
            rules_path = Path(str(resources.files("ai_governance.policy").joinpath("rules.yaml")))
        self.rules = yaml.safe_load(rules_path.read_text(encoding="utf-8"))

    def identity(self, subject: str) -> Decision:
        row = self.store.one("SELECT * FROM identities WHERE subject = ?", (subject,))
        path = "identity/active"
        if row is None:
            return Decision(False, path, f"Unknown identity '{subject}'.", {"subject": subject})
        if not row["active"]:
            reason = row["revoked_reason"] or "Identity revoked by kill switch."
            return Decision(False, path, reason, {"subject": subject, "role": row["role"]})
        return Decision(
            True, path, f"Identity {subject} ({row['role']}) is active.", {"subject": subject, "role": row["role"]}
        )

    def model_access(self, name: str, version: str | None = None) -> Decision:
        path = "model/stage"
        if version:
            row = self.store.one(
                "SELECT * FROM model_registry WHERE name = ? AND version = ?",
                (name, version),
            )
        else:
            row = self.store.one(
                "SELECT * FROM model_registry WHERE name = ? AND stage = 'production' "
                "ORDER BY registered_at DESC LIMIT 1",
                (name,),
            )
        if row is None:
            detail = (
                f"No registry entry for model '{name}' version '{version}'."
                if version
                else f"No production-stage model named '{name}' is registered."
            )
            return Decision(False, path, detail, {"name": name, "version": version})
        allowed = set(self.rules["allowed_model_stages"])
        if row["stage"] not in allowed:
            return Decision(
                False,
                path,
                f"Model {row['name']}@{row['version']} is stage '{row['stage']}', not an allowed production stage.",
                {"name": row["name"], "version": row["version"], "stage": row["stage"]},
            )
        return Decision(
            True,
            path,
            f"Model {row['name']}@{row['version']} is approved ({row['stage']}, risk={row['risk_tier']}).",
            {"name": row["name"], "version": row["version"], "stage": row["stage"], "risk_tier": row["risk_tier"]},
        )

    def route_access(self, role: str, route: str) -> Decision:
        path = f"route/{route}"
        allowed = self.rules["routes"].get(route, [])
        if role in allowed:
            return Decision(True, path, f"Role '{role}' may hand off to {route}.", {"role": role, "route": route})
        return Decision(
            False, path, f"Role '{role}' is not permitted to use route '{route}'.", {"role": role, "route": route}
        )

    def tool_access(self, role: str, tool: str) -> Decision:
        path = f"tool/{tool}"
        allowed = self.rules["tools"].get(tool, [])
        if role in allowed:
            return Decision(True, path, f"Role '{role}' may call tool '{tool}'.", {"role": role, "tool": tool})
        return Decision(
            False, path, f"Role '{role}' is not permitted to call tool '{tool}'.", {"role": role, "tool": tool}
        )

    def data_access(self, role: str, classification: str) -> Decision:
        path = f"data/{classification}"
        allowed = self.rules["data_clearance"].get(role, [])
        if classification in allowed:
            return Decision(
                True,
                path,
                f"Role '{role}' may see '{classification}' fields.",
                {"role": role, "classification": classification},
            )
        return Decision(
            False,
            path,
            f"Role '{role}' may not see clear-text '{classification}' fields.",
            {"role": role, "classification": classification},
        )

    def revoke(self, subject: str, reason: str, actor: str) -> Decision:
        row = self.store.one("SELECT * FROM identities WHERE subject = ?", (subject,))
        if row is None:
            return Decision(False, "identity/kill_switch", f"Unknown identity '{subject}'.", {"subject": subject})
        self.store.execute(
            "UPDATE identities SET active = 0, revoked_reason = ? WHERE subject = ?",
            (reason, subject),
        )
        return Decision(
            True,
            "identity/kill_switch",
            f"Revoked {subject}: {reason}",
            {"subject": subject, "actor": actor, "reason": reason},
        )

    def reinstate(self, subject: str, actor: str) -> Decision:
        row = self.store.one("SELECT * FROM identities WHERE subject = ?", (subject,))
        if row is None:
            return Decision(False, "identity/reinstate", f"Unknown identity '{subject}'.", {"subject": subject})
        self.store.execute(
            "UPDATE identities SET active = 1, revoked_reason = NULL WHERE subject = ?",
            (subject,),
        )
        return Decision(True, "identity/reinstate", f"Reinstated {subject}.", {"subject": subject, "actor": actor})
