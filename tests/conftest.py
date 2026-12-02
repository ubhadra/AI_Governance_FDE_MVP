from __future__ import annotations

from pathlib import Path

import pytest
from langchain_core.messages import AIMessage

from ai_governance.platform import GovernancePlatform
from tests.helpers import ScriptedChat, tool_call


@pytest.fixture
def platform(tmp_path: Path) -> GovernancePlatform:
    from ai_governance.config import Settings

    settings = Settings(DATA_DIR=tmp_path / "data", LLM_PROVIDER="none")
    return GovernancePlatform(settings=settings, chat=None)


@pytest.fixture
def agent_platform(tmp_path: Path) -> GovernancePlatform:
    from ai_governance.config import Settings

    settings = Settings(DATA_DIR=tmp_path / "agent", LLM_PROVIDER="none", MAX_AGENT_STEPS=4)
    chat = ScriptedChat(
        responses=[
            tool_call("lookup_order", {"order_id": "ORD-5001"}),
            AIMessage(content="Order ORD-5001 is delivered."),
        ]
    )
    return GovernancePlatform(settings=settings, chat=chat)
