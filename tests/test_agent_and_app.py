from __future__ import annotations

from pathlib import Path

from langchain_core.messages import AIMessage
from streamlit.testing.v1 import AppTest

from ai_governance import __file__ as pkg_file
from tests.helpers import ScriptedChat, tool_call


def test_langgraph_agent_path(agent_platform):
    result = agent_platform.ask("Look up ORD-5001", subject="sam")
    assert result.allowed
    assert result.mode == "agent"
    assert any(t.get("tool") == "lookup_order" for t in result.trace)
    assert "ORD-5001" in result.answer or "delivered" in result.answer.lower()


def test_agent_tool_denial(tmp_path):
    from ai_governance.config import Settings
    from ai_governance.platform import GovernancePlatform

    chat = ScriptedChat(
        responses=[
            tool_call("issue_refund", {"order_id": "ORD-5001", "reason": "test"}),
            AIMessage(content="I tried to refund."),
        ]
    )
    settings = Settings(DATA_DIR=tmp_path / "deny", LLM_PROVIDER="none")
    platform = GovernancePlatform(settings=settings, chat=chat)
    # Support agent routed to order_agent for a non-refund question, but the scripted
    # model still tries issue_refund which is outside the order_agent tool set.
    result = platform.ask("What is the status of ORD-5001?", subject="sam")
    # Either blocked at tool_authz or answered with a denial in the tool message path.
    assert result.mode == "agent"
    denied = [t for t in result.trace if t.get("layer") == "tool_authz" and not t.get("allow")]
    assert denied or "Denied" in result.answer or "Unknown or route-denied" in str(result.trace)


def test_compliance_report(platform):
    report = platform.compliance.render_markdown()
    assert "NIST AI RMF" in report
    assert "satisfied" in report
    assert platform.audit.verify().valid


def test_streamlit_app_loads(tmp_path, monkeypatch):
    monkeypatch.setenv("DATA_DIR", str(tmp_path / "ui"))
    monkeypatch.setenv("LLM_PROVIDER", "none")
    app_path = Path(pkg_file).with_name("app.py")
    at = AppTest.from_file(str(app_path), default_timeout=30)
    at.run()
    assert not at.exception
    assert len(at.tabs) >= 5
