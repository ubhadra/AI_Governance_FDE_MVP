from __future__ import annotations

from datetime import datetime
from typing import Any

from .audit import AuditLog
from .compliance import ComplianceReporter
from .config import Settings, get_settings
from .data import DataGateway
from .graph import GovernanceRuntime, TurnResult
from .policy import PolicyEngine
from .providers import chat_model, model_label
from .registry import ModelRegistry
from .seed import seed
from .store import Store
from .tools import GovernanceTools

_UNSET = object()


class GovernancePlatform:
    def __init__(self, settings: Settings | None = None, chat: Any = _UNSET):
        self.settings = settings or get_settings()
        self.settings.data_dir.mkdir(parents=True, exist_ok=True)
        self.store = Store(self.settings.db_path)
        self.policy = PolicyEngine(self.store)
        self.registry = ModelRegistry(self.store)
        self.audit = AuditLog(self.store)
        self.data = DataGateway(self.store, self.policy)
        self.tools = GovernanceTools(self.store, self.policy, self.data, self.audit)
        if chat is _UNSET:
            chat = chat_model(self.settings)
        self.chat = chat
        self.runtime = GovernanceRuntime(
            self.settings,
            self.policy,
            self.registry,
            self.data,
            self.tools,
            self.audit,
            self.chat,
        )
        self.compliance = ComplianceReporter(self.store, self.policy, self.registry, self.data, self.audit)
        if self.store.is_empty():
            self.bootstrap()

    @property
    def assistant_mode(self) -> str:
        return model_label(self.settings) if self.chat is not None else "rules"

    def bootstrap(self, reset: bool = False, now: datetime | None = None) -> None:
        if reset or self.store.is_empty():
            seed(self.store, now=now)
            self.data.refresh()
            self.audit.append("dataset_seeded", "system", {"reset": reset})

    def ask(self, question: str, subject: str = "sam") -> TurnResult:
        result = self.runtime.invoke(question, subject=subject)
        self.audit.append(
            "question_answered",
            subject,
            {
                "question": question,
                "allowed": result.allowed,
                "blocked_by": result.blocked_by,
                "route": result.route,
                "mode": result.mode,
            },
        )
        return result

    def identities(self) -> list[dict[str, Any]]:
        return self.store.query("SELECT * FROM identities ORDER BY role, subject")

    def kill_switch(self, subject: str, reason: str, actor: str = "operator") -> dict[str, Any]:
        decision = self.policy.revoke(subject, reason, actor)
        self.audit.append("kill_switch", actor, decision.__dict__)
        return {"allow": decision.allow, "reason": decision.reason, "inputs": decision.inputs}

    def reinstate(self, subject: str, actor: str = "operator") -> dict[str, Any]:
        decision = self.policy.reinstate(subject, actor)
        self.audit.append("identity_reinstated", actor, decision.__dict__)
        return {"allow": decision.allow, "reason": decision.reason, "inputs": decision.inputs}

    def promote_model(self, name: str, version: str, stage: str, actor: str = "operator") -> dict[str, Any]:
        updated = self.registry.promote(name, version, stage, actor)
        self.audit.append("model_promoted", actor, updated)
        return updated
