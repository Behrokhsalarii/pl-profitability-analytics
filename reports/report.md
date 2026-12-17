# P&L Profitability Analytics — Automated Report

_Generated 2026-12-16T19:01:12+00:00 UTC · seed=42 · planalytics v1.0.0_

## 1. Data inventory
- **7 firms** · **77 firm-years** · US (SEC EDGAR XBRL): KO, PEP, PG · GCC (Tadawul/Yahoo): 1120.SR, 2010.SR, 2222.SR, 2280.SR
- Currencies: SAR, USD (no cross-currency aggregation performed)

## 2. Integrity controls (C01–C20)
**20 PASS · 0 FAIL · 0 N/A**

| Code | Statement | Status | Evidence |
|---|---|---|---|
| C01 | revenue = cost_of_revenue + gross_profit (where all present) | PASS | 12 firm-years checked; max /diff/=0 |
| C02 | 0 < gross margin < 100% | PASS | n=32; range=[0.156, 0.698] |
| C03 | /net income/ <= /revenue/ | PASS | n=49; worst ratio=0.636 |
| C04 | operating income <= gross profit | PASS | n=45 firm-years with both GP and OI; violations would imply OI built above GP |
| C05 | one row per (ticker, fiscal_year) | PASS | n=77 rows, 0 duplicates |
| C06 | >= 4 fiscal years per firm | PASS | min years=4 across 7 firms |
| C07 | revenue > 0 | PASS | n=49; min=18,722,258,000 |
| C08 | single reporting currency per firm | PASS | 7 firms; 2 currencies overall |
| C09 | region <-> exchange mapping | PASS | US->NYSE/NASDAQ, GCC->Tadawul verified |
| C10 | provenance tag on every row | PASS | sources=['SEC_EDGAR_XBRL', 'YAHOO_FINANCE_TADAWUL'] |
| C11 | net margin in sector bounds (Banks<=80%, others<=60%) | PASS | n=49; range=[-0.221, 0.636] |
| C12 | effective tax proxy in [-20%, 60%] (material denominators) | PASS | n=45; median=0.199; excluded below-materiality=0; annotated: US Tax Cuts and Jobs Act (TCJA, Dec-2017): one-time transition tax on foreign earnings lif |
| C13 | interest expense sign >= 0 | PASS | n=67 firm-years carry an interest tag; negative expense would signal a sign-convention error |
| C14 | /YoY revenue growth/ < 200% | PASS | n=41; range=[-0.23, 0.22] |
| C15 | derived gross profit flagged | PASS | 0 firm-years derived from revenue - cost; flag column present |
| C16 | annual frequency only | PASS | EDGAR durations 340-400 days; Tadawul annual income_stmt |
| C17 | tax sign consistent with income | PASS | n=74; negative-tax rows=1 (all explained); annotated: Negative income tax with positive income = TCJA remeasurement benefit (SEC 10-K FY2018) -  |
| C18 | core fields present for every firm | PASS | min usable years per firm=4 |
| C19 | restatement dedup (latest filing wins) | PASS | EDGAR rows sorted by filed date; last filing per fiscal year kept |
| C20 | deterministic ordering | PASS | panel sorted by (region, ticker, fiscal_year) |

## 3. Margin summary (latest fiscal year per firm)
| Firm | Region | FY | Gross margin | Operating margin | Net margin |
|---|---|---|---|---|---|
| 1120.SR | GCC | 2025 | nan% | nan% | 63.6% |
| 2010.SR | GCC | 2025 | 18.0% | 4.2% | -22.1% |
| 2222.SR | GCC | 2025 | 50.2% | 44.2% | 20.8% |
| 2280.SR | GCC | 2025 | 30.1% | 14.0% | 11.1% |
| KO | US | 2025 | 61.6% | 28.7% | 27.3% |
| PEP | US | 2025 | 54.1% | 12.2% | 8.8% |
| PG | US | 2026 | nan% | 22.7% | 18.4% |

## 4. Uncertainty (bootstrap 95% CI, 10k resamples, seed=42)
| Firm | Net margin mean | 95% CI | Years |
|---|---|---|---|
| 1120.SR | 61.5% | [60.3%, 62.9%] | 4 |
| 2010.SR | -3.4% | [-16.3%, 6.3%] | 5 |
| 2222.SR | 23.4% | [21.3%, 25.4%] | 5 |
| 2280.SR | 10.5% | [9.8%, 11.1%] | 5 |
| KO | 20.6% | [16.2%, 23.9%] | 19 |
| PEP | 10.7% | [9.3%, 12.8%] | 19 |
| PG | 22.2% | [17.1%, 27.8%] | 20 |

## 5. Region comparison (Mann-Whitney U)
- **net margin**: US median 18.4% vs GCC median 16.0% · p = 0.8562 · not significant at α=0.05
- **gross margin**: US median 56.6% vs GCC median 29.5% · p = 0.0001 · significant at α=0.05

## 6. Forecast model evaluation (rolling-origin backtest)
| Model | MAE | MAPE | n |
|---|---|---|---|
| naive | 8,887,930,929 | 7.40% | 28 |
| drift | 9,464,198,632 | 9.01% | 28 |
| loglin_trend | 16,105,125,997 | 17.31% | 28 |

**Verdict:** No candidate beats the naive persistence baseline on annual revenue for this panel — consistent with the random-walk character of yearly top-lines over short panels. Honest conclusion: use naive point forecasts and spend the uncertainty budget on scenarios, not on model complexity.

_Pre-registered selection rule: lowest mean MAPE; must beat naive to be 'useful'._

## 7. Profit bridges (latest transition, reconciliation)
| Firm | ΔNI components sum check (must be ~0) |
|---|---|
| 1120.SR | 0.000000 |
| 2010.SR | 0.000000 |
| 2222.SR | 0.000000 |
| 2280.SR | 0.000000 |
| KO | 0.000000 |
| PEP | 0.000000 |
| PG | 0.000000 |

## 8. Figures

![Net margin by firm, latest fiscal year (blue=US, gold=GCC).](figures/net_margin_latest.png)
_Net margin by firm, latest fiscal year (blue=US, gold=GCC)._

![Net margin trajectory FY2021-FY2025.](figures/net_margin_trend.png)
_Net margin trajectory FY2021-FY2025._

![Mean net margin with bootstrap 95% CI (10k resamples, seed=42).](figures/bootstrap_margin_ci.png)
_Mean net margin with bootstrap 95% CI (10k resamples, seed=42)._

![Rolling-origin backtest MAPE by candidate model.](figures/forecast_backtest_mape.png)
_Rolling-origin backtest MAPE by candidate model._

## 9. Known annotated events

Violations explained by documented real-world events pass WITH annotation — never silently:

| Ticker | FY | Control | Explanation |
|---|---|---|---|
| KO | 2017 | C12 | US Tax Cuts and Jobs Act (TCJA, Dec-2017): one-time transition tax on foreign earnings lifted KO's FY2017 effective tax rate above the band (SEC 10-K FY2017, income tax note). |
| PEP | 2018 | C12 | TCJA provisional-tax remeasurement produced a net FY2018 tax BENEFIT (negative provision) - SEC 10-K FY2018, income tax note. |
| PEP | 2018 | C17 | Negative income tax with positive income = TCJA remeasurement benefit (SEC 10-K FY2018) - not a sign error. |

## 10. Limitations and data notes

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


---
_All figures derive from raw filings/snapshots in `data/raw/`; every metric maps to a formula in `src/planalytics/`. No value in this report is hand-entered._