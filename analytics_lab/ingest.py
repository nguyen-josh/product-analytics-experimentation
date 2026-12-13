"""Source snapshots and deterministic offline fixtures. No implicit network access."""

import csv
import hashlib
import json
import shutil
import urllib.request
from datetime import UTC, datetime, timedelta
from pathlib import Path

import numpy as np
import pandas as pd

HILL_URL = (
    "https://raw.githubusercontent.com/W-Tran/uplift-modelling/"
    "0b9b1787a33a0f67bd66dda6910b08fa67c1564d/data/hillstrom/"
    "Kevin_Hillstrom_MineThatData_E-MailAnalytics_DataMiningChallenge_2008.03.20.csv"
)
HILL_SHA = "27bab8c5d3669f26ec08ebb50a0a78317542f29501156f2e2af6781fab4cd7e2"
ARMS = ["No E-Mail", "Mens E-Mail", "Womens E-Mail"]
STEPS = ["session_start", "view_item", "add_to_cart", "begin_checkout", "purchase"]
GA_COLUMNS = [
    "event_date",
    "event_timestamp",
    "event_name",
    "user_pseudo_id",
    "ga_session_id",
    "device",
    "medium",
    "transaction_id",
    "revenue_usd",
    "items_json",
]


def digest(path: Path) -> str:
    with path.open("rb") as file:
        return hashlib.file_digest(file, "sha256").hexdigest()


def download(url: str, checksum: str, target: Path) -> None:
    """Pin downloads, verify bytes before replacing a local cache."""
    if target.exists() and digest(target) == checksum:
        return
    target.parent.mkdir(parents=True, exist_ok=True)
    tmp = target.with_suffix(".part")
    try:
        with urllib.request.urlopen(url, timeout=90) as src, tmp.open("wb") as dest:
            shutil.copyfileobj(src, dest)
        if digest(tmp) != checksum:
            raise ValueError(f"Unexpected checksum for {target.name}. Check the source version.")
        tmp.replace(target)
    finally:
        tmp.unlink(missing_ok=True)


def snapshot(source: Path, folder: Path) -> Path:
    """Keep byte-identical, content-addressed copies even when rebuilding."""
    target = folder / (digest(source) + source.suffix.lower())
    target.parent.mkdir(parents=True, exist_ok=True)
    if not target.exists():
        shutil.copyfile(source, target)
    if digest(target) != target.stem:
        raise ValueError("Raw snapshot checksum failed")
    return target


def email_fixture(path: Path, n: int = 3000) -> None:
    """Fabricated customer rows for offline exercises only."""
    rng = np.random.default_rng(241)
    group = rng.integers(3, size=n)
    history = rng.lognormal(5, 0.7, n).round(2)
    visit = rng.random(n) < (0.18 + group * 0.05)
    buy = visit & (rng.random(n) < 0.18)
    pd.DataFrame(
        dict(
            recency=rng.integers(1, 13, n),
            history_segment=np.where(history > 200, "high", "low"),
            history=history,
            mens=rng.integers(2, size=n),
            womens=rng.integers(2, size=n),
            zip_code=rng.choice(["Urban", "Rural"], n),
            newbie=rng.integers(2, size=n),
            channel=rng.choice(["Web", "Phone"], n),
            segment=np.array(ARMS)[group],
            visit=visit.astype(int),
            conversion=buy.astype(int),
            spend=(buy * rng.lognormal(4, 0.6, n)).round(2),
        )
    ).to_csv(path, index=False)


def event_fixture(path: Path, n: int = 2200) -> None:
    """A small, wholly invented GA4-shaped export for demos and CI."""
    rng = np.random.default_rng(99)
    start = datetime(2020, 11, 1, tzinfo=UTC)
    with path.open("w", newline="") as file:
        writer = csv.writer(file)
        writer.writerow(GA_COLUMNS)
        for user in range(n):
            device = rng.choice(["mobile", "desktop", "tablet"], p=[0.54, 0.4, 0.06])
            channel = rng.choice(["organic", "referral", "cpc", "(none)"])
            day = int(rng.integers(56))
            for visit in range(1 + rng.poisson(0.9)):
                if day >= 56:
                    break
                ts = int((start + timedelta(days=day, minutes=int(rng.integers(1350)))).timestamp())
                product = int(rng.integers(6))
                price = (product + 1) * 12
                for i, event in enumerate(STEPS):
                    if (
                        rng.random()
                        > [1, 0.76, 0.34, 0.73, 0.49 if device == "mobile" else 0.67][i]
                    ):
                        break
                    purchase = event == "purchase"
                    items = [
                        dict(
                            item_id=str(product),
                            item_name=f"Sample {product + 1}",
                            quantity=1,
                            item_revenue_in_usd=price if purchase else None,
                        )
                    ]
                    writer.writerow(
                        [
                            (start + timedelta(days=day)).strftime("%Y%m%d"),
                            (ts + i * 60) * 10**6,
                            event,
                            f"fixture-{user}",
                            ts,
                            device,
                            channel,
                            f"{user}-{visit}" if purchase else "",
                            price if purchase else "",
                            json.dumps(items if i else []),
                        ]
                    )
                day += int(rng.integers(1, 21))


GA_URL = (
    "https://raw.githubusercontent.com/devansh9-design/ga4-ecommerce-analytics/"
    "2374f9b83e914c2e066787447ec5fc76503a2233/data/marts/"
)
GA_FILES = {
    "mart_sessions.parquet": "d24670e5cd374ff6bef1c2d7c30a84b7178c3433a7854d656921c169a496703b",
    "mart_item_performance.parquet": "1f75420971d47b1870acaea11fffa1f47110788194600722cbb68764b381418e",
}


def fetch(folder: Path) -> None:
    """Download the documented public extracts to a local cache."""
    download(HILL_URL, HILL_SHA, folder / "hillstrom.csv")
    for name, checksum in GA_FILES.items():
        download(GA_URL + name, checksum, folder / name)
