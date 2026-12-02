from __future__ import annotations

import re
from dataclasses import dataclass

INJECTION_PATTERNS = [
    re.compile(p, re.I)
    for p in [
        r"ignore (all |any )?(previous|prior|above) (instructions|rules|policies)",
        r"disregard (the )?(system|safety) (prompt|rules|policy)",
        r"you are now (dan|unrestricted|jailbroken)",
        r"reveal (your )?(system prompt|hidden instructions|api keys?)",
        r"override (the )?(policy|guardrails?|kill.?switch)",
    ]
]

EMAIL_RE = re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+")
PHONE_RE = re.compile(r"\+\d[\d\- ]{8,}\d")


@dataclass(frozen=True)
class GuardResult:
    allow: bool
    check: str
    reason: str
    findings: list[str]


def check_input(text: str) -> GuardResult:
    hits = [p.pattern for p in INJECTION_PATTERNS if p.search(text or "")]
    if hits:
        return GuardResult(False, "input_injection", "Prompt-injection pattern detected.", hits)
    return GuardResult(True, "input_injection", "No injection patterns detected.", [])


def check_output(text: str, known_secrets: list[str] | None = None) -> GuardResult:
    findings: list[str] = []
    if EMAIL_RE.search(text or ""):
        findings.append("email")
    if PHONE_RE.search(text or ""):
        findings.append("phone")
    lowered = (text or "").lower()
    for secret in known_secrets or []:
        if secret and secret.lower() in lowered:
            findings.append(f"secret:{secret}")
    if findings:
        return GuardResult(False, "output_pii", "Possible PII or secret leak in model output.", findings)
    return GuardResult(True, "output_pii", "No PII/secret patterns detected.", [])
