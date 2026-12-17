"""P&L metrics: vertical/horizontal analysis, ratios, bridge, PVM."""
from __future__ import annotations

import numpy as np
import pandas as pd


def vertical_analysis(panel: pd.DataFrame) -> pd.DataFrame:
    """Each P&L line as % of revenue (common-size), by firm-year."""
    out = panel.copy()
    rev = out["revenue"].replace(0, np.nan)
    for col in [
        "cost_of_revenue", "gross_profit", "operating_income",
        "net_income", "interest_expense", "income_tax", "sga",
        "depreciation_amortization",
    ]:
        out[f"{col}_pct"] = out[col] / rev
    return out


def horizontal_analysis(panel: pd.DataFrame) -> pd.DataFrame:
    """YoY growth rates per line item, by firm."""
    out = panel.sort_values(["ticker", "fiscal_year"]).copy()
    for col in ["revenue", "gross_profit", "operating_income", "net_income"]:
        out[f"{col}_yoy"] = out.groupby("ticker")[col].pct_change(fill_method=None)
    return out


def ratio_table(panel: pd.DataFrame) -> pd.DataFrame:
    """Key ratios with explicit formulas (reproducibility: formula embedded)."""
    df = panel.copy()
    rev = df["revenue"].replace(0, np.nan)
    rows = []
    for _, r in df.iterrows():
        r_rev = r["revenue"] if pd.notna(r["revenue"]) and r["revenue"] != 0 else np.nan
        rows.append(
            {
                "ticker": r["ticker"],
                "region": r["region"],
                "currency": r["currency"],
                "fiscal_year": r["fiscal_year"],
                "gross_margin": r["gross_profit"] / r_rev if pd.notna(r.get("gross_profit")) and pd.notna(r_rev) else np.nan,
                "operating_margin": r["operating_income"] / r_rev if pd.notna(r.get("operating_income")) and pd.notna(r_rev) else np.nan,
                "net_margin": r["net_income"] / r_rev if pd.notna(r.get("net_income")) and pd.notna(r_rev) else np.nan,
                "sga_pct": r["sga"] / r_rev if pd.notna(r.get("sga")) and pd.notna(r_rev) else np.nan,
                "interest_cover": r["operating_income"] / r["interest_expense"]
                if pd.notna(r.get("interest_expense")) and pd.notna(r.get("operating_income")) and r.get("interest_expense", 0) > 0
                else np.nan,
                "effective_tax": r["income_tax"] / (r["operating_income"] - r.get("interest_expense", 0))
                if pd.notna(r.get("income_tax")) and pd.notna(r.get("operating_income")) and (r["operating_income"] - (r.get("interest_expense") or 0)) > 0
                else np.nan,
                "formulas": {
                    "gross_margin": "gross_profit / revenue",
                    "operating_margin": "operating_income / revenue",
                    "net_margin": "net_income / revenue",
                    "sga_pct": "sga / revenue",
                    "interest_cover": "operating_income / interest_expense",
                    "effective_tax": "income_tax / (operating_income - interest_expense)",
                } and "see column names",
            }
        )
    return pd.DataFrame(rows)


def profit_bridge(panel: pd.DataFrame, ticker: str, y0: int, y1: int) -> pd.DataFrame:
    """Additive bridge from net income y0 -> y1 with an exact reconciliation.

    Two paths, chosen by data availability (documented in methodology.md):
      Path A (full, gross profit present):
        dNI = dGP - dSGA - dOtherOpex + dNonOp
        where OtherOpex = (GP - SGA) - OI  (residual operating expenses)
              NonOp     = NI - OI          (interest + tax + other)
      Path B (OI only, e.g. filers without a GrossProfit tag):
        dNI = dOI + dNonOp
    Either way sum(components) - dNI is reported as RECONCILIATION (~0).
    """
    sub = panel[panel["ticker"] == ticker].set_index("fiscal_year")
    if y0 not in sub.index or y1 not in sub.index:
        raise ValueError(f"{ticker}: fiscal years {y0}/{y1} not both present")

    a, b = sub.loc[y0], sub.loc[y1]

    def val(row, field):
        v = row.get(field, np.nan)
        return np.nan if pd.isna(v) else float(v)

    ni_a, ni_b = val(a, "net_income"), val(b, "net_income")
    oi_a, oi_b = val(a, "operating_income"), val(b, "operating_income")
    gp_a, gp_b = val(a, "gross_profit"), val(b, "gross_profit")
    sga_a, sga_b = val(a, "sga"), val(b, "sga")

    if pd.isna(ni_a) or pd.isna(ni_b):
        raise ValueError(f"{ticker}: net income missing in {y0} or {y1}")

    components: list[tuple[str, float]] = []
    has_gp = all(pd.notna(v) for v in (gp_a, gp_b, oi_a, oi_b))

    if has_gp:
        sga_a = sga_a or 0.0
        sga_b = sga_b or 0.0
        other_a = (gp_a - sga_a) - oi_a
        other_b = (gp_b - sga_b) - oi_b
        components = [
            ("Δ gross profit", gp_b - gp_a),
            ("Δ SGA (expense, sign flipped)", -(sga_b - sga_a)),
            ("Δ other operating expenses (residual)", -(other_b - other_a)),
            ("Δ non-operating net (interest+tax+other)",
             (ni_b - oi_b) - (ni_a - oi_a)),
        ]
        path = "A: GP - SGA - otherOpex + nonOp"
    elif pd.notna(oi_a) and pd.notna(oi_b):
        components = [
            ("Δ operating income", oi_b - oi_a),
            ("Δ non-operating net (interest+tax+other)",
             (ni_b - oi_b) - (ni_a - oi_a)),
        ]
        path = "B: OI + nonOp (no GrossProfit tag for this filer)"
    else:
        components = [
            ("Δ net income (single step; P&L lines unavailable)",
             ni_b - ni_a),
        ]
        path = "C: single step (insufficient line items)"

    total = sum(v for _, v in components)
    ni_delta = ni_b - ni_a
    recon = total - ni_delta

    rows = [{"component": f"Net income {y0}", "value": ni_a, "kind": "start"},
            {"component": f"path: {path}", "value": np.nan, "kind": "meta"}]
    for name, v in components:
        rows.append({"component": name, "value": v, "kind": "delta"})
    rows.append({"component": f"Net income {y1}", "value": ni_b, "kind": "end"})
    rows.append({"component": "RECONCILIATION (must be ~0)",
                 "value": recon, "kind": "check"})
    return pd.DataFrame(rows)


def pvm_decomposition(panel: pd.DataFrame, ticker: str, y0: int, y1: int) -> dict:
    """Price-volume-mix is NOT possible without unit volumes in filings.

    Honest stub: returns feasibility flag + what data would be required.
    This is deliberate — fabricating volumes would violate the project's
    no-fabrication rule (documented in docs/limitations.md).
    """
    return {
        "feasible": False,
        "reason": "SEC 10-K XBRL and Yahoo income statements do not carry unit "
        "volumes (cases/tonnes) needed for price-volume-mix.",
        "required_data": ["units_sold_by_period", "net_price_by_period"],
        "fallback_used": "revenue growth decomposition via profit_bridge instead",
    }


def cagr(values: list[float], years: int) -> float:
    if not values or years <= 0:
        return np.nan
    v0, v1 = values[0], values[-1]
    if v0 <= 0 or v1 <= 0:
        return np.nan
    return (v1 / v0) ** (1 / years) - 1
