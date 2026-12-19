# SEC Financials API

Turns raw SEC XBRL filings for all 503 S&P 500 companies into one clean, provenance-tracked table
of annual financials, checks it, and serves it over a REST API.

The problem is the kind a customer hands you on day one: the data is public and "structured",
but the same number is filed under different tags, re-filed every year, and sometimes wrong.

## What it handles
| Mess in the source | How it is resolved |
|---|---|
| Revenue alone appears under 11 different us-gaap tags, and companies switch tags over time (ASC 606) | Priority-ordered concept map per line item; the chosen tag is stored with every value |
| Each 10-K repeats prior years, sometimes with changed numbers | Latest filing wins; 11,804 restated periods are logged with old value, new value and both filing dates |
| Quarterly and annual facts mixed in one feed | Flow items must cover 350 to 380 days |
| Fiscal years ending in January to May | Compustat convention: a January 2025 year end is fiscal 2024 |
| Total liabilities not reported by about half of filers | Derived as liabilities-and-equity minus equity minus mezzanine equity, and marked as derived |
| Wrong or inconsistent filings | Flagged, never silently fixed: balance identity, sign checks, year-over-year jumps above 10x |

## Results (fiscal 2015 to 2024, 4,852 company-years)
* 353,063 annual-filing facts ingested in one pass, 503 requests, zero failures, under SEC's rate limit.
* 97.0% of company-years have all five core items (revenue, net income, assets, equity, operating cash flow).
* Balance identity (assets equal liabilities plus mezzanine equity plus equity, within 0.5%) holds for 97.1%
  of 4,736 checkable company-years. It was 91.7% before mezzanine equity was modelled: 89% of the breaks
  had assets above liabilities plus equity, which pointed to redeemable equity sitting between the two.
* API latency, single local client, 2,000 requests: p50 1.8 ms, p95 2.4 ms, p99 3.0 ms.

## API
| Endpoint | Returns |
|---|---|
| `GET /companies/{ticker}/financials?start=&end=` | Line items per fiscal year with tag, accession number, filing date and quality flags |
| `GET /items/{item}?fiscal_year=&limit=` | Cross-section of one line item, ranked |
| `GET /companies/{ticker}/restatements` | Every restated value with both filings |
| `GET /health` | Status and company count |

## Run
```
pip install -r requirements.txt
export SEC_USER_AGENT="your-name your-contact"        # SEC requires an identifying User-Agent
python -m secfin.ingest constituents.csv data/facts   # S&P 500 list with a CIK column
python -m secfin.build data/facts data/financials.db  # writes quality_report.json
uvicorn secfin.api:app
python -m pytest -q
```

## Limitations
* Today's S&P 500 list, so companies that left the index are missing.
* Banks and insurers report revenue differently; their revenue line is the closest available tag and may
  not match a reported total revenue figure.
* Remaining identity breaks (2.9%) are left flagged rather than forced to balance.
