# Model Card — Revenue Forecasting

## Intended use

Point forecasts of **next-fiscal-year revenue** for the seven panel firms, used
to (a) sanity-check reported trends and (b) frame scenario discussions. **Not**
used for valuation, guidance, or automated trading.

## Models compared

| Model | Form | Assumptions |
|---|---|---|
| `naive` | ŷ(t+1) = y(t) | revenue is a random walk |
| `drift` | ŷ(t+1) = y(t) + mean(Δy) | constant average slope |
| `loglin_trend` | log y = a + b·t → exp | constant growth rate |

All three are deliberately simple: with 4–6 annual points per firm, anything
with more parameters than data invites overfitting. Complexity must *earn* its
place by beating naive.

## Evaluation protocol

- **Design:** rolling-origin backtest (expanding window), one-step ahead.
- **Unit:** firm-year origin → next fiscal year; pooled across firms.
- **Metrics:** MAE (currency units) and MAPE (%).
- **Selection rule (pre-registered):** lowest mean MAPE wins; declared
  *useful* only if it beats naive.
- **Determinism:** models contain no randomness; results are reproducible
  byte-for-byte (asserted by `test_pipeline_deterministic`).

## Results (snapshot 2026-12-16, N = 28 held-out origins)

| Model | MAE | MAPE |
|---|---|---|
| naive | ≈ 8.9e9 | **7.40 %** |
| drift | ≈ 9.5e9 | 9.01 % |
| loglin_trend | ≈ 1.6e10 | 17.31 % |

**Verdict:** no candidate beats naive → naive retained. Annual top-lines over
short panels behave close to a random walk; the marginal value of trend models
here is negative. Recommended use of the forecast budget: scenarios
(price/volume/mix shocks), not model engineering.

## Limitations

- Pooled MAPE is dominated by large firms' absolute errors; per-firm tables
  are in `forecast_eval.csv`.
- Regime breaks (TCJA, commodity shocks) are invisible to all three models.
- Backtest origins are few (n = 28); differences between naive and drift are
  within a point — treat ranking as indicative, not definitive.

## Fairness / appropriate audience

Descriptive tool for analysts and students. No individual-level data; no
fairness-sensitive decisions. Currency: USD (panel revenue in native
statement currency; SAR for GCC firms — models are fit **per firm**, so no
cross-currency leakage).
