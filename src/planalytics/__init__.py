"""planalytics — P&L profitability analytics (EDGAR + Tadawul)."""
from .load import load_panel
from .controls import run_controls
from .metrics import vertical_analysis, horizontal_analysis, ratio_table, profit_bridge
from .uncertainty import bootstrap_ci, region_comparison, margin_uncertainty_panel
from .forecast import evaluate_models

__all__ = [
    "load_panel",
    "run_controls",
    "vertical_analysis",
    "horizontal_analysis",
    "ratio_table",
    "profit_bridge",
    "bootstrap_ci",
    "region_comparison",
    "margin_uncertainty_panel",
    "evaluate_models",
]

__version__ = "1.0.0"
