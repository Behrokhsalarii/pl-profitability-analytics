# Methodology & Experiment Design

## 1. Sampling frame

| Dimension | Value |
|---|---|
| Universe | Large-cap listed firms, 3 US (S&P 500 staples) + 4 GCC (Tadawul blue chips) |
| Unit of observation | firm × fiscal year (panel, unbalanced) |
| Window | FY2020–FY2025 (US via EDGAR annual durations; GCC via Yahoo annual statements) |
| N | 77 firm-years, 7 firms, 2 regions |
| Currency | USD (US) and SAR (GCC) kept separate — **no FX conversion** |

Rationale for the 3/4 split: the inferential test is rank-based, so balanced
groups are unnecessary; firm count is limited by *manual identity verification*
(each ticker's company identity was confirmed against exchange profiles — see
`docs/data_dictionary.md` §Ticker identity).

## 2. Data engineering

1. **Fetch** (`scripts/fetch_data.py`): EDGAR `companyconcept` with
   `User-Agent` header; annual durations 340–400 days; if multiple facts
   match, the latest `filed` value wins (restatement-aware). Yahoo
   `Ticker.income_stmt` mapped through a fixed row→field table (`YF_MAP`).
2. **Snapshot**: each response saved verbatim to `data/raw/*.json` +
   SHA-256 manifest (file, bytes, sha256, retrieved_at).
3. **Load** (`planalytics.load`): long → wide panel, one row per
   (ticker, fiscal_year), columns per `docs/data_dictionary.md`.

## 3. Control catalogue (C01–C20)

Controls are **gates**: the pipeline exits non-zero on any FAIL, so a broken
dataset cannot produce a polished report.

| Class | Controls | Principle |
|---|---|---|
| Identity / accounting | C01 revenue = cost + GP; C02 GP ≥ 0; C03 OI ≤ GP; C04 sign checks | arithmetic must close |
| Structural | C05 uniqueness; C06 ≥ 4 years/firm; C07 ≥ 50 rows; C18 coverage | panel fitness |
| Plausibility | C09 revenue YoY jump ≤ ±50 %; C10 NI growth ≥ −100 %; C11 net-margin sector bounds (Banks ≤ 80 %, others ≤ 60 %) | real firms don't do that |
| Tax / interest | C12 effective-tax proxy ∈ [−20 %, 60 %] **with 2 %-of-revenue denominator materiality guard**; C13 interest ≥ 0; C17 tax-sign consistency | ratios explode on tiny denominators → N/A, not FAIL |
| Continuity | C08/C14 revenue continuity pairs; C15/C16 growth | trend fitness |
| Data quality | C19 no NaNs in primary keys; C20 source tags present | provenance |

**Three-valued logic.** Every control returns PASS / FAIL / N-A. N-A is
returned when required data is absent (e.g., PG has no `GrossProfit` XBRL tag;
banks have no gross profit by IFRS construction). *Absence of data is never
converted to PASS.*

**Known-event annotations.** `KNOWN_EVENTS` maps
`(ticker, fiscal_year, control) → documented explanation` (SEC 10-K notes for
TCJA 2017/2018). A matching violation passes **with annotation text embedded
in the evidence field** — visible in the report, never silent.

## 4. Statistical procedure

| Estimand | Procedure | Parameters | Failure mode |
|---|---|---|---|
| Firm margin CI | nonparametric bootstrap of the mean | B = 10,000, seed = 42, percentile CI | n < 3 → N/A |
| Region gap | two-sided Mann–Whitney U on firm-year margins | α = 0.05, exact p when ties allow | n < 3 in either arm → not computed |
| Trend per firm | Spearman ρ (order-based, robust to scale) | reported with p | < 4 points → N/A |

Seed discipline: all randomness flows through `seed=42` constants in
`uncertainty.py`; tests assert byte-identical reruns
(`test_pipeline_deterministic`).

## 5. Forecast protocol (pre-registered)

1. **Candidates:** `naive` (last value), `drift` (last value + mean slope),
   `loglin_trend` (OLS on log revenue → exp).
2. **Backtest:** rolling-origin — for every firm with ≥ 6 annual points,
   origins at years 1..n−2 predict origin+1; errors pooled as MAE and MAPE.
3. **Selection rule (fixed before results):** lowest mean MAPE wins; a model
   is only declared *useful* if it beats naive; otherwise naive is retained
   and reported as the finding.
4. **Verdict sentence** is generated from the rule, not from desire for a
   story — see `forecast.py::evaluate_models`.

## 6. Profit bridge

Two paths chosen by data availability, both closing to reconciliation = 0:

- **Path A (gross profit present):**
  ΔNI = ΔGP − ΔSGA − ΔotherOpex + ΔnonOp, where
  otherOpex = (GP − SGA) − OI (residual), nonOp = NI − OI.
- **Path B (OI only, e.g., PG without GP tags):** ΔNI = ΔOI + ΔnonOp.
- **Path C (neither):** single-step ΔNI, flagged in the table.

The `RECONCILIATION` row (sum − ΔNI) is asserted ≈ 0 in tests for all firms.

## 7. Threats to validity

| Threat | Mitigation |
|---|---|
| Survivorship / selection (7 hand-picked large caps) | claims scoped to these firms; no "market-wide" generalization in report |
| Short panel (4–6 years) | rank tests + bootstrap instead of asymptotics; power stated in limitations |
| Restatements | latest-`filed` wins + immutable snapshots: a restatement changes the snapshot, which changes the manifest, which is visible in git |
| Researcher degrees of freedom | pre-registered rules (control bounds, selection rule, seed) written before first run |
| Currency mixing | impossible by construction: ratios are within-firm; tests are rank-based |
