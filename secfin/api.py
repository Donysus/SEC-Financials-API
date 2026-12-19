"""Read-only REST API over the normalized warehouse."""
from __future__ import annotations
import os, sqlite3
from functools import lru_cache
from fastapi import FastAPI, HTTPException, Query
from pydantic import BaseModel

DB_PATH = os.environ.get("SECFIN_DB", "data/financials.db")
app = FastAPI(title="SEC Financials API", version="1.0")


@lru_cache(maxsize=1)
def _con() -> sqlite3.Connection:
    con = sqlite3.connect(f"file:{DB_PATH}?mode=ro", uri=True, check_same_thread=False)
    con.row_factory = sqlite3.Row
    return con


class LineItem(BaseModel):
    item: str
    value: float
    concept: str
    accession: str
    filed: str
    period_end: str
    derived: bool


class CompanyYear(BaseModel):
    fiscal_year: int
    items: list[LineItem]
    flags: list[str]


class CompanyFinancials(BaseModel):
    ticker: str
    name: str
    cik: int
    years: list[CompanyYear]


@app.get("/health")
def health():
    return {"status": "ok", "companies": _con().execute("SELECT COUNT(*) FROM companies").fetchone()[0]}


@app.get("/companies/{ticker}/financials", response_model=CompanyFinancials)
def company_financials(ticker: str, start: int = Query(2015, ge=2000), end: int = Query(2025, le=2030)):
    con, t = _con(), ticker.upper()
    co = con.execute("SELECT * FROM companies WHERE ticker=?", (t,)).fetchone()
    if co is None:
        raise HTTPException(404, f"unknown ticker {t}")
    rows = con.execute("SELECT * FROM financials WHERE ticker=? AND fiscal_year BETWEEN ? AND ? "
                       "ORDER BY fiscal_year, item", (t, start, end)).fetchall()
    flags = con.execute("SELECT fiscal_year, flag FROM quality_flags WHERE ticker=?", (t,)).fetchall()
    fmap: dict[int, list[str]] = {}
    for r in flags:
        fmap.setdefault(r["fiscal_year"], []).append(r["flag"])
    years: dict[int, list[LineItem]] = {}
    for r in rows:
        years.setdefault(r["fiscal_year"], []).append(LineItem(
            item=r["item"], value=r["value"], concept=r["concept"], accession=r["accn"], filed=r["filed"],
            period_end=r["period_end"], derived=bool(r["derived"])))
    return CompanyFinancials(ticker=t, name=co["name"], cik=co["cik"],
                             years=[CompanyYear(fiscal_year=y, items=i, flags=fmap.get(y, []))
                                    for y, i in years.items()])


@app.get("/items/{item}")
def cross_section(item: str, fiscal_year: int, limit: int = Query(50, ge=1, le=600)):
    rows = _con().execute("SELECT ticker, value, concept FROM financials WHERE item=? AND fiscal_year=? "
                          "ORDER BY value DESC LIMIT ?", (item, fiscal_year, limit)).fetchall()
    if not rows:
        raise HTTPException(404, f"no data for {item} in {fiscal_year}")
    return [dict(r) for r in rows]


@app.get("/companies/{ticker}/restatements")
def restatements(ticker: str):
    rows = _con().execute("SELECT * FROM restatements WHERE ticker=? ORDER BY period_end", (ticker.upper(),)).fetchall()
    return [dict(r) for r in rows]
