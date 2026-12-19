"""Turn raw XBRL fact rows into one value per company, fiscal year and canonical line item.

Rules (each one is covered by a test):
1. Flow items need a duration of 350 to 380 days; instant items have no start date.
2. Fiscal year follows the Compustat convention: the calendar year of the period end, minus one
   when the period ends in January to May (so a January 2025 year end is fiscal 2024).
3. The same period is re-reported in every later 10-K. The value from the latest filing wins,
   and a differing earlier value is logged as a restatement.
4. Concepts are tried in priority order per line item; the chosen concept is stored as provenance.
5. Total liabilities missing from the filing is derived as liabilities-and-equity minus equity,
   and marked as derived.
"""
from __future__ import annotations
from collections import defaultdict
from datetime import date
from .schema import LINE_ITEMS, FLOW


def fiscal_year(end: str) -> int:
    d = date.fromisoformat(end)
    return d.year - 1 if d.month <= 5 else d.year


def _days(start: str, end: str) -> int:
    return (date.fromisoformat(end) - date.fromisoformat(start)).days


def latest_by_period(rows: list[dict], kind: str):
    """Keep one fact per period (latest filing) and report restatements."""
    by_period: dict[tuple, list[dict]] = defaultdict(list)
    for r in rows:
        if kind == FLOW:
            if not r.get("start") or not 350 <= _days(r["start"], r["end"]) <= 380:
                continue
            key = (r["start"], r["end"])
        else:
            if r.get("start"):
                continue
            key = (r["end"],)
        by_period[key].append(r)
    chosen, restatements = {}, []
    for key, facts in by_period.items():
        facts.sort(key=lambda f: (f["filed"], f["accn"]))
        last = facts[-1]
        prior = [f for f in facts[:-1] if f["val"] != last["val"]]
        if prior:
            restatements.append({"period_end": key[-1], "old": prior[-1]["val"], "new": last["val"],
                                 "old_filed": prior[-1]["filed"], "new_filed": last["filed"]})
        chosen[key] = last
    return chosen, restatements


def normalize_company(rows: list[dict]):
    by_concept: dict[str, list[dict]] = defaultdict(list)
    for r in rows:
        by_concept[r["concept"]].append(r)
    values: dict[tuple[int, str], dict] = {}
    restated: list[dict] = []
    for item, spec in LINE_ITEMS.items():
        for concept in spec["concepts"]:
            if concept not in by_concept:
                continue
            chosen, rs = latest_by_period(by_concept[concept], spec["kind"])
            for r in rs:
                restated.append({"item": item, "concept": concept, **r})
            per_fy: dict[int, dict] = {}
            for fact in chosen.values():
                fy = fiscal_year(fact["end"])
                if fy not in per_fy or fact["end"] > per_fy[fy]["end"]:   # 52 and 53 week years
                    per_fy[fy] = fact
            for fy, fact in per_fy.items():
                if (fy, item) not in values:                               # priority order wins
                    values[(fy, item)] = {"value": float(fact["val"]), "concept": concept,
                                          "accn": fact["accn"], "filed": fact["filed"],
                                          "period_end": fact["end"], "derived": False}
    for fy in {fy for fy, _ in values}:
        if (fy, "total_liabilities") not in values and (fy, "liabilities_and_equity") in values \
                and (fy, "total_equity") in values:
            le, eq = values[(fy, "liabilities_and_equity")], values[(fy, "total_equity")]
            tmp = values.get((fy, "temporary_equity"), {"value": 0.0})["value"]
            values[(fy, "total_liabilities")] = {"value": le["value"] - eq["value"] - tmp,
                                                 "concept": "derived:LiabilitiesAndStockholdersEquity-Equity",
                                                 "accn": le["accn"], "filed": le["filed"],
                                                 "period_end": le["period_end"], "derived": True}
        if (fy, "operating_cash_flow") in values and (fy, "capex") in values:
            o, c = values[(fy, "operating_cash_flow")], values[(fy, "capex")]
            values[(fy, "free_cash_flow")] = {"value": o["value"] - c["value"], "concept": "derived:OCF-capex",
                                              "accn": o["accn"], "filed": o["filed"],
                                              "period_end": o["period_end"], "derived": True}
    return values, restated
