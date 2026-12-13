"""Metrics for session-grain data. Never re-use store filters on experiment data."""

import numpy as np
import pandas as pd

SHORT = ["Session", "Product view", "Add to cart", "Checkout", "Purchase"]
LONG = SHORT[:-1] + ["Shipping info", "Payment info", "Purchase"]


def ratio(a: float, b: float) -> float:
    return a / b if b else np.nan


def kpis(s: pd.DataFrame) -> dict:
    """Compute distinct customers within the supplied slice, including zero spend."""
    u = s.groupby("uid").agg(
        orders=("orders", "sum"), paid=("purchased", "max"), revenue=("revenue", "sum")
    )
    n = len(u)
    payers = u.orders.gt(0).sum()
    revenue = u.revenue.sum()
    orders = u.orders.sum()
    top = u.revenue.nlargest(int(np.ceil(0.1 * n))).sum()
    return dict(
        users=n,
        sessions=len(s),
        views=s.views.sum(),
        buyers=u.paid.sum(),
        conversion=ratio(u.paid.sum(), n),
        revenue=revenue,
        orders=orders,
        sessions_per_user=ratio(len(s), n),
        rpu=ratio(revenue, n),
        revenue_per_payer=ratio(revenue, payers),
        aov=ratio(revenue, orders),
        orders_per_user=ratio(orders, n),
        repeat_rate=ratio((u.orders >= 2).sum(), payers),
        top_decile_share=ratio(top, revenue),
        returning_session_share=ratio(s.audience.eq("Returning").sum(), len(s)),
    )


def breakdown(s: pd.DataFrame, by: str) -> pd.DataFrame:
    """Period and segment totals. Distinct people are nonadditive."""
    if by == "week":
        s = s.assign(week=s.day.dt.to_period("W").dt.start_time)
    return pd.DataFrame([{by: key, **kpis(g)} for key, g in s.groupby(by, observed=True)])


def funnel(s: pd.DataFrame, extended: bool = False) -> pd.DataFrame:
    """One count per session per reached stage. Stage zero lacks a recorded start."""
    names = LONG if extended else SHORT
    n = pd.Series([(s.stage >= i).sum() for i in range(1, len(names) + 1)])
    return pd.DataFrame(
        dict(
            step=names,
            sessions=n,
            advance=n / n.shift().replace(0, np.nan),
            lost=n.shift() - n,
            drop=1 - n / n.shift().replace(0, np.nan),
            overall=n / (n[0] or np.nan),
        )
    )


def friction(s: pd.DataFrame, extended: bool, by: str) -> pd.DataFrame:
    """Break down closed-path abandonment and revenue for each segment."""
    if by == "week":
        s = s.assign(week=s.day.dt.to_period("W").dt.start_time)
    records = []
    for key, g in s.groupby(by, observed=True):
        counts = funnel(g, extended).sessions
        carts, starts, paid = counts[2], counts[3], counts.iloc[-1]
        records.append(
            {
                by: key,
                "sessions": len(g),
                "carts": carts,
                "checkouts": starts,
                "completed": paid,
                "cart_abandonment": 1 - ratio(paid, carts),
                "checkout_abandonment": 1 - ratio(paid, starts),
                "revenue": g.revenue.sum(),
            }
        )
    return pd.DataFrame(records)


def retention(s: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Weekly activity by first-observed Monday cohort. Mask incomplete follow-up."""
    first = s.groupby("uid").day.transform("min").dt.to_period("W").dt.start_time
    age = (s.day - first).dt.days // 7
    t = s.assign(cohort=first, age=age)
    counts = t.groupby(["cohort", "age"]).uid.nunique().unstack(fill_value=0)
    last = s.day.max()
    counts = counts.reindex(columns=range(1 + (last - first.min()).days // 7), fill_value=0)
    size = counts[0]
    rates = counts.div(size, axis=0)
    for j in rates:
        rates.loc[rates.index + pd.Timedelta(days=7 * j + 6) > last, j] = np.nan
    u = t.groupby(["cohort", "uid"])[["orders", "revenue"]].sum()
    summary = u.groupby(level=0).sum().assign(users=size)
    summary["rpu"] = summary.revenue / size
    summary["repeat_rate"] = u.orders.ge(2).groupby(level=0).sum() / u.orders.gt(0).groupby(
        level=0
    ).sum().replace(0, np.nan)
    return rates, summary
