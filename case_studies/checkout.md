# Checkout | Should we shorten the form?

**Audit the historical funnel first. Test a shorter checkout across devices.** In the real GA4 extract, 2,248 of 5,325 ordered checkout entries fail to reach the shipping step. Tracking gaps make that figure an unreliable measure of actual abandonment. A separate synthetic experiment shows how to decide on rollout once measurement is trustworthy.

## Where the store loses visibility

The [public GA4 session extract](../docs/data.md) spans 1 November 2020 through 31 January 2021. It contains 360,129 sessions from 270,154 pseudonymous users. A closed session funnel requires a recorded start and all intermediate steps in order. The first row excludes 5,272 sessions without that start. Each subsequent denominator is the prior row.

| Step | Sessions | Advanced from prior step | Lost since prior step |
|---|---:|---:|---:|
| Start | 354,857 | — | — |
| View product | 75,264 | 21.2% | 279,593 |
| Add to cart | 14,892 | 19.8% | 60,372 |
| Enter checkout | 5,325 | 35.8% | 9,567 |
| Shipping details | 3,077 | 57.8% | 2,248 |
| Payment details | 2,411 | 78.4% | 666 |
| Purchase | 1,776 | 73.7% | 635 |

Product view to cart has the largest proportional loss. Checkout to shipping is the largest remaining leak after checkout entry. Shipping details are a plausible intervention point because a team can simplify required fields before asking for payment. First reconcile the 3,072 purchasing sessions outside this complete path. Eighteen days have no observed cart step in the closed funnel. On 31 January there are 19 orders and zero recorded revenue. Investigate tag coverage, alternative checkout paths and obfuscation before using recorded losses in a business forecast.

| Slice | Entries | Completed path | Completion |
|---|---:|---:|---:|
| Desktop | 3,061 | 1,009 | 33.0% |
| Mobile | 2,152 | 731 | 34.0% |
| Tablet | 112 | 36 | 32.1% |
| First session number | 2,615 | 691 | 26.4% |
| Returning | 2,710 | 1,085 | 40.0% |
| Organic search | 1,439 | 450 | 31.3% |
| Referral | 567 | 225 | 39.7% |

The larger gap is by prior visit status. A returning shopper might know the form or have greater intent. First-touch attribution is obfuscated in 119,526 sessions. Neither device nor channel is randomly assigned. Start with an all-device trial and predefine an interaction by prior visits. Do not treat session number one as verified acquisition.

## Experiment design • independent synthetic population

Suppose a team removes optional fields and keeps the current form for control. In a **separate simulator**, identify customers when they first reach checkout, then randomize 1:1 before rendering the form. Eligibility cannot be influenced by the form. The primary outcome is completing that checkout. Follow the customer for 14 days for gross revenue, order value, returns and contribution. Additional visits share the original assignment. There is no linkage to Google customers.

The planning baseline of 49% is a simulation assumption. A two-sided 5% score test with 80% power to detect a two-percentage-point difference needs 19,620 assignments. At an assumed 1,200 eligible customers per day, that is 17 enrollment days plus follow-up. The seeded run assigns 24,000 over three weeks. Test zero difference at a fixed endpoint. Require a 1.5-point estimated gain, a positive lower bound, contribution lower bound of at least $0.10 per customer and a 95% interval excluding a drop in average order value greater than $5.

## What the randomized run showed

There were 12,035 control and 11,965 treatment customers. Allocation p = .651. Absolute standardized baseline differences were below .034. Ledger and timing checks passed. Compare proportions using a Newcombe interval and dollar means using Welch intervals. Customer-level ratio linearization accounts for repeat purchases in the order-value guardrail.

| Outcome | Control | Short form | Difference and 95% interval |
|---|---:|---:|---:|
| Index completion | 48.92% | 53.85% | +4.93 pp [3.67, 6.19] |
| Revenue / customer | $54.65 | $60.15 | +$5.51 [3.24, 7.77] |
| Contribution / customer | $20.27 | $22.27 | +$2.00 [1.13, 2.88] |
| Average order value | $96.25 | $96.05 | −$0.20 [−2.75, 2.35] |

![Synthetic checkout completion intervals](../docs/figures/checkout.svg)

Completion improved by 10.1% relative to control (two-sided p below .001). The simulator's expected increment was 4.69 pp and the paired realized increment was 4.60 pp. Both are inside the estimated interval. The exploratory device differences reflect the programmed response. A separate interaction test would be needed for device targeting. Using pre-period spend for CUPED moved the revenue estimate to +$5.20 [3.07, 7.33], with 11.3% lower outcome variance.

## Decision and next measurement

**Stage rollout in the simulated business.** The contribution calculation retains 40% of nonreturned merchandise value and deducts $0.08 per treated customer. At 10,000 comparable eligible customers that projects approximately $20,044 additional contribution [11,313, 28,776] before fixed build costs. A build costing more than the lower-bound gain would change the risk assessment. No estimate here is a Google Store forecast.

For the actual storefront, reconcile orders with client events, test address accuracy and payment errors, and register the endpoint before a live trial. Extend follow-up for late returns. Reproduce with `make real`, `make simulate` and [the methods note](../docs/methods.md).
