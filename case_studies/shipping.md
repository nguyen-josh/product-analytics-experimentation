# Free shipping | A sales lift with a negative return

**Reject the universal subsidy in this synthetic store.** Revenue rose $1.16 per visitor while contribution fell $1.16. The offer also paid for orders that customers would have placed anyway.

## Decision and test

Suppose a retailer wants more visitors to buy without destroying margin. Randomize at arrival, before product views. The simulation assigns 25,011 control and 24,989 offer customers, with four weeks of enrollment and 14 days of follow-up each. The planning model combines zero purchases, repeated visits, price sensitivity and skewed orders. Baseline control conversion in this run is 14.53%. These behaviors are model inputs and simulated outcomes only.

Test the difference in mean contribution per assigned visitor, two-sided at 5%, using Welch inference. A 35% contribution margin applies to nonreturned merchandise. Deduct $8 per treated order even if returned. Require a gain and lower confidence bound of at least $0.10 per customer, and exclude a return-rate increase above 3 percentage points. No sample ratio flag (p = .922) or ledger failure occurred. All customers enter the analysis. Ratio uncertainty uses customer linearization.

![Synthetic order economics](../docs/figures/shipping.svg)

| Metric | Control | Free shipping | Difference and 95% interval |
|---|---:|---:|---:|
| Contribution / visitor | $5.42 | $4.27 | −$1.16 [−1.47, −0.84] |
| Conversion | 14.53% | 15.74% | +1.22 pp [0.59, 1.85] |
| Revenue / visitor | $16.96 | $18.12 | +$1.16 [0.15, 2.17] |
| Average order value | $102.99 | $101.02 | −$1.97 [−5.38, 1.43] |
| Returned orders / orders | 8.79% | 10.04% | +1.25 pp [0.02, 2.48] |

## What would change the decision?

At an illustrative 10,000 comparable visitors the estimated loss is $11,563 before fixed expenses. Even with a passing return guardrail, the profit interval is entirely negative. The true simulated expected loss is $0.91 per visitor.

Run `make validate` for 81 scenarios in `reports/sensitivity.csv`. At the same response, margin and return risk, a $5 subsidy yields −$0.62 per visitor and a $2 subsidy yields −$0.08 [−0.41, 0.25]. A more optimistic $2 subsidy with 50% margin, a 12-point base checkout lift and no extra return risk gives +$0.72 [0.24, 1.21]. These are correlated scenarios, not independent experiments.

Pilot a basket threshold or lower subsidy only after modeling cost by destination. Track late returns and fulfillment expense. The simulator omits acquisition changes, stock depletion and long-term effects.
