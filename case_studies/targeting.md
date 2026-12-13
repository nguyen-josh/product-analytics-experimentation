# Targeting | Does personalization earn its complexity?

**Keep a simple email strategy. Test a prior-category rule against a single creative and a holdout.** The learned policy earned an estimated $0.150 incremental contribution per eligible customer on unseen rows. Its interval includes a loss. A simple rule had the highest point value, but selecting it after examining several estimates requires fresh validation.

## Why try targeting?

The [Hillstrom campaign](email.md) lifts mean two-week spend, yet response might differ by shopping history. On 32,000 training customers, the men's creative lifted spend by $1.115 for those flagged as recent new customers and $0.501 for others. These exploratory subgroup contrasts do not establish an interaction. High predicted spending alone can direct discounts to people who would buy anyway.

## Locked policy design

Use the three original random assignments. Split by arm with seed 81 into 32,000 training, 12,800 validation and 19,200 evaluation rows. Estimate spend separately per arm using standardized numeric history and encoded baseline categories. Compare ridge regression with shallow trees using validation profit. Ridge narrowly led ($0.43548 versus $0.43481 per customer). Freeze the training fit and choose the arm maximizing predicted spend times 40% minus $0.02 for either email. A customer can receive no message.

The simple alternative sends the men's creative for prior men's purchases, otherwise women's for prior women's purchases, otherwise nothing. This rule resolves ties in favor of the men's creative. No test outcome influences a feature, fitted model or selection score. The full-sample campaign analysis remains a separate retrospective comparison.

## Economic value on the evaluation split

Multiply observed spend by three if the realized arm matches the policy choice and zero otherwise. This inverse-probability estimate uses known equal assignment probabilities. Subtract the policy's known cost for each intended send. Use paired customer-level score differences for pointwise normal intervals. These comparisons condition on the frozen policy and do not include model-selection uncertainty.

![Holdout policy value](../docs/figures/policy.svg)

| Policy | Send share | Incremental revenue | Contribution gain versus no mail |
|---|---:|---:|---:|
| No email | 0% | $0.000 | $0.000 |
| All men's | 100% | $0.639 | $0.236 |
| All women's | 100% | $0.351 | $0.120 |
| Prior category | 100% | $0.917 | $0.347 |
| Personalized | 94.47% | $0.423 | $0.150 |

Personalization minus all men's is −$0.085 [−0.241, 0.070]. Against the prior-category rule it is −$0.196 [−0.376, −0.017], exploratory. The smaller sample and rare purchases widen uncertainty versus the full experiment. A policy can predict responses poorly even when the overall campaign works.

The dashboard plots cumulative incremental revenue per eligible customer against share targeted. Integrating that curve yields $0.248 for men's and $0.190 for women's, compared with random-ranking areas of $0.320 and $0.175. Rankings show little consistent benefit. Scores are noisy conditional predictions. No customer's individual counterfactual is observed.

## Next test

Run a new policy-level randomization before operationalizing segmentation. Include deliverability, complaints, longer follow-up, implementation cost and a fixed contact budget. The 2008 setting limits generalization. Run `make real` and `make policy` to reproduce `reports/policy.json`.
