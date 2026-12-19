from secfin.normalize import fiscal_year, latest_by_period, normalize_company
from secfin.validate import check_company_year, yoy_flags


def fact(concept, val, end, start=None, filed="2020-02-01", accn="a1"):
    return {"concept": concept, "unit": "USD", "val": val, "start": start, "end": end, "fy": None,
            "fp": "FY", "form": "10-K", "filed": filed, "accn": accn}


def test_fiscal_year_follows_compustat_convention():
    assert fiscal_year("2024-12-31") == 2024
    assert fiscal_year("2025-01-31") == 2024      # retailer year ending January
    assert fiscal_year("2024-06-30") == 2024


def test_latest_filing_wins_and_restatement_is_logged():
    rows = [fact("Revenues", 100, "2020-12-31", "2020-01-01", filed="2021-02-01", accn="x"),
            fact("Revenues", 95, "2020-12-31", "2020-01-01", filed="2022-02-01", accn="y")]
    chosen, restated = latest_by_period(rows, "flow")
    assert list(chosen.values())[0]["val"] == 95
    assert restated[0]["old"] == 100 and restated[0]["new"] == 95


def test_quarterly_durations_are_dropped_for_flow_items():
    rows = [fact("Revenues", 25, "2020-03-31", "2020-01-01")]
    chosen, _ = latest_by_period(rows, "flow")
    assert chosen == {}


def test_concept_priority_and_tag_switch_over_time():
    rows = [fact("SalesRevenueNet", 80, "2017-12-31", "2017-01-01"),
            fact("RevenueFromContractWithCustomerExcludingAssessedTax", 90, "2018-12-31", "2018-01-01"),
            fact("Revenues", 91, "2018-12-31", "2018-01-01")]
    values, _ = normalize_company(rows)
    assert values[(2017, "revenue")]["concept"] == "SalesRevenueNet"
    assert values[(2018, "revenue")]["value"] == 90          # higher priority tag wins


def test_liabilities_are_derived_net_of_mezzanine_equity():
    rows = [fact("LiabilitiesAndStockholdersEquity", 1000, "2020-12-31"),
            fact("StockholdersEquity", 300, "2020-12-31"),
            fact("TemporaryEquityCarryingAmountAttributableToParent", 50, "2020-12-31")]
    values, _ = normalize_company(rows)
    assert values[(2020, "total_liabilities")]["value"] == 650
    assert values[(2020, "total_liabilities")]["derived"] is True


def test_identity_check_counts_mezzanine_equity():
    v = {"total_assets": 1000, "total_liabilities": 650, "total_equity": 300, "temporary_equity": 50}
    assert "balance_identity_break" not in check_company_year(v)
    del v["temporary_equity"]
    assert "balance_identity_break" in check_company_year(v)


def test_yoy_jump_flags_unit_errors():
    assert yoy_flags({2019: 1e9, 2020: 1e12}) == {2020: "yoy_jump_over_10x"}
    assert yoy_flags({2019: 1e9, 2020: 1.2e9}) == {}
