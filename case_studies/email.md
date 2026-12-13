# Email | Which creative earns another send?

**Test the men's creative first in a staged campaign with a persistent holdout.** The historical experiment gives convincing evidence that either email increased two-week spend. At an assumed 40% contribution margin and $0.02 per send, the men's creative has the larger point gain, $0.288 per eligible customer. The head-to-head comparison is exploratory and subscriber health was unmeasured.

## Decision and population

A campaign team has three options for prior buyers. Send the men's creative, send the women's creative or suppress this campaign. The [2008 MineThatData experiment](../docs/data.md) randomized 64,000 customers who had bought in the previous 12 months. The merchandise label describes the message. It does not identify a customer's gender.

Estimate the average change in spend caused by assignment, over the following 14 days. Compare each email with the same no-email group. All assigned customers remain in the denominator. A visitor-only analysis would select on a response affected by the email. The contrast includes purchases that would have happened anyway in the control benchmark.

## What the raw outcomes suggest

| Assignment | Customers | Visitors | Purchasers | Conversion | Gross spend | Spend / assigned |
|---|---:|---:|---:|---:|---:|---:|
| No email | 21,306 | 2,262 | 122 | 0.573% | $13,908.33 | $0.653 |
| Men's | 21,307 | 3,894 | 267 | 1.253% | $30,311.69 | $1.423 |
| Women's | 21,387 | 3,238 | 189 | 0.884% | $23,038.11 | $1.077 |

Only 578 people purchased. An average among buyers answers a different question. Spend is heavily zero-inflated and its standard deviation ranges from $11.59 to $17.75 across arms. The absolute change is more useful for budgeting than the large relative lift over a small baseline.

## Trust, hypotheses and uncertainty

For each creative test equality of mean assigned-customer revenue against a two-sided difference. The retrospective analysis plan sets family-wise alpha to 5%, minimum useful revenue gain to $0.15 and minimum lower bound on incremental contribution to $0.03. These are portfolio decision assumptions. The actual historical business thresholds are unknown.

The 1:1:1 sample ratio check gives p = .904. Absolute standardized differences on baseline history, recency, customer status and prior merchandise flags are below .009. Outcomes are complete. Retain the 6,562 repeated attribute/outcome patterns because there is no unique customer identifier. Shipment, delivery, exposure, logging failures and original assignment cannot be independently audited.

Use Welch differences of means, Holm adjustment across the two primary comparisons, and Bonferroni intervals for simultaneous coverage. A sensitivity analysis resamples customers separately within each arm, seed 101. Binary secondary outcomes use score tests and Newcombe intervals. See [methods](../docs/methods.md).

![Incremental spend with simultaneous confidence intervals](../docs/figures/email.svg)

| Versus no email | Spend gain | Relative | Adjusted p | Pointwise bootstrap 95% interval |
|---|---:|---:|---:|---:|
| Men's | +$0.770 | +117.9% | 0.000000233 | $0.498 to $1.045 |
| Women's | +$0.424 | +65.0% | 0.00113 | $0.176 to $0.690 |

Visits rose by 7.66 and 4.52 percentage points. Purchase rates rose by 0.681 pp [0.501, 0.864] and 0.311 pp [0.150, 0.475]. The direct men's-minus-women's estimate was +$0.345 [0.033, 0.658], nominal p = .0305. It was outside the two-test confirmatory family. Do not certify a winning creative from that exploratory result.

## Economic sensitivity and recommendation

Incremental contribution equals margin times incremental spend minus send cost. The simultaneous lower bounds are $0.158 for men's and $0.033 for women's. At a 40% margin, the point break-even send costs are $0.308 and $0.170. The women's lower bound barely clears the business floor. Reducing margin to 30% cuts that bound to $0.020, below the floor. Measure true gross margin and all-in contact costs before budgeting.

For a **hypothetical 10,000 comparable recipients**, the men's email projects $7,698 additional revenue and $2,879 additional contribution [$1,577, $4,182]. These projections assume stable response and exclude fixed creative costs. Do not add both campaign gains, annualize them or infer lifetime value.

Choose a limited rollout against a fresh holdout, pre-register the head-to-head contrast, and measure unsubscribes, fatigue and displaced future purchases. The evidence comes from one historical population. An additional [targeting analysis](targeting.md) should beat an untargeted creative on unseen customers before adding operational complexity.

Run `make real` and inspect `reports/email.json` for full estimates, denominators and diagnostics.
