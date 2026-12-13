# Commerce Lab · Product analytics & experimentation

[![Offline checks](https://github.com/nguyen-josh/product-analytics-experimentation/actions/workflows/ci.yml/badge.svg)](https://github.com/nguyen-josh/product-analytics-experimentation/actions/workflows/ci.yml)
[![Python](https://img.shields.io/badge/Python-3.12-306998)](requirements.txt)
[![License](https://img.shields.io/badge/code-MIT-087F76)](LICENSE)

**Where are customers dropping out, did a change help, and is the gain worth paying for?** Explore a real storefront, analyze a randomized marketing campaign and pressure-test product decisions in a simulator with known causal effects. Seven interactive Streamlit pages use the same customer-level estimators as the case studies.

[Quick start](#quick-start) · [Data access](docs/data.md) · [Experiment methods](docs/methods.md) · [Statistical validation](docs/validation.md) · [Dashboard tour](#dashboard-tour)

![Store performance page showing recorded GA4 revenue, traffic, conversion and a revenue logging warning](docs/screenshots/overview.png)

## Four decisions

| Study | Evidence | Result | Recommendation |
|---|---|---|---|
| [Checkout optimization](case_studies/checkout.md) | GA4 observation and a **separate synthetic test** | 2,248 of 5,325 ordered checkout entries stop before shipping details. The simulated form increased completion by **4.93 percentage points** [3.67, 6.19]. | Reconcile missing events in the store. The simulated business clears the staged rollout criteria. |
| [Email effectiveness](case_studies/email.md) | Real randomized experiment, 64,000 assignments | Men's and women's creatives lifted two-week spend per customer by **$0.770** and **$0.424** versus no email. Both pass Holm correction. | Pilot the men's creative with a fresh holdout and measure complaints. The direct creative comparison was exploratory. |
| [Free shipping](case_studies/shipping.md) | Synthetic randomized experiment | Revenue rose **$1.16** per assigned visitor while contribution fell **$1.16** [−1.47, −0.84]. | Reject the universal subsidy. Evaluate a lower cost or basket threshold. |
| [Personalized marketing](case_studies/targeting.md) | Real randomized data, 19,200 evaluation rows | Personalization versus sending the men's creative to all yielded **−$0.085** [−0.241, 0.070] per eligible customer. | Test the simple category rule before investing in personalization. |

Bracketed ranges above are pointwise 95% confidence intervals. Email profit estimates assume a 40% contribution margin and $0.02 per send. These are scenario inputs. The historical file contains spend, visits and purchases only as post-treatment outcomes. The store, campaign and simulated populations are independent.

## Quick start

Use Python 3.12, Git and Make. From an empty working directory on macOS or Linux, run

```bash
git clone https://github.com/nguyen-josh/product-analytics-experimentation.git
cd product-analytics-experimentation
python3.12 -m venv .venv
source .venv/bin/activate
make install
make demo
make app
```

Open [localhost:8501](http://localhost:8501). The demo uses explicitly labeled, deterministic fixtures and works offline after installation. The app can generate synthetic experiments and a short simulation grid on demand. Stop the server before rebuilding the database.

To reproduce the published studies, run the following from the same environment. Only the public data download needs internet access.

```bash
make real
make simulate
make validate
make policy
make figures
make test
make app
```

| Command | What it does |
|---|---|
| `make fetch` | Download three checksum-pinned files, without changing the warehouse |
| `make real` | Fetch, rebuild the store and email schemas, then export KPI, funnel, cohort and experiment reports |
| `make demo` | Replace the active store and email schemas with invented fixtures and regenerate those reports |
| `make report` | Recompute reports against the current warehouse |
| `make simulate` | Save two seeded experiments, observation tables, trust checks and separate counterfactual files |
| `make validate` | Run 400 trials per scenario, 100 behavioral replays, 5,000 additional planned-size checks and 81 economic scenarios |
| `make policy` | Fit, select and evaluate multi-arm policies on the current campaign source |
| `make figures` | Regenerate the Markdown study charts from the real email and synthetic run reports |
| `make test` | Run offline unit, integration, dashboard and statistical regression tests |

Without Make, use `python -m pip install -r requirements.txt`, `python -m analytics_lab build`, `python -m analytics_lab report`, `python -m pytest -q` and `python -m streamlit run dashboard/app.py`. The [Makefile](Makefile) maps every other command. For a standalone fixture dashboard, run `docker build -t commerce-lab .` and `docker run --rm -p 127.0.0.1:8501:8501 commerce-lab`.

## Data and architecture

```mermaid
flowchart TD
    A["GA4 events or published sessions"] --> B["ga4 schema"]
    C["Hillstrom assignments"] --> D["hillstrom schema"]
    E["Behavioral simulator"] --> F["sim schema"]
    E --> G["Isolated oracle"]
    B --> H["Ordered funnels and cohorts"]
    D --> I["Customer-level ITT and targeting"]
    F --> J["Test estimates and diagnostics"]
    G --> K["Recovery checks after estimation"]
    J --> K
    H --> L["Dashboard and decision reports"]
    I --> L
    J --> L
    K --> L
```

- **Google Merchandise Store** · The default real path uses [published GA4 session and product extracts](https://github.com/devansh9-design/ga4-ecommerce-analytics/tree/2374f9b83e914c2e066787447ec5fc76503a2233/data/marts) derived from the [Google BigQuery sample](https://developers.google.com/analytics/bigquery/web-ecommerce-demo-dataset). The period spans November 2020 through January 2021. The seven-step path requires recorded shipping and payment events. Only 1,776 sessions complete it. There are 3,072 purchasing sessions outside it.
- **Event-level alternative** · Run [the GoogleSQL export](analytics_lab/sql/export_ga4.sql) in an authorized Google Cloud project, then follow [the import guide](docs/data.md). The raw transformation computes a five-stage ordered funnel, keeps item rows separate and audits order IDs. This path was tested with GA4-shaped fixtures. It uses a different session and funnel definition from the published extract.
- **Hillstrom** · The [MineThatData release](https://blog.minethatdata.com/2008/03/minethatdata-e-mail-analytics-and-data.html) is available via a [pinned CSV mirror](https://github.com/W-Tran/uplift-modelling/tree/0b9b1787a33a0f67bd66dda6910b08fa67c1564d/data/hillstrom). Preserve all three randomized groups, including every zero outcome.
- **Synthetic experiments** · [Model assumptions](docs/simulator.md) control persistent customer traits, repeat visits, conversion, skewed baskets, costs, returns and exposure. Toggle a single fault at a time. The estimator and targeting model receive factual observations only.

DuckDB persists local tables. SQL handles event normalization, order reconciliation and structural checks. Python, NumPy, pandas and SciPy provide the estimators. Scikit-learn fits the targeting models. Streamlit and Plotly present their outputs. No customer-level extracts, credentials or database files are committed. The MIT license covers code. See [source attribution and data rights](docs/data.md) before redistributing data.

## Dashboard tour

| Page | Try this |
|---|---|
| Performance | Compare equal windows and inspect orders without recorded revenue before attributing a late-January drop to demand. |
| [Customer journey](docs/screenshots/journey.png) | Switch between devices and visitor types. Compare stage loss with purchases outside the closed path. |
| Retention | Compare first-observed weekly cohorts. Blanks indicate incomplete follow-up. |
| [Experiment results](docs/screenshots/email.png) | Inspect interval estimates, practical thresholds, assignment shares and guardrails without post-treatment filters. |
| Power calculator | At 15% baseline and a 3-point MDE, 80% power at 5% two-sided alpha requires about 4,804 assignments. |
| [Simulation lab](docs/screenshots/validation.png) | Contrast randomization failure with logging loss and examine estimator error against the oracle. |
| Case studies | Compare the economics of shipping, pooled campaigns and targeting on held-out assignments. |

![Email assignment effects and decision cards in the running Streamlit dashboard](docs/screenshots/email.png)

## How to challenge a result

```bash
python -m analytics_lab simulate checkout --scenario null
python -m analytics_lab simulate shipping --scenario logging --customers 12000
python -m analytics_lab simulate checkout --scenario confounded --seed 93
```

Inspect `reports/*_<scenario>.json`. Integrity failures block decisions. In repeated trials the 5% A/A test rejected **5.25%** of the time (Monte Carlo 95% interval 3.46–7.89%). One 400-run design produced only 91.75% interval coverage. Its independent 5,000-run replication reached 95.28%. [Validation details](docs/validation.md) include bias, RMSE, power, CUPED, missing outcomes and heavy tails.

The primary analyses use customer-level intention-to-treat comparisons, Newcombe intervals for rates, Welch intervals for means, and Holm testing for the two campaign contrasts. Reported revenue includes nonbuyers. Policy estimates use known assignment probabilities and paired differences on untouched evaluation rows. The [methods](docs/methods.md) distinguish statistical sensitivity, business thresholds and operational risk.

## Repository guide

| Location | Contents |
|---|---|
| [analytics_lab](analytics_lab) | CLI, source snapshots, warehouse, product metrics, inference, power, simulation, validation, policy evaluation and reports |
| [SQL](analytics_lab/sql) · [configuration](config/experiments.toml) | BigQuery extraction, DuckDB transformations, audit queries and explicit design assumptions |
| [dashboard](dashboard) · [case studies](case_studies) | Seven interactive pages and four written decision briefs |
| [tests](tests) · [CI](.github/workflows/ci.yml) | Offline checks, seeded integration runs and a Docker build |
| [Design](docs/design.md) · [metric dictionary](docs/metrics.md) | Milestones, grain, denominators, censoring and exclusions |
| Local `data/` and `reports/` | Content-addressed raw snapshots, `commerce.duckdb`, `quality.csv`, isolated oracle and generated CSV/JSON analyses |

## Limits and next work

Obfuscated tracking weakens attribution and incomplete follow-up limits retention claims. The historical campaign cannot establish present-day profitability or subscriber health. The simulator specifies how treatment works and cannot validate real-world demand. Next steps are to reconcile a direct raw export against orders, measure later returns and subscriber fatigue, and randomize the best simple targeting rule against the single-creative strategy.
