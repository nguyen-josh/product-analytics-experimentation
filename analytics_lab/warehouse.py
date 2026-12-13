"""Build auditable independent datasets inside a single DuckDB transaction."""

import logging
from pathlib import Path

import duckdb
import pandas as pd

from .ingest import GA_FILES, digest, email_fixture, event_fixture, snapshot

SQL = Path(__file__).with_name("sql")
DB = Path("data/commerce.duckdb")

# (severity, name, query returning a count of suspicious records)
COMMON = [
    (
        "error",
        "invalid session keys",
        "select count(*)-count(distinct (uid,sid)) + countif(uid is null or sid is null) from ga4.sessions",
    ),
    ("error", "empty sessions", "select (count(*)=0)::int from ga4.sessions"),
    (
        "error",
        "session dates",
        "select count(*) from ga4.sessions where day is null or day not between date '2020-11-01' and date '2021-02-01'",
    ),
    (
        "error",
        "orphan sessions",
        "select count(*) from ga4.sessions anti join ga4.users using(uid)",
    ),
    (
        "error",
        "invalid session values",
        "select count(*) from ga4.sessions where stage is null or stage not between 0 and 7 or orders<0 or purchased is null or not isfinite(revenue)",
    ),
    (
        "warn",
        "orders with zero recorded session revenue",
        "select count(*) from ga4.sessions where orders>0 and revenue=0",
    ),
    (
        "warn",
        "days without cart tracking",
        "select count(*) from (select day from ga4.sessions group by day having max(stage)<3)",
    ),
    (
        "error",
        "email assignment keys",
        "select count(*)-count(distinct uid) from hillstrom.customers",
    ),
    (
        "error",
        "email variants",
        "select count(*) from hillstrom.customers where arm is null or arm not in ('No E-Mail','Mens E-Mail','Womens E-Mail')",
    ),
    ("error", "absent arms", "select (count(distinct arm)<>3)::int from hillstrom.customers"),
    (
        "error",
        "email outcomes",
        """select count(*) from hillstrom.customers where visit is null or conversion is null or revenue is null
or not isfinite(revenue) or revenue<0 or conversion not in (0,1) or visit not in (0,1) or conversion>visit or (revenue>0)<>(conversion=1)""",
    ),
    (
        "error",
        "invalid baseline",
        """select count(*) from hillstrom.customers where recency is null or history is null
or recency not between 1 and 12 or history<0 or not isfinite(history) or newbie not in (0,1) or mens not in (0,1) or womens not in (0,1)
or mens is null or womens is null or newbie is null or channel is null or zip_code is null""",
    ),
    (
        "warn",
        "identical email rows retained",
        "select count(*)-(select count(*) from (select distinct * from hillstrom.raw)) from hillstrom.raw",
    ),
]
EVENTS = [
    (
        "error",
        "malformed events",
        """select count(*) from ga4.events where ts is null or event_name is null
or not regexp_full_match(event_name,'[a-zA-Z_][a-zA-Z_0-9]*') or event_day is null or abs(date_diff('day',event_day,ts::date))>1 or event_day not between date '2020-11-01' and date '2021-01-31'""",
    ),
    (
        "warn",
        "unkeyed events excluded",
        "select count(*) from ga4.events where uid is null or sid is null",
    ),
    (
        "warn",
        "unidentified purchases",
        "select count(*) from ga4.events where event_name='purchase' and order_id is null",
    ),
    (
        "warn",
        "repeated transaction ids",
        "select count(order_id)-count(distinct order_id) from ga4.events where event_name='purchase'",
    ),
    (
        "warn",
        "repeated event signatures",
        """select coalesce(sum(n-1),0) from
       (select count(*) as n from ga4.events group by uid,sid,ts,event_name having count(*)>1)""",
    ),
    ("warn", "missing revenue", "select count(*) from ga4.orders where revenue is null"),
    ("error", "order keys", "select count(*)-count(distinct order_id) from ga4.orders"),
    (
        "error",
        "orphan orders",
        "select count(*) from ga4.orders anti join ga4.sessions using(uid,sid)",
    ),
    (
        "error",
        "invalid sequence",
        "select count(*) from ga4.sessions where viewed>=cart or cart>=checkout or checkout>=paid_at",
    ),
]


def check(con: duckdb.DuckDBPyConnection, rules: list, target: Path) -> pd.DataFrame:
    """Keep the report on disk even if a structural check aborts the build."""
    rows = [(level, name, con.execute(sql).fetchall()[0][0] or 0) for level, name, sql in rules]
    result = pd.DataFrame(rows, columns=["severity", "check_name", "violations"])
    target.parent.mkdir(parents=True, exist_ok=True)
    result.to_csv(target, index=False)
    errors = result[(result.severity == "error") & (result.violations > 0)]
    if len(errors):
        raise ValueError(f"Structural checks failed {errors.check_name.tolist()}. See {target}")
    return result


def build(
    db: Path = DB,
    *,
    ga4: Path | None = None,
    hillstrom: Path | None = None,
    marts: Path | None = None,
) -> None:
    """Load CSV exports or verified session marts. Omitted sources are labeled fixtures."""
    if ga4 and marts:
        raise ValueError("Choose one GA4 source")
    raw = db.parent / "raw"
    raw.mkdir(parents=True, exist_ok=True)
    sources = []
    if marts:
        for name, sha in GA_FILES.items():
            if digest(marts / name) != sha:
                raise ValueError(f"Unexpected mart {name}. Use the pinned export.")
        ga4 = marts / "mart_sessions.parquet"
        sources.append(
            (
                "ga4.raw_products",
                marts / "mart_item_performance.parquet",
                "GA4 · observational · published items",
            )
        )
    ga_label = (
        "GA4 · observational · published sessions"
        if marts
        else "GA4 · observational · event export"
    )
    if ga4 is None:
        ga4 = raw / "fixture_events.csv"
        event_fixture(ga4)
        ga_label = "Fixture · invented store events"
    email_label = "Hillstrom · randomized · 14 days"
    if hillstrom is None:
        hillstrom = raw / "fixture_email.csv"
        email_fixture(hillstrom)
        email_label = "Fixture · invented email experiment"
    sources.extend([("ga4.raw", ga4, ga_label), ("hillstrom.raw", hillstrom, email_label)])
    with duckdb.connect(str(db)) as con:
        con.execute("begin transaction")
        for schema in ["ga4", "hillstrom"]:
            con.execute(f"drop schema if exists {schema} cascade; create schema {schema}")
        con.execute("create or replace table sources(dataset varchar,label varchar,sha256 varchar)")
        for table, file, label in sources:
            source = snapshot(file, raw / table.split(".")[0])
            read = (
                "read_parquet(?)"
                if file.suffix == ".parquet"
                else "read_csv(?,all_varchar=true,header=true,parallel=false)"
            )
            con.execute(f"create table {table} as from {read}", [str(source)])
            con.execute("insert into sources values (?,?,?)", [table, label, source.stem])
        for script in ["marts" if marts else "ga4", "hillstrom", "common"]:
            con.execute((SQL / f"{script}.sql").read_text())
        rules = COMMON + ([] if marts else EVENTS)
        if "Hillstrom" in email_label:
            rules = rules + [
                (
                    "error",
                    "incomplete release",
                    "select abs(count(*)-64000) from hillstrom.customers",
                )
            ]
        quality = check(con, rules, db.parent / "quality.csv")
        con.register("quality_frame", quality)
        con.execute("create or replace table quality as from quality_frame")
        con.execute("commit")
        logging.info("Built %s with %s and %s", db, ga_label, email_label)


def load(db: Path = DB) -> tuple[dict, pd.DataFrame, pd.DataFrame]:
    """Read just the narrow session and experiment projections needed by reports."""
    with duckdb.connect(str(db), read_only=True) as con:
        labels = dict(con.execute("select dataset,label from sources").fetchall())
        sessions = con.sql(
            "select uid,day,device,medium,audience,views,stage,purchased,orders,revenue from ga4.sessions"
        ).df()
        customers = con.sql("from hillstrom.customers order by uid").df()
    return labels, sessions, customers
