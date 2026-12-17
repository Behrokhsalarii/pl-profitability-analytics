"""Generate report figures from processed artifacts (deterministic)."""
from __future__ import annotations

import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import pandas as pd  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

FIG = ROOT / "reports" / "figures"
FIG.mkdir(parents=True, exist_ok=True)

REGION_COLORS = {"US": "#1f4e79", "GCC": "#b8860b"}


def fig_margins(rt: pd.DataFrame) -> None:
    latest = rt.sort_values("fiscal_year").groupby("ticker").tail(1)
    latest = latest.sort_values("net_margin", ascending=True)
    fig, ax = plt.subplots(figsize=(8, 4.2))
    colors = [REGION_COLORS.get(r, "#888") for r in latest["region"]]
    ax.barh(latest["ticker"], latest["net_margin"] * 100, color=colors)
    for i, (_, r) in enumerate(latest.iterrows()):
        ax.text(r["net_margin"] * 100 + 0.3, i, f"{r['net_margin']:.1%}",
                va="center", fontsize=9)
    ax.set_xlabel("Net margin (%) — latest fiscal year")
    ax.set_title("Net margin by firm (blue = US / gold = GCC)")
    ax.set_xlim(0, max(latest["net_margin"] * 100) * 1.25)
    fig.tight_layout()
    fig.savefig(FIG / "net_margin_latest.png", dpi=150)
    plt.close(fig)


def fig_margin_trend(rt: pd.DataFrame) -> None:
    fig, ax = plt.subplots(figsize=(8, 4.2))
    for ticker, grp in rt.groupby("ticker"):
        grp = grp.sort_values("fiscal_year")
        color = REGION_COLORS.get(grp["region"].iloc[0], "#888")
        ax.plot(grp["fiscal_year"], grp["net_margin"] * 100,
                marker="o", linewidth=1.6, label=ticker, color=color)
    ax.set_ylabel("Net margin (%)")
    ax.set_title("Net margin trajectory, FY2021–FY2025")
    ax.axhline(0, color="#999", linewidth=0.8, linestyle="--")
    ax.legend(ncol=4, fontsize=8, frameon=False)
    fig.tight_layout()
    fig.savefig(FIG / "net_margin_trend.png", dpi=150)
    plt.close(fig)


def fig_bootstrap(unc: pd.DataFrame) -> None:
    unc = unc.sort_values("net_margin_mean")
    fig, ax = plt.subplots(figsize=(8, 4.2))
    y = range(len(unc))
    ax.barh(list(y), unc["net_margin_mean"] * 100, color="#1f4e79", alpha=0.75)
    ax.errorbar(
        unc["net_margin_mean"] * 100, list(y),
        xerr=[(unc["net_margin_mean"] - unc["net_margin_lo"]) * 100,
              (unc["net_margin_hi"] - unc["net_margin_mean"]) * 100],
        fmt="none", ecolor="#c00000", capsize=3, linewidth=1.4,
    )
    ax.set_yticks(list(y))
    ax.set_yticklabels(unc["ticker"])
    ax.set_xlabel("Mean net margin (%) with bootstrap 95% CI")
    ax.set_title("Firm-level margin uncertainty (10k resamples, seed=42)")
    fig.tight_layout()
    fig.savefig(FIG / "bootstrap_margin_ci.png", dpi=150)
    plt.close(fig)


def fig_forecast_eval(bt: pd.DataFrame) -> None:
    agg = bt.groupby("model")["ape"].mean().sort_values()
    fig, ax = plt.subplots(figsize=(7, 3.6))
    colors = {"naive": "#1f4e79", "drift": "#b8860b", "loglin_trend": "#7f7f7f"}
    ax.barh(agg.index, agg.values * 100,
            color=[colors.get(m, "#888") for m in agg.index])
    for i, v in enumerate(agg.values * 100):
        ax.text(v + 0.2, i, f"{v:.1f}%", va="center", fontsize=9)
    ax.set_xlabel("Mean absolute percentage error on held-out years (%)")
    ax.set_title("Rolling-origin backtest — lower is better")
    ax.set_xlim(0, agg.max() * 100 * 1.3)
    fig.tight_layout()
    fig.savefig(FIG / "forecast_backtest_mape.png", dpi=150)
    plt.close(fig)


def main() -> None:
    proc = ROOT / "data" / "processed"
    rt = pd.read_csv(proc / "ratios.csv")
    unc = pd.read_csv(proc / "margin_uncertainty.csv")
    bt = pd.read_csv(proc / "forecast_backtest.csv")
    fig_margins(rt)
    fig_margin_trend(rt)
    fig_bootstrap(unc)
    fig_forecast_eval(bt)
    print(f"figures -> {FIG}")


if __name__ == "__main__":
    main()
