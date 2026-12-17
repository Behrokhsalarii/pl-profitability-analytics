"""Statistical analysis and uncertainty quantification.

- Bootstrap CIs for margins (firm-level, resampling fiscal years).
- Mann-Whitney U test: GCC vs US margin distributions.
- Trend significance: Spearman rho on revenue trajectory per firm.
All randomness is seeded (reproducibility contract).
"""
from __future__ import annotations

import numpy as np
import pandas as pd
from scipy import stats

SEED = 42
N_BOOT = 10_000


def bootstrap_ci(
    values, n_boot: int = N_BOOT, alpha: float = 0.05, seed: int = SEED
) -> dict:
    """Percentile bootstrap CI for the mean of `values`."""
    arr = np.asarray([v for v in values if pd.notna(v)], dtype=float)
    if len(arr) < 3:
        return {"mean": np.nan, "lo": np.nan, "hi": np.nan, "n": len(arr)}
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, len(arr), size=(n_boot, len(arr)))
    means = arr[idx].mean(axis=1)
    return {
        "mean": float(arr.mean()),
        "lo": float(np.quantile(means, alpha / 2)),
        "hi": float(np.quantile(means, 1 - alpha / 2)),
        "n": int(len(arr)),
        "n_boot": n_boot,
        "seed": seed,
    }


def region_comparison(panel: pd.DataFrame, metric: str = "net_margin") -> dict:
    """Mann-Whitney U: do US and GCC firms differ on `metric`?

    Non-parametric because n is small and normality is not defensible.
    """
    from .metrics import ratio_table

    rt = ratio_table(panel)
    us = rt.loc[rt["region"] == "US", metric].dropna()
    gcc = rt.loc[rt["region"] == "GCC", metric].dropna()
    if len(us) < 3 or len(gcc) < 3:
        return {"test": "Mann-Whitney U", "pvalue": np.nan,
                "note": "insufficient observations (<3 per group)"}
    u, p = stats.mannwhitneyu(us, gcc, alternative="two-sided")
    return {
        "test": "Mann-Whitney U (two-sided)",
        "n_us": int(len(us)),
        "n_gcc": int(len(gcc)),
        "us_median": float(us.median()),
        "gcc_median": float(gcc.median()),
        "statistic": float(u),
        "pvalue": float(p),
        "alpha": 0.05,
        "significant_at_5pct": bool(p < 0.05),
    }


def spearman_trend(years: list[float], values: list[float]) -> dict:
    """Spearman rho + p for monotonic trend (robust to outliers)."""
    pairs = [(y, v) for y, v in zip(years, values) if pd.notna(v)]
    if len(pairs) < 4:
        return {"rho": np.nan, "pvalue": np.nan, "n": len(pairs)}
    ys, vs = zip(*pairs)
    rho, p = stats.spearmanr(ys, vs)
    return {"rho": float(rho), "pvalue": float(p), "n": len(pairs),
            "significant_at_5pct": bool(p < 0.05)}


def margin_uncertainty_panel(panel: pd.DataFrame) -> pd.DataFrame:
    """Bootstrap 95% CI for gross/operating/net margin per firm."""
    from .metrics import ratio_table

    rt = ratio_table(panel)
    rows = []
    for ticker, grp in rt.groupby("ticker"):
        row = {"ticker": ticker, "region": grp["region"].iloc[0],
               "currency": grp["currency"].iloc[0], "n_years": len(grp)}
        for metric in ["gross_margin", "operating_margin", "net_margin"]:
            ci = bootstrap_ci(grp[metric].dropna().tolist())
            row[f"{metric}_mean"] = ci["mean"]
            row[f"{metric}_lo"] = ci["lo"]
            row[f"{metric}_hi"] = ci["hi"]
        rows.append(row)
    return pd.DataFrame(rows)
