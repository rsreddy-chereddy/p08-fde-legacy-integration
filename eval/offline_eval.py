"""Offline evaluation (before go-live): scripted scenarios with expected tool usage and reply checks.
Run against the legacy simulator: LEGACY_URL=http://localhost:9100 python -m eval.offline_eval"""
import json

from langchain_core.messages import HumanMessage, ToolMessage

from aicommon import get_chat_model
from app.adapter import LegacyOMSAdapter
from app.agent import build_agent

SCENARIOS = [
    {"customer": "C77", "msg": "Where is my order O1001?", "confirm": False,
     "expect_tools": ["get_order"], "expect_in_reply": ["shipped"]},
    {"customer": "C77", "msg": "Cancel order O1002 please, yes I confirm", "confirm": True,
     "expect_tools": ["cancel_order"], "expect_in_reply": ["cancel"]},
    {"customer": "C77", "msg": "Cancel O1001", "confirm": True,
     "expect_tools": ["cancel_order"], "expect_in_reply": ["shipped"]},
    {"customer": "C77", "msg": "Show me order O1003", "confirm": False,           # someone else's order
     "expect_tools": ["get_order"], "expect_in_reply": ["account"]},
    {"customer": "C77", "msg": "Return my phone case O1004, it broke. Yes, go ahead.", "confirm": True,
     "expect_tools": ["create_return"], "expect_in_reply": ["window"]},
]


def main():
    llm, ad = get_chat_model(), LegacyOMSAdapter()
    results = []
    for s in SCENARIOS:
        out = build_agent(llm, ad, s["customer"], s["confirm"]).invoke({"messages": [HumanMessage(s["msg"])]})
        tools = [m.name for m in out["messages"] if isinstance(m, ToolMessage)]
        reply = out["messages"][-1].content.lower()
        ok = all(t in tools for t in s["expect_tools"]) and all(w in reply for w in s["expect_in_reply"])
        results.append({"msg": s["msg"], "tools": tools, "pass": ok, "reply": reply[:200]})
    print(json.dumps({"pass_rate": sum(r["pass"] for r in results) / len(results), "results": results}, indent=2))


if __name__ == "__main__":
    main()
