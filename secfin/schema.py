"""Canonical line items and the XBRL concepts that can report each one, in priority order.

Companies report the same economic quantity under different us-gaap tags, and switch tags over
time (for example after ASC 606 replaced SalesRevenueNet). The first available concept wins
for a given company and fiscal year; the chosen concept is kept as provenance.
"""

FLOW, INSTANT = "flow", "instant"

LINE_ITEMS: dict[str, dict] = {
    "revenue": {"kind": FLOW, "concepts": [
        "RevenueFromContractWithCustomerExcludingAssessedTax", "Revenues",
        "RevenueFromContractWithCustomerIncludingAssessedTax", "SalesRevenueNet",
        "SalesRevenueGoodsNet", "SalesRevenueServicesNet", "RevenuesNetOfInterestExpense",
        "InterestAndDividendIncomeOperating", "RegulatedAndUnregulatedOperatingRevenue",
        "ElectricUtilityRevenue", "RealEstateRevenueNet"]},
    "operating_income": {"kind": FLOW, "concepts": [
        "OperatingIncomeLoss",
        "IncomeLossFromContinuingOperationsBeforeIncomeTaxesExtraordinaryItemsNoncontrollingInterest"]},
    "net_income": {"kind": FLOW, "concepts": [
        "NetIncomeLoss", "NetIncomeLossAvailableToCommonStockholdersBasic", "ProfitLoss"]},
    "operating_cash_flow": {"kind": FLOW, "concepts": [
        "NetCashProvidedByUsedInOperatingActivities",
        "NetCashProvidedByUsedInOperatingActivitiesContinuingOperations"]},
    "capex": {"kind": FLOW, "concepts": [
        "PaymentsToAcquirePropertyPlantAndEquipment", "PaymentsToAcquireProductiveAssets",
        "PaymentsForCapitalImprovements"]},
    "total_assets": {"kind": INSTANT, "concepts": ["Assets"]},
    "total_liabilities": {"kind": INSTANT, "concepts": ["Liabilities"]},
    "total_equity": {"kind": INSTANT, "concepts": [
        "StockholdersEquityIncludingPortionAttributableToNoncontrollingInterest", "StockholdersEquity"]},
    "temporary_equity": {"kind": INSTANT, "concepts": [
        "TemporaryEquityCarryingAmountIncludingPortionAttributableToNoncontrollingInterests",
        "TemporaryEquityCarryingAmountAttributableToParent",
        "RedeemableNoncontrollingInterestEquityCarryingAmount",
        "RedeemableNoncontrollingInterestEquityCommonCarryingAmount"]},
    "liabilities_and_equity": {"kind": INSTANT, "concepts": ["LiabilitiesAndStockholdersEquity"]},
    "cash": {"kind": INSTANT, "concepts": [
        "CashAndCashEquivalentsAtCarryingValue",
        "CashCashEquivalentsRestrictedCashAndRestrictedCashEquivalents", "Cash"]},
}

CANDIDATE_CONCEPTS = {c for item in LINE_ITEMS.values() for c in item["concepts"]}
CORE_ITEMS = ["revenue", "net_income", "total_assets", "total_equity", "operating_cash_flow"]
