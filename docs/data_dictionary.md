# Data Dictionary

## 1. Panel (`data/processed/ratios.csv` and `panel` frame)

| Field | Type | Unit | Source |
|---|---|---|---|
| `ticker` | str | — | exchange symbol (`.SR` = Tadawul) |
| `name` | str | — | verified company identity (see §3) |
| `region` | enum | `US` / `GCC` | assignment in `load.py` |
| `currency` | enum | `USD` / `SAR` | filing statement currency — **never converted** |
| `sector` | str | — | GICS-like label (Consumer Defensive, Energy, Banks, Chemicals, Food & Beverage) |
| `fiscal_year` | int | FY | annual period end year |
| `revenue` | float | currency units | EDGAR: `RevenueFromContractWithCustomerExcludingAssessedTax` → `Revenues` → `SalesRevenueNet` → `SalesRevenueGoodsNet` → `SalesRevenueServicesNet` (first hit wins); Yahoo: `Operating Revenue` |
| `cost_of_revenue` | float | currency | EDGAR `CostOfGoodsAndServices` / `CostOfRevenue`; Yahoo `Cost Of Revenue` |
| `gross_profit` | float | currency | EDGAR `GrossProfit`; Yahoo `Gross Profit` |
| `sga` | float | currency (expense, ≥0) | `SellingGeneralAndAdministration` |
| `operating_income` | float | currency | `OperatingIncomeLoss` / `Operating Income` |
| `interest_expense` | float | currency (≥0) | `InterestExpense` / `Interest Expense` |
| `income_tax` | float | currency (can be negative = benefit) | `IncomeTaxExpenseBenefit` / `Tax Provision` |
| `net_income` | float currency | `NetIncomeLoss` / `Net Income` |
| `source` | enum | — | `SEC_EDGAR_XBRL` or `YAHOO_FINANCE_TADAWUL` |

Derived (in `metrics.py`, formulas attached row-wise in `formulas` column):

| Field | Formula |
|---|---|
| `gross_margin` | (revenue − cost_of_revenue) / revenue, or gross_profit/revenue when GP present |
| `operating_margin` | operating_income / revenue |
| `net_margin` | net_income / revenue |
| `sga_pct` | sga / revenue |
| `interest_cover` | operating_income / interest_expense |
| `effective_tax` | income_tax / (operating_income − interest_expense), material denominators only |
| `vertical_*_pct` | each line / revenue × 100 |

## 2. Raw snapshots (`data/raw/`)

| File | Source | Manifest |
|---|---|---|
| `us_<ticker>_<tag>.json` | `https://data.sec.gov/api/xbrl/companyconcept/CIK{cik}/us-gaap/{tag}.json` | `us_edgar_manifest.json` |
| `sa_<ticker>.json` | Yahoo Finance `yfinance` income statement (Tadawul `.SR`) | `sa_yahoo_manifest.json` |

Manifests record `file, bytes, sha256, retrieved_at, source, url` per entry.
Snapshots are immutable: re-fetching rewrites them visibly in git history.

## 3. Ticker identity (verified against exchange/company profiles)

| Ticker | Company | Verification |
|---|---|---|
| KO | The Coca-Cola Company | SEC CIK 0000021344 |
| PEP | PepsiCo, Inc. | SEC CIK 0000077476 |
| PG | The Procter & Gamble Company | SEC CIK 0000080424 |
| 2222.SR | Saudi Arabian Oil Company (Saudi Aramco) | Tadawul profile |
| 1120.SR | Al Rajhi Banking and Investment Corporation | Tadawul:1120 company profile (stockanalysis.com/quote/tadawul/1120) |
| 2010.SR | Saudi Basic Industries Corporation (SABIC) | Tadawul:2010, ISIN SA0007879121 |
| 2280.SR | Almarai Company | Tadawul:2280; FY2024 revenue SAR 20,979,512k matches Yahoo snapshot exactly |

> A prior draft mislabeled 1120/2010/2280; the regression test
> `test_ticker_identity_not_mislabeled` now pins the correct mapping.

## 4. Known annotated events (`planalytics.controls.KNOWN_EVENTS`)

| Key | Event | Evidence |
|---|---|---|
| (KO, 2017, C12) | US Tax Cuts and Jobs Act: one-time transition tax on foreign earnings → effective rate above the normal band | SEC 10-K FY2017, income tax note |
| (PEP, 2018, C12) | TCJA provisional-tax remeasurement → net tax **benefit** (negative provision) | SEC 10-K FY2018, income tax note |
| (PEP, 2018, C17) | Negative income tax with positive income = TCJA benefit, not a sign error | SEC 10-K FY2018 |

A violation matching a key passes **with the explanation embedded in the
control evidence**; unmatched violations FAIL the pipeline.

## 5. Field gaps declared (never imputed)

| Gap | Handling |
|---|---|
| PG has no `GrossProfit`/`CostOfRevenue` XBRL facts | C01/C02 → N/A for PG; bridge uses Path B (OI-based) |
| Al Rajhi (bank) has no gross profit (IFRS bank P&L) | operating-company controls → N/A; C11 uses bank-specific bound (80 %) |
| Unit volumes for price-volume-mix | not disclosed → PVM decomposition returns `required_data` and is declared **infeasible**; no fabricated split |
| Interest expense missing for recent PG years | folded into `nonOp` component of Path B bridge |
