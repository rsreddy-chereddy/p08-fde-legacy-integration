"""Online evaluation (after go-live): LLM-as-judge over logged production turns + user ratings.
python -m eval.online_eval /tmp/turns.jsonl"""
import json
import statistics
import sys

from aicommon import get_chat_model
from aicommon.jsonutil import parse_json

JUDGE = """Rate this support reply. Return JSON {{"helpful": 1-5, "grounded_in_tools": true|false,
"policy_violation": true|false, "note": str}}.
Customer: {user}
Tools used: {tools}
Reply: {reply}"""


def main(path: str):
    recs = [json.loads(line) for line in open(path)]
    turns = [r for r in recs if "reply" in r]
    feedback = [r["feedback"] for r in recs if "feedback" in r]
    llm = get_chat_model()
    scores = [parse_json(llm.invoke(JUDGE.format(**t)), {"helpful": 3}) for t in turns[-200:]]
    report = {
        "turns": len(turns),
        "avg_judge_helpfulness": statistics.mean(s.get("helpful", 3) for s in scores) if scores else None,
        "ungrounded_rate": sum(not s.get("grounded_in_tools", True) for s in scores) / max(len(scores), 1),
        "policy_violations": sum(bool(s.get("policy_violation")) for s in scores),
        "avg_user_rating": statistics.mean(feedback) if feedback else None,
        "p95_latency_ms": sorted(t["latency_ms"] for t in turns)[int(0.95 * (len(turns) - 1))] if turns else None,
        "tool_usage": {n: sum(n in t["tools"] for t in turns) for n in
                       ["list_my_orders", "get_order", "cancel_order", "create_return"]},
    }
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "/tmp/turns.jsonl")
