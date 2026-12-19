import os, pathlib, pytest
DB = pathlib.Path(__file__).resolve().parents[1] / "data" / "financials.db"
pytestmark = pytest.mark.skipif(not DB.exists(), reason="build the warehouse first")
os.environ["SECFIN_DB"] = str(DB)
from fastapi.testclient import TestClient
from secfin.api import app

client = TestClient(app)


def test_health():
    r = client.get("/health")
    assert r.status_code == 200 and r.json()["companies"] > 400


def test_company_financials_has_provenance():
    r = client.get("/companies/aapl/financials", params={"start": 2022, "end": 2023})
    assert r.status_code == 200
    body = r.json()
    assert body["ticker"] == "AAPL" and {y["fiscal_year"] for y in body["years"]} == {2022, 2023}
    rev = next(i for i in body["years"][0]["items"] if i["item"] == "revenue")
    assert rev["concept"] and rev["accession"] and rev["value"] > 1e11


def test_unknown_ticker_is_404():
    assert client.get("/companies/NOPE/financials").status_code == 404


def test_cross_section_validates_limit():
    assert client.get("/items/revenue", params={"fiscal_year": 2023, "limit": 0}).status_code == 422
    r = client.get("/items/revenue", params={"fiscal_year": 2023, "limit": 5})
    assert r.status_code == 200 and len(r.json()) == 5
