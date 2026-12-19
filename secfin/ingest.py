"""Fetch SEC XBRL company facts and keep only the facts the canonical schema can use.

Polite client: identifies itself with a User-Agent, stays under SEC's 10 requests per second,
retries 429 and 5xx responses with exponential backoff, and caches reduced output so reruns are free.
"""
from __future__ import annotations
import json, os, time, gzip, sys
from pathlib import Path
import httpx
from .schema import CANDIDATE_CONCEPTS

BASE = "https://data.sec.gov/api/xbrl/companyfacts/CIK{cik:010d}.json"
MIN_INTERVAL = 0.125           # 8 requests per second, under the SEC limit of 10


class RateLimitedClient:
    def __init__(self, user_agent: str, min_interval: float = MIN_INTERVAL, retries: int = 5):
        self.client = httpx.Client(headers={"User-Agent": user_agent, "Accept-Encoding": "gzip"}, timeout=60)
        self.min_interval, self.retries, self._last = min_interval, retries, 0.0
        self.stats = {"requests": 0, "retries": 0, "failures": 0}

    def get_json(self, url: str):
        for attempt in range(self.retries):
            wait = self.min_interval - (time.monotonic() - self._last)
            if wait > 0:
                time.sleep(wait)
            self._last = time.monotonic()
            self.stats["requests"] += 1
            try:
                r = self.client.get(url)
            except httpx.TransportError:
                r = None
            if r is not None and r.status_code == 200:
                return r.json()
            if r is not None and r.status_code == 404:
                return None
            self.stats["retries"] += 1
            time.sleep(min(2 ** attempt, 30))
        self.stats["failures"] += 1
        return None


def reduce_facts(raw: dict) -> list[dict]:
    """Flatten company facts to rows for candidate concepts in USD or shares, annual filings only."""
    rows = []
    for taxonomy in ("us-gaap", "dei"):
        for concept, body in raw.get("facts", {}).get(taxonomy, {}).items():
            if concept not in CANDIDATE_CONCEPTS:
                continue
            for unit, facts in body.get("units", {}).items():
                if unit not in ("USD", "shares"):
                    continue
                for f in facts:
                    if not str(f.get("form", "")).startswith("10-K"):
                        continue
                    rows.append({"concept": concept, "unit": unit, "val": f["val"], "start": f.get("start"),
                                 "end": f["end"], "fy": f.get("fy"), "fp": f.get("fp"), "form": f["form"],
                                 "filed": f["filed"], "accn": f["accn"]})
    return rows


def ingest(ciks: dict[str, int], out_dir: Path, user_agent: str) -> dict:
    out_dir.mkdir(parents=True, exist_ok=True)
    client = RateLimitedClient(user_agent)
    report = {"companies": 0, "cached": 0, "missing": [], "rows": 0}
    for ticker, cik in ciks.items():
        path = out_dir / f"{ticker}.json.gz"
        if path.exists():
            report["cached"] += 1
            report["companies"] += 1
            continue
        raw = client.get_json(BASE.format(cik=cik))
        if raw is None:
            report["missing"].append(ticker)
            continue
        rows = reduce_facts(raw)
        with gzip.open(path, "wt") as fh:
            json.dump({"ticker": ticker, "cik": cik, "name": raw.get("entityName"), "rows": rows}, fh)
        report["companies"] += 1
        report["rows"] += len(rows)
    report.update(client.stats)
    return report


if __name__ == "__main__":
    import csv
    ua = os.environ.get("SEC_USER_AGENT")
    if not ua:
        sys.exit("Set SEC_USER_AGENT to 'your-name your-contact' as SEC requires")
    with open(sys.argv[1]) as fh:
        ciks = {r["Symbol"]: int(r["CIK"]) for r in csv.DictReader(fh)}
    print(json.dumps(ingest(ciks, Path(sys.argv[2]), ua), indent=1))
