# Product analytics & experimentation

Use real commerce data to investigate drop-off and a randomized email test to measure incremental demand. Four initial views share a local DuckDB warehouse and reusable Python estimators. See [design](docs/design.md) and [access and attribution](docs/data.md).

From the repository root on Python 3.11 or newer, create a virtual environment, activate it and run `make install`. Run `make demo` for deterministic offline fixtures or `make real` to verify and load the two public extracts. Run `make test` and `make app`. The warehouse lives in `data/` and generated tables in `reports/`. Running a new build replaces the current store and campaign tables.

Start with [checkout friction](case_studies/checkout.md) and [the randomized campaign](case_studies/email.md). The datasets describe independent populations.
