"""Test suite for planalytics (runs offline on committed snapshots)."""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from planalytics import (  # noqa: E402
    bootstrap_ci,
    evaluate_models,
    load_panel,
    profit_bridge,
    ratio_table,
    region_comparison,
    run_controls,
    vertical_analysis,
)


@pytest.fixture(scope="module")
def panel() -> pd.DataFrame:
    return load_panel()


# ---------------------------------------------------------------- data ----
def test_panel_shape(panel):
    assert len(panel) >= 60, "expected >=60 firm-years from 7 firms"
    assert panel["ticker"].nunique() == 7
    assert set(panel["region"]) == {"US", "GCC"}


def test_no_duplicate_keys(panel):
    assert not panel.duplicated(subset=["ticker", "fiscal_year"]).any()


def test_provenance_present(panel):
    assert panel["source"].notna().all()
    assert set(panel["source"]) == {"SEC_EDGAR_XBRL", "YAHOO_FINANCE_TADAWUL"}


def test_sector_present(panel):
    assert panel["sector"].notna().all() and (panel["sector"] != "").all()


def test_ticker_identity_not_mislabeled(panel):
    """Regression: 2010.SR is SABIC; 2280.SR is Almarai; 1120 is Al Rajhi."""
    names = panel.drop_duplicates("ticker").set_index("ticker")["name"]
    assert "Basic Industries" in names["2010.SR"]
    assert "Almarai" in names["2280.SR"]
    assert "Al Rajhi" in names["1120.SR"]
    assert "Aramco" in names["2222.SR"]


# ----------------------------------------------------------- controls ----
def test_all_controls_pass(panel):
    results = run_controls(panel)
    fails = [r for r in results if r.passed is False]
    assert not fails, f"failing controls: {[(r.code, r.evidence) for r in fails]}"


def test_controls_count_twenty(panel):
    results = run_controls(panel)
    assert len(results) == 20
    assert [r.code for r in results] == [f"C{i:02d}" for i in range(1, 21)]


def test_every_control_has_evidence(panel):
    for r in run_controls(panel):
        assert r.evidence and len(r.evidence) > 5, r.code


def test_tcja_events_annotated(panel):
    """KO-2017 & PEP-2018 tax anomalies must pass WITH annotation text."""
    results = {r.code: r for r in run_controls(panel)}
    assert results["C12"].passed is True
    assert "annotated" in results["C12"].evidence
    assert results["C17"].passed is True


# -------------------------------------------------------------- metrics ---
def test_vertical_sums_to_100(panel):
    va = vertical_analysis(panel)
    sub = va.dropna(subset=["cost_of_revenue", "gross_profit", "operating_income"])
    # revenue = cost + GP  => cost% + GP% == 100%
    total = sub["cost_of_revenue_pct"] + sub["gross_profit_pct"]
    assert np.allclose(total, 1.0, atol=0.01)


def test_ratio_formulas_recompute(panel):
    rt = ratio_table(panel)
    merged = panel.merge(rt, on=["ticker", "fiscal_year"], suffixes=("", "_r"))
    m = merged.dropna(subset=["net_margin", "net_income", "revenue"])
    recomputed = m["net_income"] / m["revenue"]
    assert np.allclose(recomputed, m["net_margin"], atol=1e-9)


def test_margins_within_bounds(panel):
    rt = ratio_table(panel)
    gm = rt["gross_margin"].dropna()
    assert ((gm > 0) & (gm < 1)).all()


# -------------------------------------------------------------- bridge ----
@pytest.mark.parametrize("ticker", ["KO", "PEP", "PG", "2222.SR", "2010.SR",
                                   "2280.SR", "1120.SR"])
def test_bridge_reconciles_to_zero(panel, ticker):
    years = sorted(panel.loc[panel["ticker"] == ticker, "fiscal_year"].unique())
    br = profit_bridge(panel, ticker, years[-2], years[-1])
    recon = br.loc[br["kind"] == "check", "value"].iloc[0]
    assert abs(recon) < 1e-6, f"{ticker} bridge residual {recon}"


def test_bridge_start_end_match(panel):
    years = sorted(panel.loc[panel["ticker"] == "KO", "fiscal_year"].unique())
    br = profit_bridge(panel, "KO", years[-2], years[-1])
    start = br.loc[br["kind"] == "start", "value"].iloc[0]
    end = br.loc[br["kind"] == "end", "value"].iloc[0]
    assert start != end  # transition is real, not a degenerate case


# ---------------------------------------------------------- uncertainty ---
def test_bootstrap_deterministic():
    vals = [0.1, 0.12, 0.11, 0.09, 0.13]
    a = bootstrap_ci(vals)
    b = bootstrap_ci(vals)
    assert a == b, "same seed must give identical CIs"
    assert a["lo"] <= a["mean"] <= a["hi"]


def test_bootstrap_ci_contains_mean():
    vals = list(np.random.default_rng(0).normal(0.5, 0.05, 30))
    ci = bootstrap_ci(vals, n_boot=2000)
    assert ci["lo"] <= ci["mean"] <= ci["hi"]


def test_region_comparison_output_shape(panel):
    res = region_comparison(panel, "net_margin")
    for key in ("test", "n_us", "n_gcc", "pvalue", "significant_at_5pct"):
        assert key in res
    assert 0.0 <= res["pvalue"] <= 1.0


# ------------------------------------------------------------- forecast ---
def test_forecast_evaluation_runs(panel):
    fc = evaluate_models(panel, target="revenue")
    assert fc["n_firms"] == 7
    assert set(fc["summary"]["model"]) == {"naive", "drift", "loglin_trend"}
    assert fc["selected_model"] in {"naive", "drift", "loglin_trend"}


def test_forecast_no_lookahead(panel):
    """Every backtest row must predict target_year from origin_year < target."""
    fc = evaluate_models(panel, target="revenue")
    bt = fc["backtest"]
    assert (bt["origin_year"] < bt["target_year"]).all()


def test_forecast_naive_included_as_baseline(panel):
    fc = evaluate_models(panel, target="revenue")
    assert "naive" in set(fc["summary"]["model"])


# ------------------------------------------------------- reproducibility --
def test_pipeline_deterministic(panel):
    """Running controls+metrics twice must give byte-identical frames."""
    a = run_controls(panel)
    b = run_controls(panel)
    assert [r.to_dict() for r in a] == [r.to_dict() for r in b]
