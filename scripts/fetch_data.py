"""Fetch real-world financial data from two authoritative sources.

US companies  -> SEC EDGAR XBRL company-concept API (10-K filings)
GCC companies -> Yahoo Finance (Tadawul: Saudi Exchange) income statements

Every fetch is stamped with retrieval metadata (source, URL, timestamp)
so that downstream artifacts remain auditable.
"""
from __future__ import annotations

import json
import time
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

RAW = Path(__file__).resolve().parents[1] / "data" / "raw"
RAW.mkdir(parents=True, exist_ok=True)

USER_AGENT = {"User-Agent": "PL-Profitability-Research research@example.com"}

# US filers: (ticker, CIK, name, exchange, currency)
US_COMPANIES = [
    ("KO", 21344, "The Coca-Cola Company", "NYSE", "USD", "Consumer Defensive"),
    ("PEP", 77476, "PepsiCo, Inc.", "NASDAQ", "USD", "Consumer Defensive"),
    ("PG", 80424, "The Procter & Gamble Company", "NYSE", "USD", "Consumer Defensive"),
]

# Saudi (Tadawul) issuers: (ticker, name, exchange, currency)
# Ticker->identity verified against Tadawul/company profiles (see docs/data_dictionary.md):
#   2222 = Saudi Aramco (Energy) · 1120 = Al Rajhi Bank (Banks)
#   2010 = SABIC (Chemicals)    · 2280 = Almarai (Food & Beverage)
SA_COMPANIES = [
    ("2222.SR", "Saudi Arabian Oil Company (Saudi Aramco)", "Tadawul", "SAR", "Energy"),
    ("1120.SR", "Al Rajhi Banking and Investment Corporation", "Tadawul", "SAR", "Banks"),
    ("2010.SR", "Saudi Basic Industries Corporation (SABIC)", "Tadawul", "SAR", "Chemicals"),
    ("2280.SR", "Almarai Company", "Tadawul", "SAR", "Food & Beverage"),
]

# XBRL concepts used to reconstruct a P&L from EDGAR (first hit wins).
EDGAR_CONCEPTS = {
    "revenue": [
        "RevenueFromContractWithCustomerExcludingAssessedTax",
        "Revenues",
        "SalesRevenueNet",
    ],
    "cost_of_revenue": ["CostOfGoodsAndServices", "CostOfRevenue"],
    "gross_profit": ["GrossProfit"],
    "operating_income": ["OperatingIncomeLoss"],
    "net_income": ["NetIncomeLoss", "ProfitLoss"],
    "interest_expense": ["InterestExpense", "InterestExpenseNonoperating"],
    "income_tax": ["IncomeTaxExpenseBenefit"],
    "sga": ["SellingGeneralAndAdministrativeExpense"],
    "depreciation_amortization": [
        "DepreciationDepletionAndAmortization",
        "DepreciationAndAmortization",
    ],
}


def _get_json(url: str, retries: int = 3) -> dict:
    last: Exception | None = None
    for attempt in range(retries):
        try:
            req = urllib.request.Request(url, headers=USER_AGENT)
            with urllib.request.urlopen(req, timeout=30) as resp:
                return json.loads(resp.read().decode("utf-8"))
        except Exception as exc:  # noqa: BLE001 - network surface is broad
            last = exc
            time.sleep(1.5 * (attempt + 1))
    raise RuntimeError(f"GET failed after {retries} tries: {url}") from last


def _annual_rows(units: list[dict]) -> list[dict]:
    """Keep 10-K annual durations (~350-380 days), latest filing wins."""
    rows = []
    for u in units:
        if not u.get("start") or not u.get("end"):
            continue
        start = pd.Timestamp(u["start"])
        end = pd.Timestamp(u["end"])
        days = (end - start).days
        if not (340 <= days <= 400):
            continue
        rows.append(
            {
                "fiscal_year": end.year,
                "period_end": u["end"],
                "value": float(u["val"]),
                "form": u.get("form", ""),
                "filed": u.get("filed", ""),
                "frame": u.get("frame", ""),
            }
        )
    # keep the most recently filed fact per fiscal year (restatement-aware)
    rows.sort(key=lambda r: (r["fiscal_year"], r["filed"]))
    dedup: dict[int, dict] = {}
    for r in rows:
        dedup[r["fiscal_year"]] = r
    return [dedup[y] for y in sorted(dedup)]


def fetch_us() -> None:
    manifest = []
    for ticker, cik, name, exchange, currency, sector in US_COMPANIES:
        company_facts = {}
        for field, tags in EDGAR_CONCEPTS.items():
            for tag in tags:
                url = (
                    f"https://data.sec.gov/api/xbrl/companyconcept/"
                    f"CIK{cik:010d}/us-gaap/{tag}.json"
                )
                try:
                    payload = _get_json(url)
                except RuntimeError:
                    continue
                rows = _annual_rows(payload["units"]["USD"])
                if rows:
                    company_facts[field] = {
                        "tag": tag,
                        "source_url": url,
                        "rows": rows,
                    }
                    break  # first available tag wins
            time.sleep(0.15)  # SEC fair-access throttle
        out = RAW / f"us_{ticker}.json"
        out.write_text(
            json.dumps(
                {
                    "ticker": ticker,
                    "cik": cik,
                    "name": name,
                    "exchange": exchange,
                    "currency": currency,
                    "sector": sector,
                    "source": "SEC_EDGAR_XBRL",
                    "retrieved_at": datetime.now(timezone.utc).isoformat(),
                    "concepts": company_facts,
                },
                indent=2,
            ),
            encoding="utf-8",
        )
        manifest.append({"file": out.name, "fields": sorted(company_facts)})
        print(f"[EDGAR] {ticker}: {sorted(company_facts)}")
    (RAW / "manifest_us.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")


def fetch_sa() -> None:
    import yfinance as yf

    manifest = []
    for ticker, name, exchange, currency, sector in SA_COMPANIES:
        tk = yf.Ticker(ticker)
        stmt = tk.income_stmt  # annual, columns = fiscal year ends
        if stmt is None or stmt.empty:
            print(f"[TADAWUL] {ticker}: EMPTY")
            continue
        records = []
        for col in stmt.columns:
            fy = pd.Timestamp(col).year
            rec = {"fiscal_year": int(fy), "period_end": str(col.date())}
            for field in stmt.index:
                val = stmt.loc[field, col]
                if pd.notna(val):
                    rec[field] = float(val)
            records.append(rec)
        out = RAW / f"sa_{ticker.replace('.SR', '')}.json"
        out.write_text(
            json.dumps(
                {
                    "ticker": ticker,
                    "name": name,
                    "exchange": exchange,
                    "currency": currency,
                    "sector": sector,
                    "source": "YAHOO_FINANCE_TADAWUL",
                    "retrieved_at": datetime.now(timezone.utc).isoformat(),
                    "rows": sorted(records, key=lambda r: r["fiscal_year"]),
                },
                indent=2,
            ),
            encoding="utf-8",
        )
        manifest.append({"file": out.name, "rows": len(records)})
        print(f"[TADAWUL] {ticker}: {len(records)} fiscal years")
        time.sleep(0.5)
    (RAW / "manifest_sa.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")


if __name__ == "__main__":
    fetch_us()
    fetch_sa()
    print("Done. Raw snapshots in data/raw/")
