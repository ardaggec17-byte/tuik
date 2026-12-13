"""Population pyramid of Türkiye: the latest year, with 2007 as an outline.

Needs matplotlib: pip install "tuik[examples]". Run from the repository root:
python examples/population_pyramid.py
"""

from pathlib import Path

import matplotlib.pyplot as plt

import tuik

INK, MUTED, GRID = "#191919", "#666666", "#e7e7e7"
MALE, FEMALE = "#257de0", "#f47230"

ages = tuik.population_by_age()
latest = int(ages["year"].max())
now = ages[ages["year"] == latest].sort_values("age_min")
then = ages[ages["year"] == 2007].set_index("age_group").reindex(now["age_group"])

y = range(len(now))
million = 1e6
fig, ax = plt.subplots(figsize=(9, 7))
ax.barh(y, -now["male"] / million, height=0.8, color=MALE, label=f"Male, {latest}")
ax.barh(y, now["female"] / million, height=0.8, color=FEMALE, label=f"Female, {latest}")
# 2007 as a thin outline: the same bars a generation earlier
ax.step(-then["male"] / million, y, where="mid", color=INK, linewidth=1.2, label="2007")
ax.step(then["female"] / million, y, where="mid", color=INK, linewidth=1.2)

ax.set_yticks(list(y), now["age_group"], color=MUTED, fontsize=9)
ticks = [-4, -3, -2, -1, 0, 1, 2, 3, 4]
ax.set_xticks(ticks, [f"{abs(t)}M" for t in ticks], color=MUTED, fontsize=9)
ax.set_xlim(-4.2, 4.2)
ax.axvline(0, color="#c2c2c2", linewidth=1)
ax.grid(axis="x", color=GRID, linewidth=0.8)
ax.set_axisbelow(True)
for side in ("top", "right", "left", "bottom"):
    ax.spines[side].set_visible(False)
ax.tick_params(length=0)
ax.legend(frameon=False, loc="upper right", fontsize=9, labelcolor=INK)
ax.set_title(
    f"Türkiye is getting older: population by age group, {latest} vs 2007",
    loc="left",
    fontsize=13,
    color=INK,
)
ax.text(
    0,
    -0.08,
    "Source: TÜİK, via tuik.population_by_age()",
    transform=ax.transAxes,
    fontsize=8,
    color=MUTED,
)
fig.tight_layout()
fig.savefig(Path(__file__).with_name("population_pyramid.png"), dpi=150)
