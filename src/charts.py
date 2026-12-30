"""Static charts for the briefing note, report and README (PNG, light background)."""
from __future__ import annotations

import json
import textwrap
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.dates
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import pyproj
import shapely
from matplotlib.patches import Patch
from shapely.geometry import shape

from .exposure import SHORT, TOTAL
from .statcan import ABBR, PROVINCES

# Categorical slots in fixed order (validated for colour-vision deficiency), text and grid inks.
BLUE, ORANGE, AQUA = "#257de0", "#f47230", "#00b894"
INK, INK2, GRID, MUTED, EMPTY = "#191919", "#666666", "#e6e6e6", "#9c9c9c", "#efefef"
# Sequential blue ramp, steps 150, 300, 450, 550, 700 of the same palette.
RAMP = ["#b6d5f8", "#6aabf1", "#257de0", "#1b64be", "#0e3d7e"]

plt.rcParams.update({
    "font.family": "DejaVu Sans", "font.size": 9, "axes.edgecolor": GRID, "axes.labelcolor": INK2,
    "xtick.color": INK2, "ytick.color": INK2, "axes.titlesize": 10, "axes.titleweight": "bold",
    "axes.titlecolor": INK, "axes.spines.top": False, "axes.spines.right": False,
    "axes.grid": True, "grid.color": GRID, "grid.linewidth": 0.6, "axes.axisbelow": True,
    "savefig.dpi": 200, "savefig.bbox": "tight", "legend.frameon": False,
})


def _finish(fig, source: str, out: Path) -> Path:
    """Lay out the plot above a source note (wrapped to the figure width), save, close."""
    w, h = fig.get_size_inches()
    lines = textwrap.wrap(source, width=int(w * 18.5))
    fig.tight_layout(rect=(0, (0.08 + 0.13 * len(lines)) / h, 1, 1))
    fig.text(0.005, 0.02 / h, "\n".join(lines), fontsize=7, color=INK2, ha="left", va="bottom", linespacing=1.35)
    fig.savefig(out)
    plt.close(fig)
    return out


def exposure_map(pt: pd.DataFrame, geojson: Path, out: Path) -> Path:
    """Choropleth of US-bound exports as a share of provincial GDP."""
    feats = json.loads(geojson.read_text(encoding="utf-8"))["features"]
    lambert = pyproj.Transformer.from_crs("EPSG:4326", "EPSG:3347", always_xy=True)  # Statistics Canada Lambert
    vals = pt.set_index("province")["us_exports_pct_gdp"]
    bins = [0, 10, 15, 20, 25, np.inf]
    labels = ["Under 10%", "10% to 15%", "15% to 20%", "20% to 25%", "25% or more"]
    fig, ax = plt.subplots(figsize=(7.2, 5.0))
    centres = {}
    for f in feats:
        p = f["properties"]
        if p.get("adm0_a3") != "CAN":
            continue
        name = p["name"].replace("Québec", "Quebec")
        geom = shapely.transform(shape(f["geometry"]), lambda xy: np.column_stack(lambert.transform(xy[:, 0], xy[:, 1])))
        if name in vals.index:
            k = int(np.digitize(vals[name], bins)) - 1
            color = RAMP[k]
            biggest = max(getattr(geom, "geoms", [geom]), key=lambda g: g.area)
            centres[name] = (biggest.representative_point(), k)
        else:
            color = EMPTY
        for poly in getattr(geom, "geoms", [geom]):
            ax.fill(*poly.exterior.xy, color=color, ec="white", lw=0.6)
    # Labels: inside large provinces, outside (with a leader line) for the three Maritime provinces.
    offsets = {"Prince Edward Island": (6.2e5, 0.9e5), "Nova Scotia": (5.6e5, -1.5e5), "New Brunswick": (-1.0e5, -5.5e5),
               "Newfoundland and Labrador": (-0.4e5, 1.6e5)}
    for name, (pt_, k) in centres.items():
        txt = f"{ABBR[name]}\n{vals[name]:.1f}%"
        if name in ("Prince Edward Island", "Nova Scotia", "New Brunswick"):
            dx, dy = offsets[name]
            ax.annotate(txt, (pt_.x, pt_.y), xytext=(pt_.x + dx, pt_.y + dy), fontsize=7.5, color=INK, ha="center", va="center",
                        arrowprops=dict(arrowstyle="-", color=INK2, lw=0.6))
        else:
            dx, dy = offsets.get(name, (0.0, 0.0))
            ax.text(pt_.x + dx, pt_.y + dy, txt, fontsize=7.5, ha="center", va="center", color="white" if k >= 2 else INK)
    ax.set_aspect("equal")
    ax.axis("off")
    handles = [Patch(color=c, label=l) for c, l in zip(RAMP, labels)] + [Patch(color=EMPTY, label="Territories (not covered)")]
    ax.legend(handles=handles, loc="upper right", fontsize=7.5, title="US-bound exports, % of GDP", title_fontsize=7.5,
              alignment="left", handlelength=1.2, borderaxespad=0.2)
    ax.set_title("Exports to the United States as a share of provincial GDP, 2025", loc="left")
    return _finish(fig, "Domestic exports to the US (customs basis) over GDP at market prices. Adapted from Statistics Canada, "
                   "Tables 12-10-0175-01 and 36-10-0222-01; boundaries: Natural Earth.", out)


def us_vs_other(trade: pd.DataFrame, out: Path) -> Path:
    t = trade[(trade.flow == "Domestic export") & (trade["product"] == TOTAL)].groupby("month")[["us", "non_us"]].sum()
    sm = t.rolling(3).mean()
    idx = 100 * sm / sm[sm.index.year == 2024].mean()
    idx = idx[idx.index >= "2023-01-01"]
    fig, ax = plt.subplots(figsize=(7.2, 3.0))
    for col, color, name in (("us", BLUE, "To the United States"), ("non_us", ORANGE, "To all other countries")):
        ax.plot(idx.index, idx[col], color=color, lw=2)
        ax.annotate(f"{name} {idx[col].iloc[-1]:.0f}", (idx.index[-1], idx[col].iloc[-1]), xytext=(5, 0),
                    textcoords="offset points", fontsize=8, color=INK, va="center")
    ax.axvline(pd.Timestamp("2025-03-01"), color=INK2, lw=0.8, ls="--")
    ax.text(pd.Timestamp("2025-03-15"), ax.get_ylim()[1], "US tariffs from March 2025", fontsize=7.5, color=INK2, va="top")
    ax.axhline(100, color=MUTED, lw=0.6)
    ax.set_xlim(pd.Timestamp("2023-01-01"), pd.Timestamp("2027-09-01"))
    ax.set_xticks([pd.Timestamp(f"{y}-01-01") for y in range(2023, 2027)])
    ax.xaxis.set_major_formatter(matplotlib.dates.DateFormatter("%Y"))
    ax.grid(axis="x", visible=False)
    ax.set_title("Canada's merchandise exports by destination (2024 average = 100)", loc="left")
    return _finish(fig, "Ten provinces, domestic exports, current dollars, three-month moving average, Jan 2023 to Oct 2026. "
                   "Adapted from Statistics Canada, Table 12-10-0175-01.", out)


def event_study(es: pd.DataFrame, out: Path) -> Path:
    fig, ax = plt.subplots(figsize=(7.2, 3.0))
    x = np.arange(len(es))
    lo, hi = es.pct - es.pct_lo, es.pct_hi - es.pct
    ax.errorbar(x[~es.base], es.pct[~es.base], yerr=[lo[~es.base], hi[~es.base]], fmt="o", color=BLUE, ms=5,
                elinewidth=1.4, capsize=0)
    ax.plot(x[es.base], es.pct[es.base], "o", mfc="white", mec=BLUE, ms=6)
    ax.annotate("Base quarter", (x[es.base][0], 0), xytext=(0, 10), textcoords="offset points", fontsize=7.5, color=INK2, ha="center")
    ax.axhline(0, color=MUTED, lw=0.8)
    q1 = list(es.quarter).index("2025Q1")
    ax.axvline(q1 - 0.5, color=INK2, lw=0.8, ls="--")
    ax.text(q1 - 0.4, ax.get_ylim()[1], "Tariffs from March 2025", fontsize=7.5, color=INK2, va="top")
    ax.set_xticks(x, [f"{q[4:]}\n{q[:4]}" if q.endswith("Q1") else q[4:] for q in es.quarter], fontsize=7.5)
    ax.set_ylabel("% difference vs base quarter")
    ax.grid(axis="x", visible=False)
    ax.set_title("US-bound exports relative to exports elsewhere, by quarter", loc="left")
    return _finish(fig, "Point estimates with 95% confidence intervals; same province, product and month comparison; "
                   "base 2024 Q3. Author's estimates, adapted from Statistics Canada, Table 12-10-0175-01.", out)


def product_effects(bp: pd.DataFrame, out: Path) -> Path:
    d = bp.sort_values("pct", ascending=False).reset_index(drop=True)
    fig, ax = plt.subplots(figsize=(7.2, 3.4))
    y = np.arange(len(d))
    sig = (d.pct_hi < 0) | (d.pct_lo > 0)
    ax.hlines(y, d.pct_lo, d.pct_hi, color=BLUE, lw=1.6)
    ax.plot(d.pct[sig], y[sig], "o", color=BLUE, ms=6)
    ax.plot(d.pct[~sig], y[~sig], "o", mfc="white", mec=BLUE, ms=6)
    for yi, r in zip(y, d.itertuples()):
        ax.text(max(r.pct_hi, 0) + 2, yi, f"{r.pct:+.0f}%", fontsize=7.5, color=INK, va="center")
    ax.axvline(0, color=MUTED, lw=0.8)
    ax.set_yticks(y, d.label, fontsize=8)
    ax.set_xlabel("Change in US-bound exports relative to exports elsewhere since March 2025 (%)")
    ax.set_xlim(-80, 40)
    ax.grid(axis="y", visible=False)
    ax.set_title("Shift away from the US market, by product", loc="left")
    return _finish(fig, "Filled dots: 95% interval excludes zero; hollow dots: it does not. Jan 2023 to Oct 2026. "
                   "Author's estimates, adapted from Statistics Canada, Table 12-10-0175-01.", out)


def scenario_by_province(bp: pd.DataFrame, gdp: pd.DataFrame, out: Path, year: int = 2025) -> Path:
    d = bp[bp.abbr != "CAN"].copy()
    g = gdp[gdp.year == year].set_index("province")["gdp_millions"]
    for e in ("direct", "indirect", "induced"):
        d[e] = 100 * d[f"gdp_within_{e}"] / d.province.map(g)
    d = d.sort_values("gdp_within_pct_of_gdp")
    fig, ax = plt.subplots(figsize=(7.2, 3.3))
    left = np.zeros(len(d))
    for e, color, name in (("direct", BLUE, "Direct"), ("indirect", ORANGE, "Suppliers (indirect)"),
                           ("induced", AQUA, "Household spending (induced)")):
        ax.barh(d.abbr, d[e], left=left, color=color, height=0.62, label=name, edgecolor="white", linewidth=1)
        left += d[e].values
    for yi, r in enumerate(d.itertuples()):
        ax.text(r.gdp_within_pct_of_gdp + 0.03, yi, f"{r.gdp_within_pct_of_gdp:.2f}%", fontsize=7.5, color=INK, va="center")
    ax.set_xlabel("GDP lost inside the province, % of 2025 provincial GDP")
    ax.grid(axis="y", visible=False)
    ax.legend(loc="lower right", fontsize=7.5)
    ax.set_xlim(0, d.gdp_within_pct_of_gdp.max() * 1.15)
    ax.set_title("GDP at risk from a 10% drop in US-bound exports", loc="left")
    return _finish(fig, "Within-province effects of a 10% drop in each province's 2025 US-bound exports, 2023 input-output "
                   "multipliers. Author's estimates, adapted from Statistics Canada, Tables 12-10-0175-01, 36-10-0113-01, "
                   "36-10-0711-01, 36-10-0222-01.", out)
