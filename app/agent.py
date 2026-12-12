"""POC phase -> production agent: a ReAct agent (LangGraph prebuilt) whose tools go through the adapter.
Guardrails: the customer can only touch their own orders (customer_id comes from the session, never
from the model), and write actions require an explicit confirmation flag set by the UI."""
from __future__ import annotations

from langchain_core.tools import tool
from langgraph.prebuilt import create_react_agent

from .adapter import LegacyError, LegacyOMSAdapter

SYSTEM = """You are the customer support assistant for ShopKart. Be brief and friendly.
Use tools to look up real order data; never invent order details. Before cancelling an order or
creating a return, summarise what will happen and ask the customer to confirm. Only call
cancel_order or create_return after the customer has said yes."""


def make_tools(adapter: LegacyOMSAdapter, customer_id: str, confirmed: bool):
    def own(order_id: str):
        o = adapter.get_order(order_id)
        if o.customer_id != customer_id:
            raise LegacyError("That order isn't on your account")
        return o

    @tool
    def list_my_orders() -> str:
        """List the signed-in customer's orders with status and amount."""
        return "\n".join(f"{o.order_id}: {o.item} | {o.status} | INR {o.amount_inr:.2f} | ordered {o.ordered_on}"
                         for o in adapter.customer_orders(customer_id)) or "No orders"

    @tool
    def get_order(order_id: str) -> str:
        """Get details of one order by its id, e.g. O1001."""
        try:
            return own(order_id).model_dump_json()
        except LegacyError as e:
            return f"Error: {e}"

    @tool
    def cancel_order(order_id: str) -> str:
        """Cancel an order that has not shipped yet. Only after the customer confirmed."""
        if not confirmed:
            return "Not executed: ask the customer to confirm first."
        try:
            own(order_id)
            return adapter.cancel_order(order_id)
        except LegacyError as e:
            return f"Error: {e}"

    @tool
    def create_return(order_id: str, reason: str) -> str:
        """Create a return for a delivered order within the return window. Only after confirmation."""
        if not confirmed:
            return "Not executed: ask the customer to confirm first."
        try:
            own(order_id)
            return adapter.create_return(order_id, reason)
        except LegacyError as e:
            return f"Error: {e}"

    return [list_my_orders, get_order, cancel_order, create_return]


def build_agent(llm, adapter: LegacyOMSAdapter, customer_id: str, confirmed: bool = False):
    return create_react_agent(llm, make_tools(adapter, customer_id, confirmed), prompt=SYSTEM)
