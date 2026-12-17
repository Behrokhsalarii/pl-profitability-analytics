# Problem Statement

## 1. Business problem

A decision-maker (CFO, portfolio analyst, strategy team) looking at a set of
U.S. and GCC firms must answer three questions that are usually answered by
intuition or by spreadsheets with unverifiable numbers:

1. **Level** — how profitable is each firm *right now* (gross margin,
   operating margin, net margin)?
2. **Comparison** — are the observed gaps between firms/regions **real** or
   sampling noise? (A 2-margin-point gap on four annual observations is
   statistically indistinguishable from zero in most cases.)
3. **Transition** — when profit moved (e.g., Aramco's FY2024 → FY2025
   decline, or the TCJA tax shock), **which line item caused it**, and does
   the decomposition close to zero?

Wrong answers are expensive: capital allocation based on a spurious regional
gap, or an M&A thesis built on a margin bridge that does not reconcile.

## 2. Scientific problem

Formally, the pipeline estimates and tests:

- **Estimand A (level):** for firm *i* in year *t*,
  \( m_{it} = \mathrm{NI}_{it} / \mathrm{Rev}_{it} \), with a bootstrap
  confidence interval \( \mathrm{CI}_{0.95}(m_i) \) obtained by resampling the
  firm's annual observations.
- **Estimand B (region gap):** with \( \mathcal{U} \) = US firm-year margins
  and \( \mathcal{G} \) = GCC firm-year margins, test
  \( H_0: \mathcal{U} \stackrel{d}{=} \mathcal{G} \) via the two-sided
  Mann–Whitney U statistic (rank-based → invariant to currency scale, so no
  FX conversion is required). \( n < 3 \) in either group ⇒ test is not
  computed (N/A, never a silent pass).
- **Estimand C (transition):** an additive bridge
  \( \Delta\mathrm{NI} = \sum_k c_k \) where components are gross profit,
  SGA, residual operating expenses, and non-operating net — with a
  reconciliation row that must equal 0 to machine precision.
- **Estimand D (forecast):** rolling-origin backtest of three candidate
  models against a pre-registered naive baseline; selection rule fixed
  *before* looking at results (lowest mean MAPE, must beat naive).

## 3. Why real data, and what "real" means here

| Requirement | Implementation |
|---|---|
| U.S. companies | SEC **EDGAR XBRL company facts** (`companyconcept` API), annual durations 340–400 days, latest `filed` wins |
| GCC companies | **Yahoo Finance** Tadawul snapshots (`.SR` tickers) |
| Verifiability | raw JSON committed byte-for-byte + SHA-256 manifest per file |
| No invented numbers | every report cell derives from a committed snapshot; `docs/data_dictionary.md` maps each field to its source tag |
| Honest gaps | absent fields ⇒ `N/A` in controls, `required_data` in PVM (unit volumes are not disclosed → decomposition is declared infeasible rather than fabricated) |

## 4. Decision mapping (analysis → action)

| Finding | Decision it supports |
|---|---|
| Controls all PASS | ratios may be trusted downstream; otherwise pipeline exits non-zero and blocks the report |
| Region gap p ≈ 0.86 (not significant) | do **not** justify regional strategy on margin level differences; look at cost structure instead |
| Naive forecast wins | budget for scenario analysis (price/volume shocks), not for model engineering |
| Bridge residual = 0 | transition explanations are arithmetically complete; a non-zero residual would force re-opening the data |
| Annotated TCJA events | tax-rate outliers are known one-offs; exclude from run-rate earnings adjustments |

## 5. Research questions (pre-registered)

- **RQ1.** Do the 20 integrity/plausibility controls pass on the assembled
  panel? *(Gate: report is only generated if yes.)*
- **RQ2.** What are the latest-year margins per firm, with bootstrap CIs?
- **RQ3.** Is the US–GCC net-margin gap statistically significant at
  α = 0.05 (Mann–Whitney)?
- **RQ4.** Which forecast model wins the rolling-origin backtest under the
  pre-registered rule?
- **RQ5.** Does each firm's profit bridge reconcile to zero?

## 6. Scope and non-goals

- **In scope:** descriptive + inferential analysis of *reported* P&L lines;
  data-quality gating; honest model comparison; reproducibility.
- **Out of scope:** FX-normalized cross-currency level comparison (would
  require a rate policy that is deliberately not smuggled in); price-volume
  decomposition (requires unit volumes that are not disclosed → declared
  infeasible); causal claims about management quality (observational data
  cannot support them).
