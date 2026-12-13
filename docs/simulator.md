# Synthetic commerce model

[Implementation](../analytics_lab/simulation.py) · [configuration](../config/experiments.toml) · [ledger checks](../analytics_lab/sql/sim_checks.sql)

Each experiment samples eligible customers directly. Checkout customers have reached their first qualifying checkout before seeing the form. Shipping customers have just arrived. The fixed 2025 calendar is fictional. Enrollment weights vary by weekday. Each customer has persistent spending and engagement traits, taste, tenure (zero for new customers), device preference, prior spend, return frequency and price sensitivity. Conditional on these traits, repeat visits follow daily Bernoulli opportunities. This permits multiple sessions and repeat orders while keeping future visit opportunities invariant across assignments.

Within a session a view gates cart, cart gates checkout and checkout gates purchase. Only completion probability, basket value and return risk can respond to treatment. The baseline is a logistic intercept modified by customer and device, not a guaranteed marginal rate. Checkout effects vary with preferred device. Shipping effects vary with price sensitivity. Basket shocks are lognormal. One order is possible per session. A return reverses merchandise margin with no recovery of shipping. The return probability refers to an in-window return, and its simulated delay fits the remaining follow-up. This simplification cannot price late returns or long-term behavior.

## Counterfactual validation

Draw assignment independently of both worlds in the clean design. Share exogenous visits, basket shocks and uniforms across the two potential outcomes. For each opportunity let p be the reached-checkout indicator times the clipped completion probability, b the basket, r the refund probability, m margin and f the subsidy. Expected revenue is the sum of p × b. Expected contribution is the sum of p × (b × m × (1 − r) − f) minus the per-person intervention cost. Expected checkout completion uses index p. Expected shipping conversion is one minus the product of all survival probabilities.

The mean expected contrast integrates over purchase and return shocks conditional on the generated customers and opportunities. It approximates the population contrast as the generated population grows. The realized finite contrast averages paired actual potential outcomes, including those shocks. Conditional effects average within preferred-device strata. Neither is the noisy randomized estimate. Under contamination the oracle remains the clean treatment contrast. The oracle lives only under `data/oracle/`. SQL, reports and models use factual records. The validation runner scores estimates after fitting.

## Running faults separately

```bash
python -m analytics_lab simulate checkout --scenario confounded --seed 33 --customers 10000
python -m analytics_lab simulate shipping --scenario logging
```

Use one scenario at a time. Clean runs and each scenario have separate tables and output filenames. Rerunning the same experiment and scenario replaces its previous snapshot. The report records the seed and configuration.

| Scenario | Change |
|---|---|
| clean, positive, negative, heterogeneous | Configured lift, positive magnitude, negative magnitude or opposing device responses |
| null | Equal probabilities, baskets, costs and returns across both arms |
| srm | Increased treatment probability with unchanged planned split |
| confounded | Assignment depends on customer traits |
| logging | Some treatment purchases missing from the event feed but still in the ledger |
| missing | Lost cart events and incomplete customer revenue |
| duplicate, conflict | Repeated events and assignments, or an extra contradictory arm |
| contamination | A fraction of people see the opposite variant |

The synthetic ledger is an independent reconciliation source. The engine cannot generally detect perfectly synchronized loss from both the event feed and the ledger.
