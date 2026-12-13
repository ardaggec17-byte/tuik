"""Births and deaths in Türkiye per year.

Needs matplotlib: pip install "tuik[examples]". Run from the repository root:
python examples/births_deaths.py
"""

from pathlib import Path

import matplotlib.pyplot as plt

import tuik

INK, MUTED, GRID = "#191919", "#666666", "#e7e7e7"
BIRTHS, DEATHS = "#257de0", "#f47230"

births = tuik.get("births")
deaths = tuik.get("deaths")

fig, ax = plt.subplots(figsize=(9, 5))
for df, column, color, name in (
    (births, "births", BIRTHS, "Births"),
    (deaths, "deaths", DEATHS, "Deaths"),
):
    x, y = df["year"], df[column] / 1e6
    ax.plot(x, y, color=color, linewidth=2)
    ax.plot(x.iloc[-1], y.iloc[-1], "o", color=color, markersize=6)
    ax.annotate(
        f"{name}\n{int(df[column].iloc[-1]):,}",
        (x.iloc[-1], y.iloc[-1]),
        xytext=(8, 0),
        textcoords="offset points",
        va="center",
        fontsize=9,
        color=INK,
    )

ax.set_ylim(0, 1.5)
ax.set_xlim(births["year"].min() - 0.5, births["year"].max() + 2.5)
first, last = int(births["year"].min()), int(births["year"].max())
ax.set_xticks(range(first, last + 1, 2))
ax.set_yticks([0, 0.5, 1.0, 1.5], ["0", "0.5M", "1.0M", "1.5M"], color=MUTED, fontsize=9)
ax.tick_params(axis="x", colors=MUTED, labelsize=9, length=0)
ax.tick_params(axis="y", length=0)
ax.grid(axis="y", color=GRID, linewidth=0.8)
ax.set_axisbelow(True)
for side in ("top", "right", "left"):
    ax.spines[side].set_visible(False)
ax.spines["bottom"].set_color("#c2c2c2")
ax.set_title(
    "Fewer babies every year: births and deaths in Türkiye",
    loc="left",
    fontsize=13,
    color=INK,
)
ax.text(
    0,
    -0.12,
    'Source: TÜİK, via tuik.get("births") and tuik.get("deaths")',
    transform=ax.transAxes,
    fontsize=8,
    color=MUTED,
)
fig.tight_layout()
fig.savefig(Path(__file__).with_name("births_deaths.png"), dpi=150)
