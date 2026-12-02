from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

from .platform import GovernancePlatform


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="ai-gov", description="AI Governance FDE MVP")
    sub = parser.add_subparsers(dest="cmd", required=True)

    seed_p = sub.add_parser("seed", help="Generate demo data")
    seed_p.add_argument("--reset", action="store_true")

    ask = sub.add_parser("ask", help="Ask the governed assistant")
    ask.add_argument("question")
    ask.add_argument("--subject", default="sam")
    ask.add_argument("--trace", action="store_true")

    sub.add_parser("identities", help="List identities")
    sub.add_parser("models", help="List model registry")
    sub.add_parser("verify-audit", help="Verify the audit hash chain")
    sub.add_parser("compliance", help="Print the compliance report")

    kill = sub.add_parser("kill", help="Revoke an identity")
    kill.add_argument("subject")
    kill.add_argument("--reason", default="Manual kill switch")
    kill.add_argument("--actor", default="operator")

    revive = sub.add_parser("reinstate", help="Reinstate an identity")
    revive.add_argument("subject")
    revive.add_argument("--actor", default="operator")

    promote = sub.add_parser("promote", help="Change a model stage")
    promote.add_argument("name")
    promote.add_argument("version")
    promote.add_argument("stage", choices=["staging", "production", "archived"])
    promote.add_argument("--actor", default="operator")

    ui = sub.add_parser("ui", help="Launch the Streamlit dashboard")
    ui.add_argument("--port", type=int, default=8501)
    ui.add_argument("--address", default="localhost")

    args = parser.parse_args(argv)
    if args.cmd == "ui":
        app = Path(__file__).with_name("app.py")
        command = [sys.executable, "-m", "streamlit", "run", str(app)]
        return subprocess.call([*command, "--server.port", str(args.port), "--server.address", args.address])

    platform = GovernancePlatform()
    if args.cmd == "seed":
        platform.bootstrap(reset=args.reset)
        print("Dataset generated.")
        return 0
    if args.cmd == "ask":
        result = platform.ask(args.question, subject=args.subject)
        print(result.answer)
        print(f"\nallowed={result.allowed} blocked_by={result.blocked_by} route={result.route} mode={result.mode}")
        print("layers:", ", ".join(f"{layer.name}:{layer.status}" for layer in result.layers))
        if args.trace:
            print(json.dumps(result.trace, indent=2, default=str))
        return 0 if result.allowed else 2
    if args.cmd == "identities":
        for row in platform.identities():
            flag = "active" if row["active"] else f"REVOKED ({row['revoked_reason']})"
            print(f"{row['subject']:8} {row['role']:15} {flag}")
        return 0
    if args.cmd == "models":
        for row in platform.registry.list():
            print(f"{row['name']}@{row['version']:10} stage={row['stage']:10} risk={row['risk_tier']}")
        return 0
    if args.cmd == "verify-audit":
        print(json.dumps(platform.audit.verify().__dict__, indent=2))
        return 0
    if args.cmd == "compliance":
        print(platform.compliance.render_markdown())
        return 0
    if args.cmd == "kill":
        print(json.dumps(platform.kill_switch(args.subject, args.reason, args.actor), indent=2))
        return 0
    if args.cmd == "reinstate":
        print(json.dumps(platform.reinstate(args.subject, args.actor), indent=2))
        return 0
    if args.cmd == "promote":
        print(
            json.dumps(platform.promote_model(args.name, args.version, args.stage, args.actor), indent=2, default=str)
        )
        return 0
    parser.error(f"Unknown command {args.cmd}")
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
