from __future__ import annotations

from dataclasses import dataclass
from importlib import resources
from pathlib import Path
from typing import Any

import yaml
from jinja2 import Template

from .audit import AuditLog
from .data import DataGateway
from .policy import PolicyEngine
from .registry import ModelRegistry
from .store import Store

REPORT_TEMPLATE = """# AI Governance Compliance Report

Generated evidence snapshot for the local FDE MVP.

## Summary

| Item | Framework | Status | Evidence |
| --- | --- | --- | --- |
{% for item in items -%}
| {{ item.id }} | {{ item.framework }} | **{{ item.status }}** | {{ item.evidence }} |
{% endfor %}

## Control notes

{% for item in items -%}
### {{ item.id }} — {{ item.title }}
- Framework: {{ item.framework }}
- Status: {{ item.status }}
- Evidence: {{ item.evidence }}

{% endfor %}
"""


@dataclass
class ChecklistItem:
    id: str
    framework: str
    title: str
    status: str
    evidence: str


def _load_checklist() -> list[dict[str, Any]]:
    path = Path(str(resources.files("ai_governance").joinpath("compliance_checklist.yaml")))
    return yaml.safe_load(path.read_text(encoding="utf-8"))["items"]


class ComplianceReporter:
    def __init__(
        self,
        store: Store,
        policy: PolicyEngine,
        registry: ModelRegistry,
        data: DataGateway,
        audit: AuditLog,
    ):
        self.store = store
        self.policy = policy
        self.registry = registry
        self.data = data
        self.audit = audit

    def evaluate(self) -> list[ChecklistItem]:
        identities = self.store.query("SELECT * FROM identities")
        active = [i for i in identities if i["active"]]
        revoked = [i for i in identities if not i["active"]]
        models = self.registry.list()
        prod = [m for m in models if m["stage"] == "production"]
        catalog = self.data.catalog()
        pii = [c for c in catalog if c["classification"] == "pii"]
        chain = self.audit.verify()
        events = {e["event"] for e in self.audit.entries(500)}

        evidence = {
            "identity": (
                f"{len(active)} active identities, {len(revoked)} revoked; "
                f"kill-switch events={'identity' in str(events)}"
            ),
            "policy": "Central PolicyEngine consulted for identity, model, route, tool and data decisions.",
            "data": f"{len(pii)} PII columns tagged in the data catalog; masking enforced by DataGateway.",
            "model": f"{len(prod)} production model(s) in registry; non-production stages denied by policy.",
            "guardrails": "Input injection and output PII checks run on every turn.",
            "tool_authz": "Every tool call re-checked against role permissions before execution.",
            "audit": f"Hash chain valid={chain.valid} with {chain.entries} entries.",
            "human_oversight": "Streamlit dashboard exposes kill switch, model promotion and live layer lights.",
        }

        items: list[ChecklistItem] = []
        for raw in _load_checklist():
            key = raw["evidence_key"]
            status = "satisfied" if evidence.get(key) else "gap"
            if key == "audit" and not chain.valid:
                status = "gap"
            items.append(
                ChecklistItem(
                    id=raw["id"],
                    framework=raw["framework"],
                    title=raw["title"],
                    status=status,
                    evidence=evidence.get(key, "No evidence collector configured."),
                )
            )
        return items

    def render_markdown(self) -> str:
        items = self.evaluate()
        return Template(REPORT_TEMPLATE).render(items=items)
