# Fixed-horizon experiments

## Estimands and design

Lock the population, unit, follow-up, allocation, primary metric, minimum useful lift, costs and guardrails in [experiments.toml](../config/experiments.toml) before evaluating a new test. These are illustrative analysis choices for a retrospective portfolio exercise. They were not registered with the historical experimenter. Potential outcome Y(a) is the observed-window outcome under assignment a. Each comparison targets the eligible population mean of Y(a) − Y(control). Random assignment, consistency, positive arm probabilities, comparable measurement and no interference identify these effects. Noncompliance changes what assignment estimates. Conditioning on a click, purchase or other affected event breaks the comparison.

- Checkout assigns at entry, after eligibility but before displaying either form. The primary binary outcome is completion of that specific checkout. Later purchases affect 14-day economics only.
- Shipping assigns before browsing. Profit includes the full 14-day opportunity cost of subsidizing orders that might already have occurred.
- Email uses all assigned past buyers. Spend per assignment includes zeros. Two creative-versus-control comparisons define the primary family. Visits, conversion, direct creative comparisons and baseline subgroups are exploratory.

## Planning and analysis

Test equality against a two-sided difference at the planned endpoint. Use the power calculator to invert a normal approximation under the specified allocation. For proportions, calculate the critical difference under the pooled null and integrate both tails using the alternative variance. For continuous outcomes use a common planning SD, estimated from a pilot or scenario. The minimum detectable effect (MDE) sets sensitivity. A minimum useful gain sets the business gate. Enrollment days round up, then add the complete follow-up. Check plausible seasonality and rare-event counts. Do not repeatedly peek for significance.

Use one row per customer. Report treatment minus reference, and divide by the reference for relative lift when defined. Binary comparisons use the pooled score test (Fisher exact for small expected cells) and Newcombe intervals combining Wilson bounds. Sparse tests and intervals need not invert each other. Continuous comparisons use Welch standard errors and degrees of freedom. Zero variance in both arms leaves uncertainty unbounded, represented by null endpoints in JSON. The email report also resamples independent customers within arm 1,000 times for pointwise percentile intervals. Heavy tails may require more observations and resamples.

Holm step-down controls family-wise error for the two email primary tests despite the shared control. Two 97.5% Bonferroni intervals provide at least 95% simultaneous coverage. Other intervals are pointwise 95%. Ratio guardrails divide arm totals. Linearize by customer using ratio + (numerator − ratio × orders) / mean orders, then apply Welch. This accounts for repeat orders, though the purchaser mix may itself change. No orders means no safety conclusion.

CUPED residualizes revenue on centered pre-period spend with a pooled slope. A constant covariate yields slope zero. Treat in-sample slope estimation as a large-sample approximation. The raw comparison is primary. Residual variance reduction for one run and between-run estimator variance reduction in the lab are different quantities.

## Trust and action

SQL structural checks precede statistical diagnostics. Preserve flagged runs for diagnosis. Repeated keys, conflicting assignments, invalid variants, failed exposure or ledger reconciliation, missing/nonfinite outcomes and invalid windows block decisions. Pearson allocation p below .001 or a baseline absolute standardized difference above .25 triggers review. A baseline flag prompts investigation, not a declaration of bias. Random imbalances occur. SRM cannot detect all selection failures. The historical email file cannot rule out missing logs, duplicates or exposure errors without independent IDs and timestamps.

For a valid trial, reject rollout if the upper interval for profit is negative, even the upper primary bound misses the useful threshold, or the guardrail shows clear harm. Retest if harm cannot be excluded, if adjusted significance or a positive lower bound is missing, or if the point gain or lower contribution bound misses its threshold. A nonsignificant result can be consistent with worthwhile effects. A staged rollout remains conditional on operational review. Missing subscriber health data requires a new holdout with opt-outs and complaints monitored. All dollar amounts are per assigned customer unless labeled. Illustrative costs and margins are fixed inputs, and uncertainty intervals do not cover uncertainty in those assumptions.
