"""Latency benchmark against a running uvicorn server: python bench.py http://127.0.0.1:8000"""
import sys, time, random, statistics, httpx, sqlite3
base = sys.argv[1]
tickers = [r[0] for r in sqlite3.connect("data/financials.db").execute("SELECT ticker FROM companies")]
random.seed(0); lat = []
with httpx.Client(base_url=base) as c:
    for _ in range(50): c.get(f"/companies/{random.choice(tickers)}/financials")      # warm up
    for _ in range(2000):
        t = time.perf_counter(); r = c.get(f"/companies/{random.choice(tickers)}/financials"); lat.append((time.perf_counter() - t) * 1000)
        assert r.status_code == 200
lat.sort()
print(f"n={len(lat)} p50={lat[len(lat)//2]:.1f}ms p95={lat[int(len(lat)*.95)]:.1f}ms p99={lat[int(len(lat)*.99)]:.1f}ms")
