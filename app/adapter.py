"""Integration phase: an anti-corruption layer over the legacy OMS.
Translates codes, dates, money and error conventions into a clean domain model, and adds retries,
timeouts and business rules (return window) that the legacy system doesn't enforce."""
from __future__ import annotations

import os
from datetime import date, datetime

import httpx
from pydantic import BaseModel

STATUS = {"NEW": "created", "PAD": "paid", "SHP": "shipped", "DLV": "delivered", "CNL": "cancelled"}
RETURN_WINDOW_DAYS = 30


class LegacyError(Exception):
    pass


class Order(BaseModel):
    order_id: str
    customer_id: str
    ordered_on: date
    status: str
    amount_inr: float
    item: str
    delivered_on: date | None = None


def _d(s: str | None) -> date | None:
    return datetime.strptime(s, "%d/%m/%Y").date() if s else None


def _to_order(r: dict) -> Order:
    return Order(order_id=r["ORD_NO"], customer_id=r["CUST_NO"], ordered_on=_d(r["ORD_DT"]),
                 status=STATUS.get(r["STS_CD"], "unknown"), amount_inr=r["AMT_PAISE"] / 100,
                 item=r["ITEM_DESC"], delivered_on=_d(r.get("DLV_DT")))


class LegacyOMSAdapter:
    def __init__(self, base_url: str | None = None, key: str | None = None, client: httpx.Client | None = None,
                 today: date | None = None):
        self.client = client or httpx.Client(base_url=base_url or os.getenv("LEGACY_URL", "http://localhost:9100"),
                                             timeout=10, transport=httpx.HTTPTransport(retries=2))
        self.headers = {"X-LEGACY-KEY": key or os.getenv("LEGACY_KEY", "legacy-secret")}
        self.today = today

    def _call(self, method: str, path: str, **params) -> dict:
        r = self.client.request(method, path, params=params, headers=self.headers)
        r.raise_for_status()
        body = r.json()
        if "ERR" in body:                          # legacy returns errors as 200 + ERR
            raise LegacyError(body["ERR"])
        return body

    def get_order(self, order_id: str) -> Order:
        return _to_order(self._call("GET", "/oms/ordInq", ordNo=order_id))

    def customer_orders(self, customer_id: str) -> list[Order]:
        return [_to_order(r) for r in self._call("GET", "/oms/custOrdLst", custNo=customer_id)["ORD_LST"]]

    def cancel_order(self, order_id: str) -> str:
        o = self.get_order(order_id)
        if o.status not in ("created", "paid"):
            raise LegacyError(f"Order {order_id} is {o.status} and can no longer be cancelled")
        self._call("POST", "/oms/ordCnl", ordNo=order_id)
        return f"Order {order_id} cancelled; refund of INR {o.amount_inr:.2f} will be initiated"

    def create_return(self, order_id: str, reason: str) -> str:
        o = self.get_order(order_id)
        today = self.today or date.today()
        if o.status != "delivered" or not o.delivered_on:
            raise LegacyError(f"Order {order_id} is {o.status}; only delivered orders can be returned")
        if (today - o.delivered_on).days > RETURN_WINDOW_DAYS:
            raise LegacyError(f"Return window of {RETURN_WINDOW_DAYS} days has passed for {order_id}")
        r = self._call("POST", "/oms/rtnCrt", ordNo=order_id, rsn=reason[:200])
        return f"Return RTN-{r['RTN_NO']} created for {order_id}"
