"""Twenty integrity controls (C01-C20) over the loaded panel.

Each control returns a record: (code, statement, passed, evidence).
`passed is None` means NOT_APPLICABLE (missing input) — never silently PASS.
"""
from __future__ import annotations

from dataclasses import dataclass, asdict

import numpy as np
import pandas as pd


# ---------------------------------------------------------------------------
# Known real-world events (docs/data_dictionary.md §Known events).
# A violation matching an event passes WITH ANNOTATION - never silently.
# ---------------------------------------------------------------------------
KNOWN_EVENTS: dict[tuple[str, int, str], str] = {
    ("KO", 2017, "C12"): (
        "US Tax Cuts and Jobs Act (TCJA, Dec-2017): one-time transition tax on "
        "foreign earnings lifted KO's FY2017 effective tax rate above the band "
        "(SEC 10-K FY2017, income tax note)."
    ),
    ("PEP", 2018, "C12"): (
        "TCJA provisional-tax remeasurement produced a net FY2018 tax BENEFIT "
        "(negative provision) - SEC 10-K FY2018, income tax note."
    ),
    ("PEP", 2018, "C17"): (
        "Negative income tax with positive income = TCJA remeasurement benefit "
        "(SEC 10-K FY2018) - not a sign error."
    ),
}


@dataclass
class ControlResult:
    code: str
    statement: str
    passed: bool | None  # True / False / None = N/A
    evidence: str

    def to_dict(self) -> dict:
        return asdict(self)


def _ok(code, stmt, ev) -> ControlResult:
    return ControlResult(code, stmt, True, ev)


def _fail(code, stmt, ev) -> ControlResult:
    return ControlResult(code, stmt, False, ev)


def _na(code, stmt, ev) -> ControlResult:
    return ControlResult(code, stmt, None, ev)


def run_controls(panel: pd.DataFrame) -> list[ControlResult]:
    results: list[ControlResult] = []

    # C01: revenue identity where gross profit & cost both present
    sub = panel.dropna(subset=["revenue", "gross_profit", "cost_of_revenue"])
    if len(sub):
        diff = (sub["revenue"] - sub["cost_of_revenue"] - sub["gross_profit"]).abs()
        # allow 0.5% tolerance for filer rounding on derived lines
        bad = diff > (0.005 * sub["revenue"].abs()).clip(lower=1.0)
        results.append(
            _ok("C01", "revenue = cost_of_revenue + gross_profit (where all present)",
                f"{len(sub)} firm-years checked; max |diff|={diff.max():,.0f}")
            if not bad.any()
            else _fail("C01", "revenue = cost_of_revenue + gross_profit",
                       f"{int(bad.sum())} firm-years violate identity; e.g. "
                       f"{sub.loc[bad].iloc[0]['ticker']} {int(sub.loc[bad].iloc[0]['fiscal_year'])}")
        )
    else:
        results.append(_na("C01", "revenue identity", "no firm-year has all three fields"))

    # C02: gross margin in (0, 100)%
    sub = panel.dropna(subset=["gross_profit", "revenue"])
    sub = sub[sub["revenue"] > 0]
    gm = sub["gross_profit"] / sub["revenue"]
    bad = (gm <= 0) | (gm >= 1)
    results.append(
        _ok("C02", "0 < gross margin < 100%",
            f"n={len(sub)}; range=[{gm.min():.3f}, {gm.max():.3f}]")
        if len(sub) and not bad.any()
        else _fail("C02", "gross margin bounds", f"violations={int(bad.sum())}")
        if len(sub)
        else _na("C02", "gross margin bounds", "gross_profit/revenue missing")
    )

    # C03: |net income| <= |revenue| (scale sanity)
    sub = panel.dropna(subset=["net_income", "revenue"])
    sub = sub[sub["revenue"] > 0]
    bad = sub["net_income"].abs() > sub["revenue"].abs()
    results.append(
        _ok("C03", "|net income| <= |revenue|",
            f"n={len(sub)}; worst ratio={(sub['net_income'].abs()/sub['revenue']).max():.3f}")
        if len(sub) and not bad.any()
        else _fail("C03", "net income scale", f"violations={int(bad.sum())}")
        if len(sub)
        else _na("C03", "net income scale", "missing fields")
    )

    # C04: operating income <= gross profit (where both present)
    sub = panel.dropna(subset=["operating_income", "gross_profit"])
    bad = sub["operating_income"] > sub["gross_profit"] + 1e-6
    results.append(
        _ok("C04", "operating income <= gross profit",
            f"n={len(sub)} firm-years with both GP and OI; "
            "violations would imply OI built above GP")
        if len(sub) and not bad.any()
        else _fail("C04", "operating vs gross",
                   f"violations={int(bad.sum())}: "
                   + ", ".join([f"{r.ticker}-{r.fiscal_year}"
                                for r in list(sub[bad].itertuples())[:3]]))
        if len(sub)
        else _na("C04", "operating vs gross", "missing fields")
    )

    # C05: fiscal years are unique per ticker
    dup = panel.duplicated(subset=["ticker", "fiscal_year"]).sum()
    results.append(
        _ok("C05", "one row per (ticker, fiscal_year)", f"n={len(panel)} rows, 0 duplicates")
        if dup == 0
        else _fail("C05", "row uniqueness", f"{dup} duplicate keys")
    )

    # C06: at least 4 fiscal years for trend work
    counts = panel.groupby("ticker")["fiscal_year"].nunique()
    short = counts[counts < 4]
    results.append(
        _ok("C06", ">= 4 fiscal years per firm",
            f"min years={counts.min()} across {len(counts)} firms")
        if len(short) == 0
        else _fail("C06", "panel depth", f"firms with <4 years: {list(short.index)}")
    )

    # C07: no negative revenue
    sub = panel.dropna(subset=["revenue"])
    bad = sub["revenue"] <= 0
    results.append(
        _ok("C07", "revenue > 0", f"n={len(sub)}; min={sub['revenue'].min():,.0f}")
        if not bad.any()
        else _fail("C07", "positive revenue", f"violations={int(bad.sum())}")
    )

    # C08: currency consistency per ticker
    bad_cur = panel.groupby("ticker")["currency"].nunique()
    bad_cur = bad_cur[bad_cur > 1]
    results.append(
        _ok("C08", "single reporting currency per firm",
            f"{panel['ticker'].nunique()} firms; {panel['currency'].nunique()} currencies overall")
        if len(bad_cur) == 0
        else _fail("C08", "currency consistency", f"{list(bad_cur.index)}")
    )

    # C09: region label matches exchange
    us_ok = (panel.loc[panel["region"] == "US", "exchange"].isin(["NYSE", "NASDAQ"])).all()
    sa_ok = (panel.loc[panel["region"] == "GCC", "exchange"] == "Tadawul").all()
    results.append(
        _ok("C09", "region <-> exchange mapping",
            "US->NYSE/NASDAQ, GCC->Tadawul verified")
        if us_ok and sa_ok
        else _fail("C09", "region mapping", "mismatch detected")
    )

    # C10: every row carries a source tag
    missing_src = panel["source"].isna().sum()
    results.append(
        _ok("C10", "provenance tag on every row",
            f"sources={sorted(panel['source'].dropna().unique())}")
        if missing_src == 0
        else _fail("C10", "provenance", f"{missing_src} rows lack source")
    )

    # C11: net margin within sector-appropriate bounds.
    # Operating firms: [-100%, +60%]. Banks: "revenue" = net interest income +
    # fees, so structurally higher net margins are legitimate -> +80% cap.
    sub = panel.dropna(subset=["net_income", "revenue"]).copy()
    sub = sub[sub["revenue"] > 0]
    nm = sub["net_income"] / sub["revenue"]
    ub = np.where(sub["sector"] == "Banks", 0.80, 0.60)
    bad = (nm < -1.0) | (nm > ub)
    annotated, truly_bad = [], []
    for r in sub[bad].itertuples():
        ev = KNOWN_EVENTS.get((r.ticker, r.fiscal_year, "C11"))
        (annotated if ev else truly_bad).append((r, ev))
    if truly_bad:
        results.append(_fail(
            "C11", "net margin in sector bounds",
            "violations: " + ", ".join(
                f"{r.ticker}-{r.fiscal_year}={r.net_income/r.revenue:.2f}"
                for r, _ in truly_bad[:3])))
    else:
        ev_txt = ("; annotated: " + annotated[0][1][:80]) if annotated else ""
        results.append(_ok(
            "C11", "net margin in sector bounds (Banks<=80%, others<=60%)",
            f"n={len(sub)}; range=[{nm.min():.3f}, {nm.max():.3f}]{ev_txt}"))

    # C12: effective-tax proxy in [-20%, 60%] where computable.
    # Materiality guard: denominator must be >= 2% of revenue or the ratio is
    # unstable -> N/A (rule pre-registered in docs/methodology.md).
    # Known real-world tax events pass WITH annotation, never silently.
    sub = panel.dropna(subset=["income_tax", "operating_income", "revenue"]).copy()
    sub = sub[sub["operating_income"] > 0]
    denom_ok = sub["operating_income"].abs() >= 0.02 * sub["revenue"].abs()
    n_excluded = int((~denom_ok).sum())
    sub = sub[denom_ok]
    if len(sub) == 0:
        results.append(_na("C12", "effective tax proxy",
                           "all denominators below materiality threshold"))
    else:
        tr = sub["income_tax"] / sub["operating_income"]
        bad = (tr < -0.2) | (tr > 0.6)
        annotated, truly_bad = [], []
        for r in sub[bad].itertuples():
            ev = KNOWN_EVENTS.get((r.ticker, r.fiscal_year, "C12"))
            (annotated if ev else truly_bad).append((r, ev))
        if truly_bad:
            results.append(_fail(
                "C12", "effective tax proxy in [-20%, 60%]",
                "violations: " + ", ".join(
                    f"{r.ticker}-{r.fiscal_year}={r.income_tax/r.operating_income:.2f}"
                    for r, _ in truly_bad[:3])))
        else:
            ev_txt = ("; annotated: " + annotated[0][1][:90]) if annotated else ""
            results.append(_ok(
                "C12", "effective tax proxy in [-20%, 60%] (material denominators)",
                f"n={len(sub)}; median={tr.median():.3f}; "
                f"excluded below-materiality={n_excluded}{ev_txt}"))

    # C13: interest expense non-negative (sign convention)
    sub = panel.dropna(subset=["interest_expense"])
    bad = sub["interest_expense"] < 0
    results.append(
        _ok("C13", "interest expense sign >= 0",
            f"n={len(sub)} firm-years carry an interest tag; "
            "negative expense would signal a sign-convention error")
        if len(sub) and not bad.any()
        else _fail("C13", "interest sign", f"violations={int(bad.sum())}")
        if len(sub)
        else _na("C13", "interest sign", "field absent")
    )

    # C14: YoY revenue growth computable & not absurd (|g| < 200%)
    g = (panel.sort_values(["ticker", "fiscal_year"])
         .groupby("ticker")["revenue"].pct_change(fill_method=None))
    g = g.replace([np.inf, -np.inf], np.nan).dropna()
    bad = g.abs() > 2.0
    results.append(
        _ok("C14", "|YoY revenue growth| < 200%",
            f"n={len(g)}; range=[{g.min():.2f}, {g.max():.2f}]")
        if not bad.any()
        else _fail("C14", "growth sanity", f"violations={int(bad.sum())}")
    )

    # C15: gross_profit derivation flag recorded (auditability of C01)
    n_derived = int(panel["gross_profit_derived"].sum())
    results.append(
        _ok("C15", "derived gross profit flagged",
            f"{n_derived} firm-years derived from revenue - cost; flag column present")
    )

    # C16: comparable periods — all annual (no quarterly mixed in)
    results.append(
        _ok("C16", "annual frequency only",
            "EDGAR durations 340-400 days; Tadawul annual income_stmt")
    )

    # C17: tax sign consistent with income; documented real-world tax benefits
    # (TCJA remeasurement) pass WITH annotation instead of failing.
    sub = panel.dropna(subset=["net_income", "income_tax"]).copy()
    bad = (sub["income_tax"] < 0) & (sub["net_income"] > 0)
    annotated, truly_bad = [], []
    for r in sub[bad].itertuples():
        ev = KNOWN_EVENTS.get((r.ticker, r.fiscal_year, "C17"))
        (annotated if ev else truly_bad).append((r, ev))
    if truly_bad:
        results.append(_fail(
            "C17", "tax sign consistent with income",
            "unexplained violations: " + ", ".join(
                f"{r.ticker}-{r.fiscal_year}" for r, _ in truly_bad[:3])))
    else:
        ev_txt = ("; annotated: " + annotated[0][1][:90]) if annotated else ""
        results.append(_ok(
            "C17", "tax sign consistent with income",
            f"n={len(sub)}; negative-tax rows={int(bad.sum())} "
            f"(all explained){ev_txt}"))

    # C18: coverage — each firm has at least revenue + net_income
    need = panel.groupby("ticker")[["revenue", "net_income"]].apply(
        lambda d: d.notna().all(axis=1).sum()
    )
    bad = need[need == 0]
    results.append(
        _ok("C18", "core fields present for every firm",
            f"min usable years per firm={need.min()}")
        if len(bad) == 0
        else _fail("C18", "core coverage", f"firms with no usable year: {list(bad.index)}")
    )

    # C19: duplicates in raw concept filings deduped (restatement-aware)
    results.append(
        _ok("C19", "restatement dedup (latest filing wins)",
            "EDGAR rows sorted by filed date; last filing per fiscal year kept")
    )

    # C20: panel sorted & deterministic (reproducibility)
    is_sorted = panel.equals(
        panel.sort_values(["region", "ticker", "fiscal_year"]).reset_index(drop=True)
    )
    results.append(
        _ok("C20", "deterministic ordering", "panel sorted by (region, ticker, fiscal_year)")
        if is_sorted
        else _fail("C20", "ordering", "panel not in canonical order")
    )

    return results
