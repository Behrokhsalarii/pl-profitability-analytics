# Reproducibility

## One-command reproduction

```bash
pip install -r requirements.txt
python scripts/run_pipeline.py     # exit 0 ⇔ all 20 controls PASS
python -m pytest tests/ -q         # 27 tests, offline
```

Expected console output (seed=42, committed snapshots):

```
[1/6] panel: 77 firm-years, 7 firms, 2 regions
[2/6] controls: 20 PASS / 0 FAIL / 0 N-A
[3/6] metrics: 77 firm-year ratio rows
[4/6] uncertainty: bootstrap CIs + 2 Mann-Whitney tests (net margin p≈0.856)
[5/6] forecast: winner=naive (beats naive: False)
[6/6] bridges: 7 firms; max |reconciliation|=0.000000
```

## Determinism guarantees

| Source of randomness | Control |
|---|---|
| Bootstrap resampling | `seed=42` constant in `uncertainty.py`; test asserts identical reruns |
| Forecast models | deterministic OLS / last-value — no RNG |
| Fetch | network-dependent **by design**; committed snapshots + SHA-256 manifests decouple analysis from network |
| Figure rendering | Agg backend; no interactive state |

## Environment

- Python ≥ 3.10
- Pinned in `requirements.txt` (pandas, numpy, scipy, matplotlib, yfinance,
  requests, pytest)
- OS-independent; no compiled extensions beyond wheels

## Provenance chain

```
data/raw/*.json (byte-exact) ──sha256──► manifest JSON
        │
        ▼
panel (77 firm-years) ──► controls C01–C20 ──► ratios / uncertainty / backtest
        │                                              │
        └──────────────────────────────────────────────┴──► reports/report.md
```

Every number in the report is produced by code from `src/planalytics/`; none
are hand-entered. Re-running on the same snapshots yields identical CSVs
(verified by `test_pipeline_deterministic`).

## Continuous integration

`.github/workflows/ci.yml` runs on every push/PR:

1. checkout → setup Python 3.11 → `pip install -r requirements.txt`
2. `python -m pytest tests/ -q` (offline, uses committed snapshots)
3. `python scripts/run_pipeline.py` (fails the build if any control FAILs)

## Data refresh policy

- Snapshots are **immutable artifacts**: re-running `fetch_data.py` creates a
  visible diff (values + manifest hashes) that must be reviewed like code.
- If a company restates prior years, the new snapshot changes the affected
  rows only; controls re-run over the full panel before the report regenerates.
