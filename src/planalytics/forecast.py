"""Forecasting layer with honest evaluation.

Models: (1) naive persistence, (2) drift, (3) log-linear trend (OLS).
Evaluation: rolling-origin backtest; MAE & MAPE on held-out years.
Selection rule (pre-registered in docs/methodology.md): lowest mean
MAPE across firms wins; ties broken by MAE. Baseline = naive; a model
must beat naive to be reported as "useful".
"""
from __future__ import annotations

import numpy as np
import pandas as pd

SEED = 42


def _naive(y: np.ndarray) -> float:
    return y[-1]


def _drift(y: np.ndarray) -> float:
    if len(y) < 2:
        return y[-1]
    slope = (y[-1] - y[0]) / (len(y) - 1)
    return y[-1] + slope


def _loglin(y: np.ndarray) -> float:
    if len(y) < 3 or np.any(y <= 0):
        return _drift(y)
    t = np.arange(len(y))
    coef = np.polyfit(t, np.log(y), 1)
    return float(np.exp(np.polyval(coef, len(y))))


MODELS = {"naive": _naive, "drift": _drift, "loglin_trend": _loglin}


def backtest(series: pd.Series, min_train: int = 3) -> pd.DataFrame:
    """Rolling-origin one-step-ahead backtest on a fiscal-year series."""
    s = series.dropna().sort_index()
    y = s.to_numpy(dtype=float)
    rows = []
    for model_name, fn in MODELS.items():
        for t in range(min_train, len(y)):
            pred = fn(y[:t])
            actual = y[t]
            ape = abs(pred - actual) / abs(actual) if actual != 0 else np.nan
            rows.append(
                {
                    "model": model_name,
                    "origin_year": int(s.index[t - 1]),
                    "target_year": int(s.index[t]),
                    "predicted": pred,
                    "actual": actual,
                    "abs_error": abs(pred - actual),
                    "ape": ape,
                }
            )
    return pd.DataFrame(rows)


def evaluate_models(panel: pd.DataFrame, target: str = "revenue") -> dict:
    """Backtest every firm; aggregate MAE/MAPE by model; pick winner."""
    all_rows = []
    for ticker, grp in panel.groupby("ticker"):
        s = grp.set_index("fiscal_year")[target]
        if s.notna().sum() >= 4:
            bt = backtest(s)
            bt["ticker"] = ticker
            all_rows.append(bt)
    if not all_rows:
        return {"error": "no firm has >=4 usable years"}
    bt = pd.concat(all_rows, ignore_index=True)

    summary = (
        bt.groupby("model")
        .agg(mae=("abs_error", "mean"), mape=("ape", "mean"), n=("ape", "count"))
        .reset_index()
        .sort_values("mape")
    )
    winner = summary.iloc[0]["model"]
    naive_mape = float(summary.loc[summary["model"] == "naive", "mape"].iloc[0])
    best_mape = float(summary.iloc[0]["mape"])
    beats_naive = bool(best_mape < naive_mape) if winner != "naive" else False

    if winner == "naive":
        verdict = (
            "No candidate beats the naive persistence baseline on annual "
            "revenue for this panel — consistent with the random-walk "
            "character of yearly top-lines over short panels. Honest "
            "conclusion: use naive point forecasts and spend the "
            "uncertainty budget on scenarios, not on model complexity."
        )
    elif beats_naive:
        verdict = (f"{winner} beats naive "
                   f"({best_mape:.2%} vs {naive_mape:.2%} MAPE) under the "
                   "pre-registered rule.")
    else:
        verdict = (f"{winner} has the lowest MAPE but does not clear the "
                   "naive bar — baseline retained.")

    return {
        "target": target,
        "summary": summary,
        "backtest": bt,
        "selected_model": winner,
        "beats_naive_baseline": beats_naive,
        "verdict": verdict,
        "selection_rule": "lowest mean MAPE; must beat naive to be 'useful'",
        "n_firms": bt["ticker"].nunique(),
        "seed_note": "models are deterministic; no randomness involved",
    }


def forecast_next(series: pd.Series, model_name: str, steps: int = 1) -> list[float]:
    s = series.dropna().sort_index()
    y = s.to_numpy(dtype=float)
    fn = MODELS[model_name]
    preds = []
    for _ in range(steps):
        p = fn(y)
        preds.append(float(p))
        y = np.append(y, p)
    return preds
