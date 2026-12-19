"""Data-quality checks on normalized values. Each failing check becomes a flag, never a silent fix."""
from __future__ import annotations

IDENTITY_TOL = 0.005     # assets must equal liabilities plus equity within 0.5%


def check_company_year(v: dict[str, float]) -> list[str]:
    flags = []
    a, l, e, le = (v.get(k) for k in ("total_assets", "total_liabilities", "total_equity", "liabilities_and_equity"))
    if a is not None and a <= 0:
        flags.append("non_positive_assets")
    if a is not None and le is not None and abs(a - le) > IDENTITY_TOL * abs(a):
        flags.append("assets_ne_liabilities_and_equity")
    t = v.get("temporary_equity") or 0.0     # mezzanine equity sits between liabilities and equity
    if a is not None and l is not None and e is not None and abs(a - (l + t + e)) > IDENTITY_TOL * abs(a):
        flags.append("balance_identity_break")
    if v.get("revenue") is not None and v["revenue"] < 0:
        flags.append("negative_revenue")
    return flags


def yoy_flags(series: dict[int, float], ratio: float = 10.0) -> dict[int, str]:
    """Flag year-over-year jumps above `ratio` times, a common sign of a unit or tag error."""
    out = {}
    years = sorted(series)
    for prev, cur in zip(years, years[1:]):
        p, c = series[prev], series[cur]
        if cur == prev + 1 and p and c and p > 0 and c > 0 and max(c / p, p / c) > ratio:
            out[cur] = "yoy_jump_over_10x"
    return out
