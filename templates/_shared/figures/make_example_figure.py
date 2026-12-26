"""Draws figures/example.pdf from made-up numbers. Swap in your own data.
Run:  python figures/make_example_figure.py   (needs matplotlib)"""
from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

hours = list(range(0, 24, 3))
land = [2, 1, 1, 2, 4, 9, 8, 4]
sea = [5, 6, 6, 4, 3, 2, 3, 4]
fig, ax = plt.subplots(figsize=(5.2, 2.8))
ax.plot(hours, land, "-o", color="#b4531a", ms=4)
ax.plot(hours, sea, "-s", color="#1f5f8b", ms=4)
ax.text(15.8, 9.1, "Series A", color="#b4531a")
ax.text(4.2, 6.4, "Series B", color="#1f5f8b")
ax.set(xlabel="Hour", ylabel="Value (made-up data)", xticks=hours, ylim=(0, 10.5))
ax.spines[["top", "right"]].set_visible(False)
fig.tight_layout()
fig.savefig(Path(__file__).with_name("example.pdf"))
