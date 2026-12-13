# When can we trust the estimates?

Run `make validate`. The default seed 703 produces 400 independent trials per design in `reports/validation.csv`. The lab displays Monte Carlo Wilson intervals for rejection rates. The table below reports unadjusted conversion. Rates are fractions of trials. A/A means no causal change. Broken cases intentionally bypass decision checks to measure the consequences.

| Design | Customers | True change | Rejection | 95% MC interval | Coverage | Bias |
|---|---:|---:|---:|---:|---:|---:|
| A/A | 2,500 | 0 pp | 5.25% | 3.46–7.89% | 94.75% | −0.05 pp |
| Small | 1,000 | +3 pp | 21.75% | 17.99–26.05% | 96.25% | −0.09 pp |
| Planned | 4,804 | +3 pp | 80.00% | 75.80–83.63% | 91.75% | +0.04 pp |
| Large | 8,000 | +3 pp | 95.25% | 92.70–96.94% | 95.00% | −0.03 pp |
| Confounded assignment | 2,500 | 0 pp | 100% | 99.05–100% | 0% | +12.26 pp |
| Lost treatment purchases | 2,500 | 0 pp | 79.50% | 75.27–83.17% | 20.50% | −3.73 pp |

The planned case's 91.75% coverage warranted a second check. An independent 5,000-run marginal Bernoulli replication (seed 8311, `calibration.json`) gave **95.28% coverage** (Monte Carlo SE 0.30 percentage points) and **80.82% power** (79.71–81.89%). The initial discrepancy did not persist. The design assumes 15% baseline, 18% treatment, equal randomization, 5% two-sided testing. Cases with different history strength or spending variance preserve these marginal rates when their specified baseline and lift are the same.

## Stress tests and recovery

The fast generator draws equally probable high/low risk with conditional control probabilities p ± 0.85p, then adds an absolute treatment effect. A noisy pre-period proxy is correlated with risk. Spend is zero for nonbuyers and lognormal with conditional mean $75 for buyers. Root mean squared error combines sampling variation and bias. Bias SE is across-trial SD divided by the square root of repetitions. Coverage counts intervals containing the population contrast. No inference uses oracle inputs.

- With strong history, CUPED reduced conversion estimator variance by 10.0% and increased power from 49.5% to 55.25%. With unrelated history, reduction was 0.29% and power unchanged. With confounding, adjusted bias was still +4.45 pp.
- Allocation checks detected all 400 trials with 60/40 allocation against a 50/50 plan, yet none of the confounded runs. Losing 25% of treatment purchases created a substantial negative estimate even with balanced counts.
- Increasing log-spend SD from 0.75 (strong-history scenario) to 1.6 raised unadjusted revenue RMSE from $1.54 to $4.05 at 2,500 customers. Heavy tails reduced power to 9.75%. The lab also varies baseline and lift.
- In 100 independent full behavioral simulations with 1,800 eligible checkouts each (seeds 907–1006), unadjusted conversion error averaged +0.059 pp (MC SE 0.250 pp) and coverage was 94%. Revenue error averaged +$0.445 (MC SE $0.421), with 95% coverage. CUPED reduced mean revenue interval width from $16.60 to $15.55. See `recovery.csv` for expected and realized benchmarks.

These diagnostics characterize specific data generators. Validation under a clean generator cannot certify a live implementation. Vary repetitions with `python -m analytics_lab validate --reps 1000`. Different repetition counts change later random streams.
