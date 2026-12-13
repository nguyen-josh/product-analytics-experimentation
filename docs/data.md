# Access, lineage and limits

Run commands in the repository root. The [Google sample](https://developers.google.com/analytics/bigquery/web-ecommerce-demo-dataset) covers 1 November 2020 through 31 January 2021. Obfuscation introduces placeholders, inconsistent journeys and missing values. A device identifier may span several people or one person may have several IDs. No signups, demographics, marketing costs or margins are inferred.

## Two alternative GA4 inputs

- **Published sessions used for the case study.** `make real` downloads the published [GA4 e-commerce analytics marts by devansh9-design](https://github.com/devansh9-design/ga4-ecommerce-analytics/tree/2374f9b83e914c2e066787447ec5fc76503a2233/data/marts) and the Hillstrom CSV. The two GA4 files contain 360,129 session rows and 1,399 item summaries derived from the public BigQuery sample. SHA-256 checksums in [ingest.py](../analytics_lab/ingest.py) pin their versions. The [upstream session model](https://github.com/devansh9-design/ga4-ecommerce-analytics/blob/2374f9b83e914c2e066787447ec5fc76503a2233/models/intermediate/int_session_attributes.sql) supplies the hashed visitor, UTC date, grouped first-touch source, session-number class, orders and deepest ordered step. The public Parquet omits session keys, so the import assigns a local row number. Original ordering and transaction uniqueness cannot be independently audited from these files. Sessions without the recorded start remain in KPIs. Product counts refer to sessions per item across the full extract.
- **Event rebuild.** Use a Google Cloud project with BigQuery API enabled, query access and permission to create jobs. The [sandbox](https://cloud.google.com/bigquery/docs/sandbox) can be used within its limits. Review bytes processed in the BigQuery editor before submitting [the GoogleSQL query](../analytics_lab/sql/export_ga4.sql). The command below uses an authenticated Google Cloud CLI with access to the public dataset. Replace PROJECT_ID and inspect the estimated cost first. Increase the row cap if extending the window. The complete file is larger than the web console download limit.

```bash
gcloud auth login
bq --project_id=PROJECT_ID query --use_legacy_sql=false --dry_run < analytics_lab/sql/export_ga4.sql
mkdir -p data/downloads
bq --project_id=PROJECT_ID --quiet --format=csv query --use_legacy_sql=false --max_rows=5000000 < analytics_lab/sql/export_ga4.sql > data/downloads/events.csv
python -m analytics_lab build --ga4 data/downloads/events.csv --hillstrom data/downloads/hillstrom.csv
make report
```

Use `make fetch` for the cached email file or omit its flag to use invented email rows. For large results, save the query to a temporary BigQuery table and export CSV shards with headers to your own Cloud Storage bucket. Concatenate with a CSV-aware reader and a single header. Storage and query charges may apply. The query extracts the session parameter with a correlated subquery and preserves item arrays as JSON. The [warehouse SQL](../analytics_lab/sql/ga4.sql) expands items separately. The raw path uses five stages and a session inferred from any keyed event. Results will differ from the seven-step published extract.

## Email experiment

[Kevin Hillstrom, MineThatData, 2008](https://blog.minethatdata.com/2008/03/minethatdata-e-mail-analytics-and-data.html) describes equal random assignment of 64,000 customers who bought in the preceding year. Use the CSV linked there or the [pinned mirror by W-Tran](https://github.com/W-Tran/uplift-modelling/tree/0b9b1787a33a0f67bd66dda6910b08fa67c1564d/data/hillstrom) used by `make fetch`. No login is required for the mirror. The 12 columns are recency, history_segment, history, mens, womens, zip_code, newbie, channel, segment (assignment), visit, conversion and spend. The final three cover 14 days. A source-row key preserves identical-looking customers. There are no exposure timestamps, opens, bounce, unsubscribe or individual IDs to audit. The release cannot support a session funnel or long-term effect.

```bash
python -m analytics_lab build --hillstrom path/to/original.csv
python -m analytics_lab report
```

## Data rights and quality

The repository MIT license covers project code. The Google documentation license does not establish redistribution rights to the underlying store data. Review [BigQuery public dataset terms](https://cloud.google.com/bigquery/public-data) and the publisher's listing before reuse. The challenge post makes the CSV available for analysis. No express general redistribution grant was identified there or for the published GA4 extracts. Attribute the providers and check permission before redistribution. No source rows are checked in.

Each build keeps content-addressed raw files locally, records checksums in `sources` and writes `data/quality.csv`. Hard errors roll back the warehouse transaction. Warnings quantify ambiguous or missing records. Rebuilding with one flag omitted explicitly uses a labeled fixture for that source. Never point a real-source flag at a generated fixture.
