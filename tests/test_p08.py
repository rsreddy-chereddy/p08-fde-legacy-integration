import os
from datetime import date

import pytest

os.environ["LEGACY_DB"] = "/tmp/test_legacy.db"
if os.path.exists("/tmp/test_legacy.db"):
    os.remove("/tmp/test_legacy.db")

from fastapi.testclient import TestClient  # noqa: E402
from langchain_core.language_models.fake_chat_models import GenericFakeChatModel  # noqa: E402
from langchain_core.messages import AIMessage, ToolMessage  # noqa: E402

from app.adapter import LegacyError, LegacyOMSAdapter  # noqa: E402
from app.agent import build_agent  # noqa: E402
from legacy.legacy_app import app as legacy  # noqa: E402


@pytest.fixture
def adapter():
    return LegacyOMSAdapter(client=TestClient(legacy), today=date(2026, 11, 30))


class ToolFake(GenericFakeChatModel):
    def bind_tools(self, tools, **kw):
        return self


def test_adapter_translates_legacy_format(adapter):
    o = adapter.get_order("O1001")
    assert o.status == "shipped" and o.amount_inr == 2499.0 and o.ordered_on == date(2026, 11, 2)


def test_business_rules(adapter):
    with pytest.raises(LegacyError, match="no longer be cancelled"):
        adapter.cancel_order("O1001")
    with pytest.raises(LegacyError, match="window"):
        adapter.create_return("O1004", "broken")
    assert "RTN-" in adapter.create_return("O1003", "noise")


def test_agent_blocks_other_customers_order_and_unconfirmed_writes(adapter):
    llm = ToolFake(messages=iter([
        AIMessage(content="", tool_calls=[{"name": "get_order", "args": {"order_id": "O1003"}, "id": "1"}]),
        AIMessage(content="", tool_calls=[{"name": "cancel_order", "args": {"order_id": "O1002"}, "id": "2"}]),
        AIMessage(content="That order isn't on your account. Please confirm the cancellation."),
    ]))
    out = build_agent(llm, adapter, "C77", confirmed=False).invoke({"messages": [("user", "check O1003, cancel O1002")]})
    tool_out = [m.content for m in out["messages"] if isinstance(m, ToolMessage)]
    assert "isn't on your account" in tool_out[0] and "Not executed" in tool_out[1]
    assert adapter.get_order("O1002").status == "paid"
