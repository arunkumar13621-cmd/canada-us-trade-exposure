"""Did US-bound exports fall, relative to exports to other countries, after the US tariffs of March 2025?

Design: difference-in-differences within province, product and month. For each province p, product
section s and month t we observe exports to the United States and to all other countries. Comparing the
two destinations inside the same province-product-month cancels anything that hits both (prices, harvests,
plant shutdowns, the exchange rate). The question is whether the US side moved after March 2025.

Model, Poisson pseudo-maximum likelihood (PPML):
    E[X_psdt] = exp(a_psd + g_pst + b * US_d * Post_t)
With a fixed effect for every province-product-month (g_pst) and two destinations, PPML gives the same b as a
fractional logit of the US share of each province-product-month's exports, weighted by its total exports:
    E[share_pst] = logistic(a_ps + b * Post_t)
That form is estimated here (statsmodels GLM, binomial family) with standard errors clustered by
province-product. exp(b) - 1 is the change in US-bound exports relative to exports to other countries.
"""
from __future__ import annotations

import numpy as np
import pandas as pd
import statsmodels.api as sm
from scipy import stats

from .exposure import EXCLUDED_PRODUCTS, SHORT

TARIFF_START = pd.Timestamp("2025-03-01")   # US tariffs on Canadian goods took effect on March 4, 2025


def panel(trade: pd.DataFrame, start="2023-01-01", end=None) -> tuple[pd.DataFrame, dict]:
    ex = trade[(trade.flow == "Domestic export") & (~trade["product"].isin(EXCLUDED_PRODUCTS))]
    ex = ex[(ex.month >= pd.Timestamp(start)) & ((ex.month <= pd.Timestamp(end)) if end else True)].copy()
    ex["total"] = ex["us"] + ex["non_us"]
    n_rows = len(ex)
    ex = ex[ex.total > 0].copy()
    ex["share"] = ex["us"] / ex["total"]
    ex["cell"] = ex["province"] + " | " + ex["product"]
    rng = ex.groupby("cell")["share"].agg(["min", "max"])
    keep = rng[(rng["max"] - rng["min"]) > 0].index        # cells that are always 0% or 100% US carry no information
    info = {"rows": n_rows, "rows_with_exports": len(ex), "cells": ex.cell.nunique(), "cells_used": len(keep),
            "cells_dropped_no_variation": ex.cell.nunique() - len(keep)}
    ex = ex[ex.cell.isin(keep)].reset_index(drop=True)
    info["rows_used"] = len(ex)
    return ex, info


def _fit(p: pd.DataFrame, cols: dict[str, np.ndarray], weighted=True, month_effects=False):
    cells = pd.Categorical(p["cell"])
    X = pd.get_dummies(cells, prefix="cell", dtype=float)
    X.index = p.index
    for name, v in cols.items():
        X[name] = v
    if month_effects:
        for m in range(2, 13):
            X[f"moy_{m}"] = (p.month.dt.month == m).astype(float)
    w = (p["total"] / p["total"].mean()).values if weighted else np.ones(len(p))
    Xv, y = X.values, p["share"].values
    res = sm.GLM(y, Xv, family=sm.families.Binomial(), var_weights=w).fit(maxiter=200)
    V = cluster_cov(Xv, y, w, res.params, cells.codes)
    names = list(X.columns)
    out = {}
    for name in cols:
        i = names.index(name)
        b, se = float(res.params[i]), float(np.sqrt(V[i, i]))
        z = b / se
        out[name] = {"b": b, "se": se, "p": float(2 * stats.norm.sf(abs(z))),
                     "pct": 100 * (np.exp(b) - 1), "pct_lo": 100 * (np.exp(b - 1.96 * se) - 1),
                     "pct_hi": 100 * (np.exp(b + 1.96 * se) - 1)}
    return out, {"n": int(len(y)), "clusters": int(len(np.unique(cells.codes))), "converged": bool(res.converged)}


def cluster_cov(X: np.ndarray, y: np.ndarray, w: np.ndarray, beta: np.ndarray, groups: np.ndarray) -> np.ndarray:
    """Cluster-robust (sandwich) covariance for a weighted fractional logit, with the G/(G-1) correction."""
    mu = 1 / (1 + np.exp(-(X @ beta)))
    H = X.T @ (X * (w * mu * (1 - mu))[:, None])
    scores = X * (w * (y - mu))[:, None]
    G = np.unique(groups)
    S = np.vstack([scores[groups == g].sum(axis=0) for g in G])
    Hinv = np.linalg.inv(H)
    return Hinv @ (S.T @ S) @ Hinv * len(G) / (len(G) - 1)


def main_estimate(trade: pd.DataFrame, start="2023-01-01", post=TARIFF_START, drop=None, weighted=True,
                  month_effects=False, end=None, exclude=()) -> dict:
    p, info = panel(trade, start=start, end=end)
    if exclude:
        p = p[~p["product"].isin(exclude)].reset_index(drop=True)
    if drop is not None:
        p = p[~p.month.between(pd.Timestamp(drop[0]), pd.Timestamp(drop[1]))].reset_index(drop=True)
    est, fit = _fit(p, {"post": (p.month >= pd.Timestamp(post)).astype(float).values}, weighted, month_effects)
    return {**est["post"], **fit, **info, "start": str(pd.Timestamp(start).date()), "post_from": str(pd.Timestamp(post).date())}


def robustness(trade: pd.DataFrame) -> pd.DataFrame:
    specs = [
        ("Main: Jan 2023 to Oct 2026, value-weighted", dict()),
        ("Adding calendar-month effects", dict(month_effects=True)),
        ("Dropping Dec 2024 to Feb 2025 (shipments rushed ahead of tariffs)", dict(drop=("2024-12-01", "2025-02-01"))),
        ("Pre-period from Jun 2024 only (after the Trans Mountain expansion opened)", dict(start="2024-06-01")),
        ("Longer pre-period from Jan 2022", dict(start="2022-01-01")),
        ("Each province-product-month weighted equally", dict(weighted=False)),
        ("Placebo: fake start in Mar 2024, data to Feb 2025 only", dict(post="2024-03-01", end="2025-02-01")),
        ("Excluding metal and mineral products (gold price surge)", dict(exclude=("Metal and non-metallic mineral products",))),
        ("Excluding metal and mineral products and energy", dict(exclude=("Metal and non-metallic mineral products", "Energy products"))),
    ]
    rows = []
    for name, kw in specs:
        r = main_estimate(trade, **kw)
        rows.append({"specification": name, **{k: r[k] for k in ["pct", "pct_lo", "pct_hi", "b", "se", "p", "n", "clusters", "converged"]}})
    return pd.DataFrame(rows)


def by_group(trade: pd.DataFrame, group: str, start="2023-01-01") -> pd.DataFrame:
    """Separate post-tariff effect for each product (group='product') or province (group='province')."""
    p, _ = panel(trade, start=start)
    post = (p.month >= TARIFF_START).astype(float)
    levels = sorted(p[group].unique())
    cols = {lv: (post * (p[group] == lv)).values for lv in levels}
    est, fit = _fit(p, cols)
    rows = []
    for lv in levels:
        e = est[lv]
        base = p[(p[group] == lv) & (p.month.dt.year == 2024)]
        rows.append({group: lv, "label": SHORT.get(lv, lv), **{k: e[k] for k in ["pct", "pct_lo", "pct_hi", "b", "se", "p"]},
                     "us_share_2024_pct": 100 * base.us.sum() / base.total.sum(), "exports_2024_thousands": base.total.sum()})
    return pd.DataFrame(rows).sort_values("pct")


def event_study(trade: pd.DataFrame, start="2023-01-01", end="2026-09-01", base="2024Q3") -> pd.DataFrame:
    """Quarter-by-quarter US-versus-elsewhere gap relative to a base quarter (2024Q3, before any tariff news).
    Calendar-month effects are left out: with a dummy for every quarter they would be collinear."""
    p, _ = panel(trade, start=start, end=end)
    q = p.month.dt.to_period("Q").astype(str)
    quarters = sorted(q.unique())
    cols = {qq: (q == qq).astype(float).values for qq in quarters if qq != base}
    est, fit = _fit(p, cols)
    rows = [{"quarter": base, "pct": 0.0, "pct_lo": 0.0, "pct_hi": 0.0, "b": 0.0, "se": 0.0, "p": np.nan, "base": True}]
    rows += [{"quarter": qq, **{k: est[qq][k] for k in ["pct", "pct_lo", "pct_hi", "b", "se", "p"]}, "base": False} for qq in cols]
    return pd.DataFrame(rows).sort_values("quarter").reset_index(drop=True)


def implied_share(us_share_pct: float, pct_effect: float) -> float:
    """US share after a relative change in US-bound exports, other destinations unchanged."""
    s, f = us_share_pct / 100, 1 + pct_effect / 100
    return 100 * s * f / (1 - s + s * f)
