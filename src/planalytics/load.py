"""Load raw EDGAR / Tadawul snapshots into one normalized panel."""
from __future__ import annotations

import json
from pathlib import Path

import pandas as pd

RAW = Path(__file__).resolve().parents[2] / "data" / "raw"

# Canonical P&L line items (snake_case).
CANON = [
    "revenue",
    "cost_of_revenue",
    "gross_profit",
    "operating_income",
    "net_income",
    "interest_expense",
    "income_tax",
    "sga",
    "depreciation_amortization",
]

# Yahoo Finance row names -> canonical (GCC statements).
YF_MAP = {
    "Operating Revenue": "revenue",
    "Total Revenue": "revenue",
    "Cost Of Revenue": "cost_of_revenue",
    "Gross Profit": "gross_profit",
    "Operating Income": "operating_income",
    "EBIT": "operating_income",
    "Net Income": "net_income",
    "Interest Expense": "interest_expense",
    "Tax Provision": "income_tax",
    "Selling General And Administration": "sga",
    "Reconciled Depreciation": "depreciation_amortization",
    "Depreciation Income Statement": "depreciation_amortization",
}


def load_us() -> pd.DataFrame:
    frames = []
    for path in sorted(RAW.glob("us_*.json")):
        raw = json.loads(path.read_text(encoding="utf-8"))
        rows = {}
        for field, blob in raw["concepts"].items():
            for r in blob["rows"]:
                rows.setdefault(r["fiscal_year"], {"fiscal_year": r["fiscal_year"]})[
                    field
                ] = r["value"]
        df = pd.DataFrame(rows.values())
        df["ticker"] = raw["ticker"]
        df["name"] = raw["name"]
        df["currency"] = raw["currency"]
        df["exchange"] = raw["exchange"]
        df["sector"] = raw.get("sector", "")
        df["source"] = raw["source"]
        df["region"] = "US"
        frames.append(df)
    return pd.concat(frames, ignore_index=True)


def load_sa() -> pd.DataFrame:
    frames = []
    for path in sorted(RAW.glob("sa_*.json")):
        raw = json.loads(path.read_text(encoding="utf-8"))
        rows = []
        for r in raw["rows"]:
            row = {"fiscal_year": r["fiscal_year"]}
            for yf_field, canonical in YF_MAP.items():
                if yf_field in r and pd.notna(r[yf_field]):
                    # keep first non-null mapping (YF_MAP order = priority)
                    row.setdefault(canonical, float(r[yf_field]))
            rows.append(row)
        df = pd.DataFrame(rows)
        df["ticker"] = raw["ticker"]
        df["name"] = raw["name"]
        df["currency"] = raw["currency"]
        df["exchange"] = raw["exchange"]
        df["sector"] = raw.get("sector", "")
        df["source"] = raw["source"]
        df["region"] = "GCC"
        frames.append(df)
    return pd.concat(frames, ignore_index=True)


def load_panel() -> pd.DataFrame:
    """Return one tidy panel: one row per (ticker, fiscal_year)."""
    panel = pd.concat([load_us(), load_sa()], ignore_index=True)
    panel = panel.sort_values(["region", "ticker", "fiscal_year"]).reset_index(drop=True)
    # Derive gross_profit when the filer omits it but revenue & cost exist.
    mask = panel["gross_profit"].isna() & panel["revenue"].notna() & panel["cost_of_revenue"].notna()
    panel.loc[mask, "gross_profit"] = panel.loc[mask, "revenue"] - panel.loc[mask, "cost_of_revenue"]
    panel["gross_profit_derived"] = mask
    return panel
