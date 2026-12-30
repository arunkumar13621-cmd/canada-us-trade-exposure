"""Exposure tables: the data checks, and indicators recomputed by hand from the tidy data."""
import pandas as pd
import pytest

from src import exposure as ex


def test_data_checks_pass(trade):
    assert all(c["passed"] for c in ex.checks(trade))


def test_trade_covers_ten_provinces_and_seventy_months(trade):
    assert trade.province.nunique() == 10
    assert trade.month.min() == pd.Timestamp("2021-01-01") and trade.month.max() == pd.Timestamp("2026-10-01")
    assert (trade.non_us >= 0).all()


def test_incomplete_year_is_refused(trade):
    with pytest.raises(ValueError):
        ex.annual(trade, 2026)


def test_province_table_matches_a_hand_calculation(trade, gdp):
    pt = ex.province_table(trade, gdp).set_index("abbr")
    sel = trade[(trade.province == "Alberta") & (trade.flow == "Domestic export") & (trade["product"] == ex.TOTAL)
                & (trade.month.dt.year == 2025)]
    us, total = sel.us.sum(), sel.all_countries.sum()
    g = gdp[(gdp.province == "Alberta") & (gdp.year == 2025)].gdp_millions.iloc[0]
    assert pt.loc["AB", "us_share_pct"] == pytest.approx(100 * us / total)
    assert pt.loc["AB", "us_exports_pct_gdp"] == pytest.approx(100 * us / 1000 / g)
    assert pt.loc["AB", "top_us_product"] == "Energy products"
    assert (pt.us_share_pct.between(0, 100)).all()


def test_jan_oct_change_for_canada_adds_up_the_provinces(trade):
    y = ex.ytd_change(trade).set_index("province")
    sel = trade[(trade.flow == "Domestic export") & (trade["product"] == ex.TOTAL) & (trade.month.dt.month <= 10)]
    by = sel.groupby(sel.month.dt.year)["us"].sum()
    assert y.loc["Canada (10 provinces)", "us_vs_2y_pct"] == pytest.approx(100 * (by[2026] / by[2024] - 1))
