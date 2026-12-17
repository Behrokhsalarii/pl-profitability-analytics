"""End-to-end pipeline: load -> controls -> metrics -> uncertainty ->
forecast evaluation -> report artifacts.

Usage:  python scripts/run_pipeline.py
Outputs: data/processed/*.csv, reports/report.md, reports/figures/*.png
"""
from __future__ import annotations

import json
import sys
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from planalytics import (  # noqa: E402
    evaluate_models,
    horizontal_analysis,
    load_panel,
    margin_uncertainty_panel,
    profit_bridge,
    ratio_table,
    region_comparison,
    run_controls,
    vertical_analysis,
)

PROCESSED = ROOT / "data" / "processed"
REPORTS = ROOT / "reports"
FIGURES = REPORTS / "figures"
SCRIPTS = ROOT / "scripts"
for d in (PROCESSED, REPORTS, FIGURES):
    d.mkdir(parents=True, exist_ok=True)


def main() -> int:
    stamp = datetime.now(timezone.utc).isoformat(timespec="seconds")
    print(f"== planalytics pipeline @ {stamp} ==")

    # 1. Load -------------------------------------------------------------
    panel = load_panel()
    panel.to_csv(PROCESSED / "panel.csv", index=False)
    print(f"[1/6] panel: {len(panel)} firm-years, "
          f"{panel['ticker'].nunique()} firms, "
          f"{panel['region'].nunique()} regions")

    # 2. Controls ---------------------------------------------------------
    controls = run_controls(panel)
    ctrl_df = pd.DataFrame([c.to_dict() for c in controls])
    ctrl_df.to_csv(PROCESSED / "controls.csv", index=False)
    n_pass = int((ctrl_df["passed"] == True).sum())  # noqa: E712
    n_fail = int((ctrl_df["passed"] == False).sum())  # noqa: E712
    n_na = int(ctrl_df["passed"].isna().sum())
    print(f"[2/6] controls: {n_pass} PASS / {n_fail} FAIL / {n_na} N-A")

    # 3. Metrics ----------------------------------------------------------
    va = vertical_analysis(panel)
    ha = horizontal_analysis(panel)
    rt = ratio_table(panel)
    va.to_csv(PROCESSED / "vertical_analysis.csv", index=False)
    ha.to_csv(PROCESSED / "horizontal_analysis.csv", index=False)
    rt.to_csv(PROCESSED / "ratios.csv", index=False)
    print(f"[3/6] metrics: {len(rt)} firm-year ratio rows")

    # 4. Uncertainty ------------------------------------------------------
    unc = margin_uncertainty_panel(panel)
    unc.to_csv(PROCESSED / "margin_uncertainty.csv", index=False)
    cmp_net = region_comparison(panel, "net_margin")
    cmp_gm = region_comparison(panel, "gross_margin")
    with open(PROCESSED / "region_tests.json", "w", encoding="utf-8") as f:
        json.dump({"net_margin": cmp_net, "gross_margin": cmp_gm}, f, indent=2)
    print(f"[4/6] uncertainty: bootstrap CIs + 2 Mann-Whitney tests "
          f"(net margin p={cmp_net.get('pvalue')})")

    # 5. Forecast evaluation ---------------------------------------------
    fc = evaluate_models(panel, target="revenue")
    fc_summary = fc["summary"]
    fc_summary.to_csv(PROCESSED / "forecast_eval.csv", index=False)
    fc["backtest"].to_csv(PROCESSED / "forecast_backtest.csv", index=False)
    print(f"[5/6] forecast: winner={fc['selected_model']} "
          f"(beats naive: {fc['beats_naive_baseline']})")

    # 6. Profit bridge examples ------------------------------------------
    bridge_rows = []
    for ticker in panel["ticker"].unique():
        years = sorted(panel.loc[panel["ticker"] == ticker, "fiscal_year"].unique())
        if len(years) >= 2:
            try:
                br = profit_bridge(panel, ticker, years[-2], years[-1])
                br["ticker"] = ticker
                bridge_rows.append(br)
            except ValueError:
                pass
    if bridge_rows:
        bridges = pd.concat(bridge_rows, ignore_index=True)
        bridges.to_csv(PROCESSED / "bridges.csv", index=False)
        recon = bridges[bridges["kind"] == "check"]["value"].abs().max()
        print(f"[6/6] bridges: {len(bridge_rows)} firms; max |reconciliation|={recon:.6f}")

    # ---- report ----------------------------------------------------------
    write_report(panel, ctrl_df, rt, unc, cmp_net, cmp_gm, fc, stamp)
    print(f"report -> {REPORTS / 'report.md'}")
    return 0 if n_fail == 0 else 1


def write_report(panel, ctrl_df, rt, unc, cmp_net, cmp_gm, fc, stamp) -> None:
    L = []
    L.append("# P&L Profitability Analytics — Automated Report")
    L.append(f"\n_Generated {stamp} UTC · seed=42 · planalytics v1.0.0_\n")

    L.append("## 1. Data inventory")
    L.append(
        f"- **{panel['ticker'].nunique()} firms** · "
        f"**{len(panel)} firm-years** · "
        f"US (SEC EDGAR XBRL): "
        f"{', '.join(sorted(panel.loc[panel.region=='US','ticker'].unique()))} · "
        f"GCC (Tadawul/Yahoo): "
        f"{', '.join(sorted(panel.loc[panel.region=='GCC','ticker'].unique()))}"
    )
    L.append(
        f"- Currencies: {', '.join(sorted(panel['currency'].unique()))} "
        "(no cross-currency aggregation performed)"
    )

    L.append("\n## 2. Integrity controls (C01–C20)")
    n_pass = int((ctrl_df["passed"] == True).sum())  # noqa: E712
    n_fail = int((ctrl_df["passed"] == False).sum())  # noqa: E712
    n_na = int(ctrl_df["passed"].isna().sum())
    L.append(f"**{n_pass} PASS · {n_fail} FAIL · {n_na} N/A**\n")
    L.append("| Code | Statement | Status | Evidence |")
    L.append("|---|---|---|---|")
    for _, r in ctrl_df.iterrows():
        status = "PASS" if r["passed"] == True else ("FAIL" if r["passed"] == False else "N/A")  # noqa: E712
        ev = str(r["evidence"]).replace("|", "/")
        st = str(r["statement"]).replace("|", "/")
        L.append(f"| {r['code']} | {st} | {status} | {ev} |")

    L.append("\n## 3. Margin summary (latest fiscal year per firm)")
    latest = rt.sort_values("fiscal_year").groupby("ticker").tail(1)
    L.append("| Firm | Region | FY | Gross margin | Operating margin | Net margin |")
    L.append("|---|---|---|---|---|---|")
    for _, r in latest.sort_values(["region", "ticker"]).iterrows():
        L.append(
            f"| {r['ticker']} | {r['region']} | {int(r['fiscal_year'])} | "
            f"{r['gross_margin']:.1%} | {r['operating_margin']:.1%} | {r['net_margin']:.1%} |"
        )

    L.append("\n## 4. Uncertainty (bootstrap 95% CI, 10k resamples, seed=42)")
    L.append("| Firm | Net margin mean | 95% CI | Years |")
    L.append("|---|---|---|---|")
    for _, r in unc.iterrows():
        L.append(
            f"| {r['ticker']} | {r['net_margin_mean']:.1%} | "
            f"[{r['net_margin_lo']:.1%}, {r['net_margin_hi']:.1%}] | {r['n_years']} |"
        )

    L.append("\n## 5. Region comparison (Mann-Whitney U)")
    for label, res in [("net margin", cmp_net), ("gross margin", cmp_gm)]:
        if res.get("pvalue") is not None and res.get("pvalue") == res.get("pvalue"):
            L.append(
                f"- **{label}**: US median {res['us_median']:.1%} vs "
                f"GCC median {res['gcc_median']:.1%} · "
                f"p = {res['pvalue']:.4f} · "
                f"{'significant' if res['significant_at_5pct'] else 'not significant'} at α=0.05"
            )
        else:
            L.append(f"- **{label}**: insufficient observations for the test")

    L.append("\n## 6. Forecast model evaluation (rolling-origin backtest)")
    L.append("| Model | MAE | MAPE | n |")
    L.append("|---|---|---|---|")
    for _, r in fc["summary"].iterrows():
        L.append(f"| {r['model']} | {r['mae']:,.0f} | {r['mape']:.2%} | {int(r['n'])} |")
    L.append(f"\n**Verdict:** {fc['verdict']}")
    L.append(f"\n_Pre-registered selection rule: {fc['selection_rule']}._")

    L.append("\n## 7. Profit bridges (latest transition, reconciliation)")
    bridges_path = PROCESSED / "bridges.csv"
    if bridges_path.exists():
        br = pd.read_csv(bridges_path)
        checks = br[br["kind"] == "check"]
        L.append("| Firm | ΔNI components sum check (must be ~0) |")
        L.append("|---|---|")
        for ticker, grp in checks.groupby("ticker"):
            L.append(f"| {ticker} | {grp['value'].iloc[0]:,.6f} |")

    # Figures (deterministic PNGs from processed CSVs)
    try:
        import subprocess
        subprocess.run([sys.executable, str(SCRIPTS / "make_figures.py")],
                       check=True, capture_output=True)
        L.append("\n## 8. Figures")
        for name, cap in [
            ("net_margin_latest.png",
             "Net margin by firm, latest fiscal year (blue=US, gold=GCC)."),
            ("net_margin_trend.png",
             "Net margin trajectory FY2021-FY2025."),
            ("bootstrap_margin_ci.png",
             "Mean net margin with bootstrap 95% CI (10k resamples, seed=42)."),
            ("forecast_backtest_mape.png",
             "Rolling-origin backtest MAPE by candidate model."),
        ]:
            L.append(f"\n![{cap}](figures/{name})\n_{cap}_")
    except Exception as e:  # noqa: BLE001
        L.append(f"\n_(figures skipped: {e})_")

    L.append("\n## 9. Known annotated events")
    L.append("\nViolations explained by documented real-world events pass "
             "WITH annotation — never silently:")
    L.append("\n| Ticker | FY | Control | Explanation |")
    L.append("|---|---|---|---|")
    from planalytics.controls import KNOWN_EVENTS
    for (tk, fy, code), txt in sorted(KNOWN_EVENTS.items()):
        L.append(f"| {tk} | {fy} | {code} | {txt} |")

    L.append("\n## 10. Limitations and data notes")
    L.append("""
- Currency discipline: USD and SAR are **never** mixed — no FX conversion is
  applied, so cross-region level comparisons are deliberately limited to
  within-firm ratios and rank-based tests.
- Bank vs industrial: Al Rajhi (1120.SR) has no gross profit by construction
  (IFRS bank P&L); controls are sector-aware and mark such checks N/A rather
  than PASS.
- GCC data comes from Yahoo Finance Tadawul snapshots; the U.S. data comes from
  SEC EDGAR XBRL company facts. Both are stored verbatim in `data/raw/` with
  SHA-256 manifests.
- Annual frequency + short panels (4-6 years/firm) limit power of the
  region test; p-values are reported with sample sizes for that reason.
- The naive forecast winning is a finding, not a failure: annual revenue
  over short panels behaves close to a random walk.
""")

    L.append("\n---")
    L.append(
        "_All figures derive from raw filings/snapshots in `data/raw/`; "
        "every metric maps to a formula in `src/planalytics/`. "
        "No value in this report is hand-entered._"
    )
    (REPORTS / "report.md").write_text("\n".join(L), encoding="utf-8")


if __name__ == "__main__":
    raise SystemExit(main())
