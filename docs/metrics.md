# Metric dictionary

Shop metrics use [GA4](data.md) only. Filter session dates inclusively, then apply device, first-touch channel or visitor status. Except for cohorts, each KPI is recomputed inside its slice. A person can span groups. Revenue sums are recorded USD before any unobserved adjustments. Empty denominators are undefined. The app uses an em dash or a blank.

| Measure | Grain and numerator | Denominator or exclusions |
|---|---|---|
| Active users | Distinct pseudonymous IDs with a session | No missing customer/session keys |
| Sessions, traffic | Keyed sessions by session start day or Monday week | Raw key is pseudo-ID plus GA session ID. The published file has one row per session |
| Sessions per user | Session count | Active users |
| User conversion | Unique users with a purchase event (export) or attributed order (published) | Active users, irrespective of intermediate events |
| Engagement | Page views in published sessions or product views in event mode | Total recorded views, not unique people |
| Ordered funnel | Sessions attaining the current stage in order | Prior stage for advance, recorded starts for overall conversion |
| Drop-off | Prior stage count minus current | Prior stage for relative loss |
| Cart or checkout abandonment | Sessions reaching cart or checkout without completing the whole path | Sessions reaching that step |
| Returning session share | Sessions after the first observed session, or GA session number above one | All sessions, including those without an explicit start |
| Weekly retention | Distinct first-observed cohort members active in calendar week k | Original cohort size. Include completed no-return weeks as zero. Suppress weeks ending after the latest observed day |
| Repeat purchase | Users with at least two orders | All users with an identifiable order in the same window |
| Revenue per user or payer | Sum of recognized order revenue | Active users or users with an identifiable order, respectively |
| Transactions per user | Identifiable order count | Active users |
| Average order value | Recognized order revenue | Identifiable orders, including those with unreported amounts |
| Revenue concentration | Revenue from the top 10% of active users by spend, rounded up | Total recorded revenue, undefined at zero |
| Product performance | Views, cart additions, units, item revenue by item | Full period, separate from filters. Published views/adds count sessions, raw counts use item records |
| Period change | Current aggregate minus prior aggregate | Divide by prior for relative change, only for a complete preceding range of equal length with nonzero base |

A raw session opens on its earliest keyed event. Search for view, add, checkout and purchase at strictly increasing microsecond timestamps. Repeated steps use the earliest valid successor. The sample lacks modern batch sequence identifiers, so ties cannot prove order. Retain events without usable order IDs for observation. Count one order per valid transaction ID, excluding IDs shared across users. Session revenue sums observed values only, with missing sums contributing zero. Check quality flags for understatement. Item revenue is never added into order totals a second time.

Published sessions instead carry a seven-step closed path. A user can buy without reaching its final ordered step. Weekly cohorts use Monday through Sunday, with a potentially partial first cohort. A blank cell reflects right censoring. Purchasing rates and cohort monetization are cumulative within the observed extract and vary with exposure time. No lifetime value is inferred.

## Experimental outcomes

| Metric | Unit and window | Definition |
|---|---|---|
| Email spend, conversion, visit | Assigned customer, 14 days | Mean observed spend, share purchasing or share visiting, with all zeros included |
| Checkout conversion | Customer assigned at entry | Completed the index checkout, independent of later purchases |
| Shipping conversion | Visitor assigned at arrival, 14 days | At least one order |
| Revenue per assignment | Simulated customer, 14 days | Sum of gross orders divided by assignments |
| Contribution | Simulated customer, 14 days | Nonreturned revenue times margin less per-order subsidies and per-assignment costs |
| AOV, return rate | Simulated orders, 14 days | Gross revenue or returns divided by orders, using customer-level uncertainty |
| Policy gain | Eligible randomized customer, 14 days | Paired difference in inverse-probability revenue scores times assumed margin, less differential send cost |

See [methods](methods.md) for comparisons and [the simulator](simulator.md) for assumed costs and observation windows.
