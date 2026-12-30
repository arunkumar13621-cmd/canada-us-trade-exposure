"""Tariff-shift model: equivalence with PPML, recovery of a known effect, and the clustered standard errors."""
import numpy as np
import pandas as pd
import pytest
import statsmodels.api as sm

from src import did


def test_panel_keeps_only_cells_with_variation(trade):
    p, info = did.panel(trade)
    assert p.share.between(0, 1).all()
    rng = p.groupby("cell").share.agg(["min", "max"])
    assert ((rng["max"] - rng["min"]) > 0).all()
    assert info["cells_used"] + info["cells_dropped_no_variation"] == info["cells"]


def test_weighted_fractional_logit_equals_ppml_with_fixed_effects(trade):
    """PPML on US and non-US exports with cell-month and cell-destination effects gives the same coefficient."""
    p, _ = did.panel(trade)
    sub = p[p.cell.isin(sorted(p.cell.unique())[:3])].reset_index(drop=True)
    long = pd.concat([sub.assign(dest="us", v=sub.us), sub.assign(dest="other", v=sub.non_us)], ignore_index=True)
    X = pd.get_dummies(long.cell + "|" + long.month.astype(str), dtype=float)
    for c in long.cell.unique():
        X[f"{c}|us"] = ((long.cell == c) & (long.dest == "us")).astype(float)
    X["us_post"] = ((long.dest == "us") & (long.month >= did.TARIFF_START)).astype(float)
    ppml = sm.GLM(long.v.values / long.v.mean(), X.values, family=sm.families.Poisson()).fit(maxiter=300, tol=1e-12)
    fl, _ = did._fit(sub, {"post": (sub.month >= did.TARIFF_START).astype(float).values})
    assert fl["post"]["b"] == pytest.approx(ppml.params[-1], abs=1e-7)


def test_a_known_effect_is_recovered():
    rng = np.random.default_rng(1)
    months = pd.date_range("2023-01-01", "2026-10-01", freq="MS")
    rows = []
    for c in range(12):
        base = rng.uniform(0.3, 0.9)
        for mth in months:
            other = rng.uniform(50, 150)
            us = other * base / (1 - base) * (np.exp(-0.25) if mth >= did.TARIFF_START else 1.0)
            rows.append({"cell": f"c{c}", "month": mth, "us": us, "non_us": other, "total": us + other, "share": us / (us + other)})
    p = pd.DataFrame(rows)
    est, fit = did._fit(p, {"post": (p.month >= did.TARIFF_START).astype(float).values})
    assert est["post"]["b"] == pytest.approx(-0.25, abs=1e-6)
    assert est["post"]["pct"] == pytest.approx(100 * (np.exp(-0.25) - 1), abs=1e-4)
    assert fit["converged"] and fit["clusters"] == 12


def test_clustered_errors_match_statsmodels_up_to_its_extra_correction(trade):
    p, _ = did.panel(trade)
    p = p[p.province.isin(["Saskatchewan", "Manitoba"])].reset_index(drop=True)
    cells = pd.Categorical(p.cell)
    X = pd.get_dummies(cells, dtype=float)
    X["post"] = (p.month >= did.TARIFF_START).astype(float).values
    r = sm.GLM(p.share.values, X.values, family=sm.families.Binomial()).fit(cov_type="cluster", cov_kwds={"groups": cells.codes})
    V = did.cluster_cov(X.values, p.share.values, np.ones(len(p)), r.params, cells.codes)
    n, k = X.shape
    assert np.sqrt(V[-1, -1] * (n - 1) / (n - k)) == pytest.approx(r.bse[-1], rel=1e-8)


def test_event_study_base_quarter_is_zero(trade):
    es = did.event_study(trade)
    base = es[es.base]
    assert len(base) == 1 and base.quarter.iloc[0] == "2024Q3" and base.pct.iloc[0] == 0
    assert es.quarter.is_monotonic_increasing


def test_implied_share():
    assert did.implied_share(80, 0) == pytest.approx(80)
    assert did.implied_share(50, -50) == pytest.approx(100 / 3)
