"""What a drop in US-bound exports would mean for GDP and jobs, province by province.

1. Shock: the drop (10% by default, set per product in config/scenarios.yaml) times each province's
   2025 US-bound domestic exports of each product section (table 12-10-0175-01).
2. Industry split: each product section is made by one or more input-output industries. Mixed sections
   (energy, farm and food, forestry) are split across their industries in proportion to each industry's
   2023 output in that province. Output = GDP by industry (table 36-10-0711-01) divided by the industry's
   GDP-to-output ratio (its direct GDP multiplier in table 36-10-0113-01). Output, not GDP, is used because
   an export value is a gross output value: weighting by GDP would understate refineries and food plants,
   which add little value per dollar of sales.
3. Effects: shock times Statistics Canada's 2023 provincial multipliers (table 36-10-0113-01), split into
   direct, indirect (suppliers) and induced (household spending). "Within province" effects stay in the
   exporting province; "all provinces" effects add the rest of Canada, so the difference is the spillover.

Jobs multipliers are jobs per million dollars of output (a count of jobs, not full-time equivalents); every
other multiplier is per dollar of output.
"""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd
import yaml

from .exposure import EXCLUDED_PRODUCTS, annual
from .statcan import ABBR, PROVINCES, RAW, load_extract, tidy

MINING = "Mining, quarrying, and oil and gas extraction"
MFG = "Manufacturing"
IO_INDUSTRIES = ["Crop and animal production", "Forestry and logging", "Fishing, hunting and trapping", MINING,
                 "Utilities", MFG]
VARIABLES = {"Output": "output", "Gross domestic product (GDP) at basic prices": "gdp", "Labour income": "labour_income",
             "Jobs": "jobs", "International imports": "imports"}
TYPES = {"Direct multiplier": "direct", "Indirect multiplier": "indirect", "Simple multiplier": "simple",
         "Induced multiplier": "induced", "Total multiplier": "total", "Type I multiplier": "type_i",
         "Type II multiplier": "type_ii"}
COVERAGE = {"Within province": "within", "All provinces": "all_provinces"}
EFFECTS = ["direct", "indirect", "induced"]
MEASURES = ["output", "gdp", "labour_income", "jobs"]
WEIGHT_YEAR = 2023

# Product section -> (industry in the GDP-by-industry table, input-output industry). A section with one
# input-output industry needs no weights.
PRODUCT_MAP = {
    "Farm, fishing and intermediate food products": [
        ("Crop and animal production", "Crop and animal production"),
        ("Fishing, hunting and trapping", "Fishing, hunting and trapping"),
        ("Food manufacturing", MFG)],
    "Energy products": [
        ("Oil and gas extraction", MINING), ("Coal mining", MINING),
        ("Electric power generation, transmission and distribution", "Utilities"),
        ("Petroleum and coal product manufacturing", MFG)],
    "Metal ores and non-metallic minerals": [(None, MINING)],
    "Forestry products and building and packaging materials": [
        ("Forestry and logging", "Forestry and logging"), ("Wood product manufacturing", MFG),
        ("Paper manufacturing", MFG)],
}
DEFAULT_MAP = [(None, MFG)]   # every other section is manufactured goods


def multipliers(raw_dir: Path = RAW) -> pd.DataFrame:
    t = tidy(load_extract("io", raw_dir))
    out = pd.DataFrame({"province": t["Geography"], "industry": t["Industry"], "variable": t["Variable"].map(VARIABLES),
                        "type": t["Multiplier type"].map(TYPES), "coverage": t["Geographical coverage"].map(COVERAGE),
                        "value": t["value"].astype(float)})
    if out[["variable", "type", "coverage"]].isna().any().any():
        raise ValueError("unmapped labels in the multiplier extract")
    return out


def lookup(m: pd.DataFrame) -> dict:
    return {(r.province, r.industry, r.variable, r.type, r.coverage): r.value for r in m.itertuples()}


def industry_gdp(raw_dir: Path = RAW, year: int = WEIGHT_YEAR) -> pd.DataFrame:
    t = tidy(load_extract("gdp_industry", raw_dir))
    t = t[t["ref_period"].str.startswith(str(year))]
    return pd.DataFrame({"province": t["Geography"], "naics": t["North American Industry Classification System (NAICS)"],
                         "gdp_millions": t["value"].astype(float)})


def products(trade: pd.DataFrame) -> list[str]:
    return sorted(p for p in trade["product"].unique() if p not in EXCLUDED_PRODUCTS)


def weights(trade: pd.DataFrame, m: pd.DataFrame, gi: pd.DataFrame) -> pd.DataFrame:
    """Share of each product section's exports assigned to each input-output industry, by province."""
    lk = lookup(m)
    g = gi.set_index(["province", "naics"])["gdp_millions"]
    rows = []
    for p in PROVINCES:
        for s in products(trade):
            parts = PRODUCT_MAP.get(s, DEFAULT_MAP)
            w = dict.fromkeys(IO_INDUSTRIES, 0.0)
            basis = "single industry"
            if len(parts) == 1:
                w[parts[0][1]] = 1.0
            else:
                out = {}
                for naics, io in parts:
                    ratio = lk[(p, io, "gdp", "direct", "within")]
                    out[naics] = (io, g.loc[(p, naics)] / ratio)
                total = sum(v for _, v in out.values())
                if total <= 0:
                    w[parts[0][1]] = 1.0
                    basis = "no output in any industry: first industry"
                else:
                    for io, v in out.values():
                        w[io] += v / total
                    basis = f"{WEIGHT_YEAR} output"
            rows.append({"province": p, "product": s, **w, "basis": basis})
    return pd.DataFrame(rows)


def effective(w: pd.DataFrame, m: pd.DataFrame) -> pd.DataFrame:
    """Export-weighted multiplier for each province, product, measure, effect and coverage."""
    lk = lookup(m)
    rows = []
    for r in w.to_dict("records"):
        p, s = r["province"], r["product"]
        for v in MEASURES:
            for c in COVERAGE.values():
                # Totals use the published total multipliers; the three effects use the published components,
                # which can differ from the total by rounding (multipliers carry three decimals).
                for e in EFFECTS + ["total"]:
                    rows.append({"province": p, "product": s, "measure": v, "coverage": c, "effect": e,
                                 "multiplier": sum(r[i] * lk[(p, i, v, e, c)] for i in IO_INDUSTRIES)})
    return pd.DataFrame(rows)


def load_scenarios(path: Path, product_list: list[str]) -> list[dict]:
    cfg = yaml.safe_load(path.read_text(encoding="utf-8"))
    out = []
    for s in cfg["scenarios"]:
        drop = {p: float(s.get("default_drop_pct", 0)) for p in product_list}
        for p, v in (s.get("drop_pct_by_product") or {}).items():
            if p not in drop:
                raise KeyError(f"scenario {s['id']}: unknown product section '{p}'")
            drop[p] = float(v)
        if any(not 0 <= v <= 100 for v in drop.values()):
            raise ValueError(f"scenario {s['id']}: drops must be between 0 and 100 percent")
        out.append({"id": s["id"], "name": s["name"], "drop_pct": drop})
    return out


def shocks(trade: pd.DataFrame, drop_pct: dict[str, float], year: int = 2025) -> pd.DataFrame:
    a = annual(trade, year)
    us = a[(a.flow == "Domestic export") & (a["product"].isin(drop_pct))][["province", "product", "us"]].copy()
    us["us_exports_millions"] = us["us"] / 1000
    us["drop_pct"] = us["product"].map(drop_pct)
    us["shock_millions"] = us["us_exports_millions"] * us["drop_pct"] / 100
    return us.drop(columns="us").reset_index(drop=True)


def impacts(sh: pd.DataFrame, eff: pd.DataFrame) -> pd.DataFrame:
    """Effects of each province-product shock. Dollar measures in $ millions, jobs as a count."""
    d = eff.merge(sh[["province", "product", "shock_millions"]], on=["province", "product"], how="inner")
    d["value"] = d["shock_millions"] * d["multiplier"]          # jobs multiplier is per $1M, so shock in $M gives jobs
    return d


def by_province(imp: pd.DataFrame, g: pd.DataFrame, e: pd.DataFrame, sh: pd.DataFrame, year: int = 2025) -> pd.DataFrame:
    tot = imp[imp.effect == "total"].pivot_table(index="province", columns=["measure", "coverage"], values="value", aggfunc="sum")
    comp = imp[(imp.coverage == "within") & (imp.measure == "gdp")].pivot_table(index="province", columns="effect", values="value", aggfunc="sum")
    gdp_y = g[g.year == year].set_index("province")["gdp_millions"]
    emp_y = e[e.year == year].set_index("province")["employment_thousands"] * 1000
    rows = []
    for p in PROVINCES:
        r = {"province": p, "abbr": ABBR[p], "shock_millions": sh[sh.province == p].shock_millions.sum()}
        for v in MEASURES:
            r[f"{v}_within"] = tot.loc[p, (v, "within")]
            r[f"{v}_spillover"] = tot.loc[p, (v, "all_provinces")] - tot.loc[p, (v, "within")]
            r[f"{v}_all_provinces"] = tot.loc[p, (v, "all_provinces")]
        for eff in EFFECTS:
            r[f"gdp_within_{eff}"] = comp.loc[p, eff]
        r["gdp_within_pct_of_gdp"] = 100 * r["gdp_within"] / gdp_y.loc[p]
        r["jobs_within_pct_of_employment"] = 100 * r["jobs_within"] / emp_y.loc[p]
        rows.append(r)
    out = pd.DataFrame(rows)
    total = {"province": "Canada (10 provinces)", "abbr": "CAN"}
    for c in out.columns[2:]:
        if not c.endswith("_pct_of_gdp") and not c.endswith("_pct_of_employment"):
            total[c] = out[c].sum()
    total["gdp_within_pct_of_gdp"] = 100 * total["gdp_all_provinces"] / gdp_y.loc[PROVINCES].sum()
    total["jobs_within_pct_of_employment"] = 100 * total["jobs_all_provinces"] / emp_y.loc[PROVINCES].sum()
    return pd.concat([out, pd.DataFrame([total])], ignore_index=True)


def by_product(imp: pd.DataFrame, sh: pd.DataFrame) -> pd.DataFrame:
    t = imp[(imp.effect == "total") & (imp.coverage == "all_provinces")]
    out = t.pivot_table(index="product", columns="measure", values="value", aggfunc="sum")
    out["shock_millions"] = sh.groupby("product").shock_millions.sum()
    out["gdp_per_dollar"] = out["gdp"] / out["shock_millions"]
    out["jobs_per_million"] = out["jobs"] / out["shock_millions"]
    return out.reset_index().sort_values("gdp", ascending=False)


def checks(m: pd.DataFrame, w: pd.DataFrame, eff: pd.DataFrame) -> list[dict]:
    lk = lookup(m)
    bad = []
    n = 0
    for (p, i, v, t, c), val in lk.items():
        if t != "direct":
            continue
        n += 1
        g = lambda tt, cc=c: lk.get((p, i, v, tt, cc))
        if abs(g("direct") + g("indirect") - g("simple")) > 0.0011:
            bad.append(f"direct+indirect != simple {p}/{i}/{v}/{c}")
        if abs(g("simple") + g("induced") - g("total")) > 0.0011:
            bad.append(f"simple+induced != total {p}/{i}/{v}/{c}")
        if c == "within" and g("total") > g("total", "all_provinces") + 0.0005:
            bad.append(f"within above all provinces {p}/{i}/{v}")
    wsum = w[IO_INDUSTRIES].sum(axis=1)
    tot = eff[eff.effect == "total"].set_index(["province", "product", "measure", "coverage"])["multiplier"]
    parts = eff[eff.effect != "total"].groupby(["province", "product", "measure", "coverage"])["multiplier"].sum()
    return [
        {"check": "published multipliers add up (direct + indirect = simple, simple + induced = total, within <= all provinces)",
         "passed": not bad, "detail": f"{n} province-industry-variable-coverage groups" + (f"; {bad[:5]}" if bad else "")},
        {"check": "industry weights for each province and product add to 1", "passed": bool(np.allclose(wsum, 1)),
         "detail": f"{len(w)} rows, sums {wsum.min():.6f} to {wsum.max():.6f}"},
        {"check": "effective multipliers: direct + indirect + induced = total, within rounding",
         "passed": bool((parts - tot.loc[parts.index]).abs().max() <= 0.0021),
         "detail": f"{len(tot)} combinations, largest gap {(parts - tot.loc[parts.index]).abs().max():.4f}"},
    ]
