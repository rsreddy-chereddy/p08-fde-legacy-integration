"""Simulated LEGACY order system (think 2012-era monolith). It is deliberately awkward:
- status codes are 3-letter codes (NEW, PAD, SHP, DLV, CNL)
- dates are dd/mm/yyyy strings, amounts are paise integers
- errors come back as HTTP 200 with {"ERR": "..."}
- it needs a static X-LEGACY-KEY header
The integration phase wraps it with an adapter instead of changing it."""
from __future__ import annotations

import os
import sqlite3
from contextlib import closing

from fastapi import FastAPI, Header

DB = os.getenv("LEGACY_DB", "/tmp/legacy.db")
app = FastAPI(title="LegacyOMS")


def init_db():
    with closing(sqlite3.connect(DB)) as c:
        c.executescript("""
        CREATE TABLE IF NOT EXISTS ORD_MSTR (ORD_NO TEXT PRIMARY KEY, CUST_NO TEXT, ORD_DT TEXT, STS_CD TEXT,
                                             AMT_PAISE INTEGER, ITEM_DESC TEXT, DLV_DT TEXT);
        CREATE TABLE IF NOT EXISTS RTN_REQ (RTN_NO INTEGER PRIMARY KEY AUTOINCREMENT, ORD_NO TEXT, RSN TEXT);
        INSERT OR IGNORE INTO ORD_MSTR VALUES
          ('O1001','C77','02/11/2026','SHP',249900,'Running shoes size 9',NULL),
          ('O1002','C77','15/11/2026','PAD',129900,'Cotton kurta M',NULL),
          ('O1003','C78','05/11/2026','DLV',899900,'Bluetooth headphones','10/11/2026'),
          ('O1004','C77','01/09/2026','DLV',59900,'Phone case','05/09/2026');
        """)
        c.commit()


init_db()


def _auth(key: str | None) -> dict | None:
    return None if key == os.getenv("LEGACY_KEY", "legacy-secret") else {"ERR": "AUTH FAIL"}


def _row(r) -> dict:
    cols = ["ORD_NO", "CUST_NO", "ORD_DT", "STS_CD", "AMT_PAISE", "ITEM_DESC", "DLV_DT"]
    return dict(zip(cols, r))


@app.get("/oms/ordInq")
def order_inquiry(ordNo: str, x_legacy_key: str | None = Header(default=None)):
    if err := _auth(x_legacy_key):
        return err
    with closing(sqlite3.connect(DB)) as c:
        r = c.execute("SELECT * FROM ORD_MSTR WHERE ORD_NO=?", (ordNo,)).fetchone()
    return _row(r) if r else {"ERR": "ORD NOT FND"}


@app.get("/oms/custOrdLst")
def customer_orders(custNo: str, x_legacy_key: str | None = Header(default=None)):
    if err := _auth(x_legacy_key):
        return err
    with closing(sqlite3.connect(DB)) as c:
        rows = c.execute("SELECT * FROM ORD_MSTR WHERE CUST_NO=?", (custNo,)).fetchall()
    return {"ORD_LST": [_row(r) for r in rows]}


@app.post("/oms/ordCnl")
def cancel(ordNo: str, x_legacy_key: str | None = Header(default=None)):
    if err := _auth(x_legacy_key):
        return err
    with closing(sqlite3.connect(DB)) as c:
        r = c.execute("SELECT STS_CD FROM ORD_MSTR WHERE ORD_NO=?", (ordNo,)).fetchone()
        if not r:
            return {"ERR": "ORD NOT FND"}
        if r[0] not in ("NEW", "PAD"):
            return {"ERR": f"CNL NOT ALLWD STS={r[0]}"}
        c.execute("UPDATE ORD_MSTR SET STS_CD='CNL' WHERE ORD_NO=?", (ordNo,))
        c.commit()
    return {"RSLT": "OK"}


@app.post("/oms/rtnCrt")
def create_return(ordNo: str, rsn: str, x_legacy_key: str | None = Header(default=None)):
    if err := _auth(x_legacy_key):
        return err
    with closing(sqlite3.connect(DB)) as c:
        r = c.execute("SELECT STS_CD FROM ORD_MSTR WHERE ORD_NO=?", (ordNo,)).fetchone()
        if not r or r[0] != "DLV":
            return {"ERR": "RTN NOT ALLWD"}
        cur = c.execute("INSERT INTO RTN_REQ (ORD_NO, RSN) VALUES (?,?)", (ordNo, rsn))
        c.commit()
    return {"RSLT": "OK", "RTN_NO": cur.lastrowid}
