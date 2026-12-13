"""Small, dependency-free interval plots for the Markdown reports.

Run after make real, make simulate and (for the targeting chart) make policy.
"""

import json
from html import escape
from pathlib import Path

OUT = Path("docs/figures")


def plot(key, title, caption, rows, scale=1, unit="$"):
    """Plot differences from zero on one shared signed axis per outcome."""
    height = 119 + len(rows) * 47
    left = min(0, min(v["low"] * scale for _, v in rows))
    right = max(0, max(v["high"] * scale for _, v in rows))

    def pos(x):
        return 205 + 395 * (x - left) / (right - left)

    def fmt(x):
        return f"{x * scale:+.2f} pp" if unit == "pp" else f"{x:+.3f}"

    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 900 {height}" role="img">',
        f"<title>{escape(title)}</title>",
        f'<rect width="900" height="{height}" rx="10" fill="#f4f7f9"/>',
        '<g font-family="Arial, sans-serif" fill="#123448">',
    ]

    def label(x, y, content, size, weight=400, color="#123448"):
        parts.append(
            f'<text x="{x}" y="{y}" font-size="{size}" font-weight="{weight}" fill="{color}">{escape(content)}</text>'
        )

    label(24, 33, title, 21, 700)
    label(24, 57, caption, 14, color="#476275")
    label(655, 85, "Change    [ lower, upper ]", 13, 600)
    zero = pos(0)
    label(zero - 4, 85, "0", 13, 600)
    parts.append(f'<path d="M{zero},91 V{height - 14}" stroke="#718894" stroke-dasharray="4,4"/>')
    for i, (name, v) in enumerate(rows):
        y = 115 + i * 47
        a, x, b = [pos(v[k] * scale) for k in ["low", "effect", "high"]]
        color = "#007b70" if v["low"] > 0 else "#b44b30" if v["high"] < 0 else "#47699a"
        label(24, y + 5, name, 15, 600)
        parts.append(
            f'<path d="M{a}, {y - 6} v12 M{a},{y} H{b} M{b},{y - 6} v12" stroke="{color}" stroke-width="3"/>'
        )
        parts.append(f'<circle cx="{x}" cy="{y}" r="6" fill="{color}"/>')
        label(
            635, y + 5, f"{fmt(v['effect'])}   [{fmt(v['low'])}, {fmt(v['high'])}]", 14, 600, color
        )
    (OUT / f"{key}.svg").write_text("\n".join(parts + ["</g></svg>"]) + "\n")


def read(name):
    return json.loads(Path(f"reports/{name}.json").read_text())


if __name__ == "__main__":
    OUT.mkdir(exist_ok=True, parents=True)
    c = read("checkout_clean")
    s = read("shipping_clean")
    e = read("email")
    if not e["source"].startswith("Hillstrom"):
        raise ValueError("Rebuild using the real Hillstrom CSV before publishing")
    plot(
        "checkout",
        "Checkout completion by preferred device",
        "Synthetic randomized test  /  95% intervals in percentage points  /  Device splits are exploratory",
        [("All customers", c["estimates"][0]), *c["exploratory"].items()],
        100,
        "pp",
    )
    plot(
        "email",
        "Two-week revenue per assigned customer",
        "Hillstrom randomized trial  /  USD versus no email  /  97.5% intervals for the two primary contrasts",
        [(r["arm"], r) for r in e["estimates"] if r["confirmatory"]],
    )
    plot(
        "shipping",
        "What an extra sale costs",
        "Synthetic randomized test  /  USD per assigned visitor  /  95% intervals",
        [(r["metric"].title(), r) for r in s["estimates"] if r["metric"] in ("profit", "revenue")],
    )
    if Path("reports/policy.json").exists():
        p = read("policy")
        if p["source"].startswith("Hillstrom"):
            plot(
                "policy",
                "Targeting versus no email",
                "Hillstrom evaluation split  /  Incremental contribution in USD per eligible customer  /  95% intervals",
                [(r["policy"], r) for r in p["policies"] if r["policy"] != "No email"],
            )
