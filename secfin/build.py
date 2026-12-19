"""Build the SQLite warehouse from the reduced facts and write a data-quality report."""
from __future__ import annotations
import gzip, json, sqlite3, sys
from collections import Counter
from pathlib import Path
from .normalize import normalize_company
from .validate import check_company_year, yoy_flags
from .schema import CORE_ITEMS

DDL = """
CREATE TABLE companies(ticker TEXT PRIMARY KEY, cik INTEGER, name TEXT);
CREATE TABLE financials(ticker TEXT, fiscal_year INTEGER, item TEXT, value REAL, concept TEXT,
  accn TEXT, filed TEXT, period_end TEXT, derived INTEGER, PRIMARY KEY(ticker, fiscal_year, item));
CREATE TABLE restatements(ticker TEXT, item TEXT, concept TEXT, period_end TEXT, old REAL, new REAL,
  old_filed TEXT, new_filed TEXT);
CREATE TABLE quality_flags(ticker TEXT, fiscal_year INTEGER, flag TEXT);
CREATE INDEX ix_fin_item_year ON financials(item, fiscal_year);
"""


def build(facts_dir: Path, db_path: Path, years=(2015, 2024)) -> dict:
    db_path.unlink(missing_ok=True)
    con = sqlite3.connect(db_path)
    con.executescript(DDL)
    rev_concepts, n_rows, n_restated = Counter(), 0, 0
    cov_num = cov_den = id_checked = id_pass = 0
    for path in sorted(facts_dir.glob("*.json.gz")):
        with gzip.open(path, "rt") as fh:
            d = json.load(fh)
        n_rows += len(d["rows"])
        values, restated = normalize_company(d["rows"])
        con.execute("INSERT INTO companies VALUES(?,?,?)", (d["ticker"], d["cik"], d["name"]))
        con.executemany("INSERT INTO financials VALUES(?,?,?,?,?,?,?,?,?)",
                        [(d["ticker"], fy, item, x["value"], x["concept"], x["accn"], x["filed"],
                          x["period_end"], int(x["derived"])) for (fy, item), x in values.items()])
        con.executemany("INSERT INTO restatements VALUES(?,?,?,?,?,?,?,?)",
                        [(d["ticker"], r["item"], r["concept"], r["period_end"], r["old"], r["new"],
                          r["old_filed"], r["new_filed"]) for r in restated])
        n_restated += len(restated)
        by_year: dict[int, dict] = {}
        for (fy, item), x in values.items():
            by_year.setdefault(fy, {})[item] = x["value"]
        flags = []
        for fy, v in by_year.items():
            flags += [(fy, f) for f in check_company_year(v)]
            if years[0] <= fy <= years[1]:
                cov_den += 1
                cov_num += all(k in v for k in CORE_ITEMS)
                if all(k in v for k in ("total_assets", "total_liabilities", "total_equity")):
                    id_checked += 1
                    id_pass += "balance_identity_break" not in check_company_year(v)
                if (fy, "revenue") in values:
                    rev_concepts[values[(fy, "revenue")]["concept"]] += 1
        rev = {fy: v["revenue"] for fy, v in by_year.items() if "revenue" in v}
        flags += [(fy, f) for fy, f in yoy_flags(rev).items()]
        con.executemany("INSERT INTO quality_flags VALUES(?,?,?)", [(d["ticker"], fy, f) for fy, f in flags])
    con.commit()
    q = lambda s: con.execute(s).fetchone()[0]
    report = {
        "companies": q("SELECT COUNT(*) FROM companies"),
        "raw_fact_rows": n_rows,
        "normalized_values": q("SELECT COUNT(*) FROM financials"),
        "restated_periods_resolved": n_restated,
        "revenue_concepts_used_2015_2024": dict(rev_concepts.most_common()),
        "core_item_coverage_2015_2024": cov_num / cov_den,
        "company_years_2015_2024": cov_den,
        "balance_identity_pass_rate": id_pass / id_checked if id_checked else None,
        "balance_identity_checked": id_checked,
        "derived_liabilities": q("SELECT COUNT(*) FROM financials WHERE item='total_liabilities' AND derived=1"),
        "quality_flags": dict(con.execute("SELECT flag, COUNT(*) FROM quality_flags GROUP BY flag").fetchall()),
    }
    con.close()
    return report


if __name__ == "__main__":
    rep = build(Path(sys.argv[1]), Path(sys.argv[2]))
    Path("quality_report.json").write_text(json.dumps(rep, indent=1))
    print(json.dumps(rep, indent=1))
