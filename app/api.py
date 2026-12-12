"""Support agent API.
POST /chat      {thread_id, message, confirm}  (X-Customer-Id from the auth layer in production)
POST /feedback  {thread_id, rating, comment}   -> online evaluation signal
Every turn is logged to TURN_LOG for online evaluation (eval/online_eval.py)."""
from __future__ import annotations

import json
import os
import time
from functools import lru_cache

from fastapi import FastAPI, Header
from langchain_core.messages import HumanMessage, ToolMessage
from pydantic import BaseModel, Field

from aicommon import Guardrails, get_chat_model

from .adapter import LegacyOMSAdapter
from .agent import build_agent

app = FastAPI(title="ShopKart Support Agent")
rails = Guardrails()
THREADS: dict[str, list] = {}           # use a LangGraph Postgres checkpointer in production
TURN_LOG = os.getenv("TURN_LOG", "/tmp/turns.jsonl")


class Chat(BaseModel):
    thread_id: str
    message: str = Field(min_length=1, max_length=2000)
    confirm: bool = False


class Feedback(BaseModel):
    thread_id: str
    rating: int = Field(ge=1, le=5)
    comment: str = ""


@lru_cache
def llm():
    return get_chat_model()


@lru_cache
def adapter():
    return LegacyOMSAdapter()


def _log(rec: dict):
    with open(TURN_LOG, "a") as f:
        f.write(json.dumps(rec, default=str) + "\n")


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/chat")
def chat(body: Chat, x_customer_id: str = Header(...)):
    g = rails.check_input(body.message)
    if not g.allowed:
        return {"reply": "Sorry, I can't help with that.", "tools_used": []}
    history = THREADS.setdefault(body.thread_id, [])
    agent = build_agent(llm(), adapter(), x_customer_id, confirmed=body.confirm)
    t0 = time.perf_counter()
    out = agent.invoke({"messages": history + [HumanMessage(g.text)]})
    msgs = out["messages"]
    THREADS[body.thread_id] = msgs[-20:]
    tools = [m.name for m in msgs[len(history):] if isinstance(m, ToolMessage)]
    reply = rails.check_output(msgs[-1].content).text
    _log({"ts": time.time(), "thread": body.thread_id, "customer": x_customer_id, "user": g.text,
          "reply": reply, "tools": tools, "latency_ms": int((time.perf_counter() - t0) * 1000)})
    return {"reply": reply, "tools_used": tools}


@app.post("/feedback")
def feedback(f: Feedback):
    _log({"ts": time.time(), "thread": f.thread_id, "feedback": f.rating, "comment": f.comment})
    return {"ok": True}
