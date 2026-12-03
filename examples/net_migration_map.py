"""Net internal migration rate by province, drawn with tuik.province_shapes().

Needs the map extra: pip install "tuik[geo]". Run from the repository root:
python examples/net_migration_map.py
"""

from pathlib import Path

import matplotlib.pyplot as plt
from matplotlib.colors import TwoSlopeNorm

import tuik

net = tuik.migration_summary(province="all")
year = int(net["year"].max())
net = net[net["year"] == year]

m = tuik.province_shapes().merge(net, on=["province_code", "province"])

limit = float(m["net_migration_rate"].abs().max())
fig, ax = plt.subplots(figsize=(16, 8))
m.plot(
    column="net_migration_rate",
    cmap="RdBu",
    norm=TwoSlopeNorm(vmin=-limit, vcenter=0, vmax=limit),
    edgecolor="white",
    linewidth=0.5,
    legend=True,
    legend_kwds={"label": "Net migration rate (per 1,000 people)", "shrink": 0.6},
    ax=ax,
)
ax.set_axis_off()
ax.set_title(
    f"Net internal migration rate by province, {year}\n"
    "red: more people left than arrived · blue: more arrived than left",
    fontsize=16,
)
ax.text(
    0.5,
    -0.02,
    "Source: TÜİK (Turkish Statistical Institute), via the tuik Python package",
    transform=ax.transAxes,
    ha="center",
    fontsize=10,
    color="#555555",
)

out = Path(__file__).with_name("net_migration_map.png")
fig.savefig(out, dpi=140, bbox_inches="tight")
print(f"saved {out}")
