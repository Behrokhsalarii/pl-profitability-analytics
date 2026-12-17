# P&L Profitability Analytics

**End-to-end profitability analysis pipeline for real U.S. (SEC EDGAR) and GCC
(Tadawul) companies — with integrity controls, uncertainty quantification, and
pre-registered model evaluation.**

> **Decision question.** *Are these firms more profitable than peers, is the
> gap real (not noise), and what happens to profit when the economy or an
> acquisition hits?* This repository answers that question with a reproducible
> pipeline instead of hand-made spreadsheets.

---

## Why this exists (business linkage)

Profitability questions in real companies are decided with three layers of
evidence, usually missing from student/executive analyses:

1. **Is the data even right?** — an identity that does not hold (revenue ≠
   cost + gross profit) silently poisons every downstream ratio.
2. **Is the gap statistically real?** — a 2-point margin gap on 4 observations
   is noise, not strategy.
3. **Is the model honest?** — a fancy forecaster that cannot beat "tomorrow
   equals today" is complexity without value.

This pipeline implements all three layers as code, runs them on **real
filings**, and fails loudly (non-zero exit) when controls fail.

## What you get

| Output | Where | Description |
|---|---|---|
| Automated report | [`reports/report.md`](reports/report.md) | 10 sections: inventory → controls → margins → uncertainty → region test → model eval → bridges → figures → annotated events → limitations |
| Ratio panel | `data/processed/ratios.csv` | 77 firm-years × ratios with formulas |
| Controls | `data/processed/controls.csv` | 20 checks, each PASS / FAIL / N-A with evidence |
| Uncertainty | `data/processed/margin_uncertainty.csv` | bootstrap 95% CIs, seed=42 |
| Backtest | `data/processed/forecast_eval.csv` | naive vs drift vs log-linear, rolling-origin |
| Bridges | `data/processed/bridges.csv` | additive ΔNetIncome decompositions, reconciliation ≈ 0 |
| Figures | `reports/figures/*.png` | four deterministic charts |

## The seven real companies

| Ticker | Company | Region | Sector | Source |
|---|---|---|---|---|
| KO | The Coca-Cola Company | US | Consumer Defensive | SEC EDGAR XBRL |
| PEP | PepsiCo, Inc. | US | Consumer Defensive | SEC EDGAR XBRL |
| PG | The Procter & Gamble Company | US | Consumer Defensive | SEC EDGAR XBRL |
| 2222.SR | Saudi Aramco | GCC | Energy | Yahoo Finance (Tadawul) |
| 1120.SR | Al Rajhi Bank | GCC | Banks | Yahoo Finance (Tadawul) |
| 2010.SR | SABIC | GCC | Chemicals | Yahoo Finance (Tadawul) |
| 2280.SR | Almarai Company | GCC | Food & Beverage | Yahoo Finance (Tadawul) |

Raw snapshots are committed byte-for-byte with **SHA-256 manifests**
(`data/raw/*_manifest.json`) so every downstream number is traceable to an
exact retrieval.

## Quickstart (3 commands)

```bash
pip install -r requirements.txt
python scripts/run_pipeline.py    # fetch (already snapshotted) → analyze → report
python -m pytest tests/ -q        # 27 tests, offline, deterministic
```

Re-fetch latest data (network required):

```bash
python scripts/fetch_data.py      # rewrites data/raw/ + manifests
```

## Pipeline architecture

```
scripts/fetch_data.py ──► data/raw/*.json (+ SHA-256 manifests)
        │
        ▼
scripts/run_pipeline.py
        ├── planalytics.load        panel assembly (77 firm-years, 7 firms)
        ├── planalytics.controls    C01–C20 integrity + plausibility gates
        ├── planalytics.metrics     vertical analysis, ratios, profit bridge
        ├── planalytics.uncertainty bootstrap CIs, Mann-Whitney region tests
        └── planalytics.forecast    naive/drift/log-linear rolling backtest
                │
                ▼
        data/processed/*.csv  +  reports/report.md  +  reports/figures/*.png
```

**Design rules (pre-registered, documented in
[`docs/methodology.md`](docs/methodology.md)):**

- Controls return `N/A` (not PASS) when required data is absent — absence of
  evidence never passes as evidence of absence.
- Known real-world events (e.g., US Tax Cuts and Jobs Act 2017/2018) are
  annotated in `KNOWN_EVENTS` and pass **with** annotation, never silently.
- Forecast selection rule fixed in advance: *lowest mean MAPE, must beat
  naive*; if naive wins, we say so.
- Bootstrap: 10,000 resamples, `seed=42`; tests: `n < 3 → N/A`.
- USD and SAR are never mixed — no FX conversion, so cross-region inference is
  rank-based within-firm ratios only.

## Documentation

| Doc | Contents |
|---|---|
| [`docs/problem_statement.md`](docs/problem_statement.md) | Scientific + business problem, decision mapping, research questions |
| [`docs/methodology.md`](docs/methodology.md) | Experiment design, control catalogue, statistical procedure, forecast protocol |
| [`docs/data_dictionary.md`](docs/data_dictionary.md) | Every field, units, sources, known annotated events |
| [`docs/model_card.md`](docs/model_card.md) | Forecast models, evaluation, honest verdict |
| [`docs/reproducibility.md`](docs/reproducibility.md) | Environment, seeds, determinism guarantees, CI |

## Headline findings (seed=42, snapshot 2026-12-16)

- **Controls: 20 PASS / 0 FAIL / 0 N-A** on 77 firm-years.
- **Profit bridges reconcile exactly** (max |residual| = 0.000000) for all
  7 firms via the adaptive GP→OI→single-step path selection.
- **Region gap is not significant**: US vs GCC net margins Mann-Whitney
  p ≈ 0.86 — the pipeline refuses to manufacture a headline.
- **Naive persistence wins the backtest** (MAPE ≈ 7.4 % vs 9.0 % drift vs
  17.3 % log-linear): annual top-lines over short panels behave close to a
  random walk. The honest action is scenario planning, not model complexity.

## Project layout

```
├── README.md                  ← you are here
├── docs/                      problem · methodology · data · model · repro
├── scripts/                   fetch_data.py · run_pipeline.py · make_figures.py
├── src/planalytics/           load · controls · metrics · uncertainty · forecast
├── tests/                     pytest suite (27 tests, offline)
├── data/raw/                  immutable snapshots + SHA-256 manifests
├── data/processed/            generated analysis artifacts
├── reports/                   report.md + figures/
└── .github/workflows/ci.yml   lint + tests + full pipeline on push
```

## License

MIT — see [LICENSE](LICENSE).

## Citing

```bibtex
@software{planalytics2026,
  title  = {P&L Profitability Analytics: US-GCC real-data pipeline},
  year   = {2026},
  note   = {SEC EDGAR XBRL + Yahoo Finance snapshots with SHA-256 provenance}
}
```
