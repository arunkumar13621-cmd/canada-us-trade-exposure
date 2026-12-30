"""Provincial exposure to US trade: tidy tables, indicators and data checks."""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

from .statcan import ABBR, PROVINCES, RAW, load_extract, tidy

PRODUCT_DIM = "North American Product Classification System (NAPCS)"
TOTAL = "Total of all merchandise"
# Product sections used in the analysis. Special transactions are not a product, and the
# balance-of-payments adjustment line has no provincial data.
EXCLUDED_PRODUCTS = {TOTAL, "Special transactions trade", "Other balance of payments adjustments"}
SHORT = {
    "Farm, fishing and intermediate food products": "Farm, fishing and food",
    "Energy products": "Energy",
    "Metal ores and non-metallic minerals": "Metal ores and minerals",
    "Metal and non-metallic mineral products": "Metal and mineral products",
    "Basic and industrial chemical, plastic and rubber products": "Chemicals, plastics and rubber",
    "Forestry products and building and packaging materials": "Forestry and building materials",
    "Industrial machinery, equipment and parts": "Industrial machinery",
    "Electronic and electrical equipment and parts": "Electronic and electrical equipment",
    "Motor vehicles and parts": "Motor vehicles and parts",
    "Aircraft and other transportation equipment and parts": "Aircraft and other transport equipment",
    "Consumer goods": "Consumer goods",
}


def trade(raw_dir: Path = RAW) -> pd.DataFrame:
    """Monthly domestic exports and imports, $ thousands, with non-US = all countries minus US."""
    t = tidy(load_extract("trade", raw_dir))
    df = pd.DataFrame({"province": t["Geography"], "flow": t["Trade"], "product": t[PRODUCT_DIM],
                       "partner": t["Principal trading partners"], "month": pd.to_datetime(t["ref_period"]),
                       "value": t["value"].astype(float)})
    wide = df.pivot_table(index=["province", "flow", "product", "month"], columns="partner", values="value").reset_index()
    wide = wide.rename(columns={"All countries": "all_countries", "United States": "us"})
    wide["non_us"] = (wide["all_countries"] - wide["us"]).clip(lower=0)
    wide.columns.name = None
    return wide


def gdp(raw_dir: Path = RAW) -> pd.DataFrame:
    t = tidy(load_extract("gdp", raw_dir))
    return pd.DataFrame({"province": t["Geography"], "year": t["ref_period"].str[:4].astype(int),
                         "gdp_millions": t["value"].astype(float)})


def employment(raw_dir: Path = RAW) -> pd.DataFrame:
    t = tidy(load_extract("employment", raw_dir))
    return pd.DataFrame({"province": t["Geography"], "year": t["ref_period"].str[:4].astype(int),
                         "employment_thousands": t["value"].astype(float)})


def annual(df: pd.DataFrame, year: int) -> pd.DataFrame:
    sel = df[df.month.dt.year == year]
    if sel.month.nunique() != 12:
        raise ValueError(f"{year} is not a complete year in the data")
    return sel.groupby(["province", "flow", "product"])[["all_countries", "us", "non_us"]].sum().reset_index()


def province_table(df: pd.DataFrame, g: pd.DataFrame, year: int = 2025) -> pd.DataFrame:
    """One row per province: exports, US share, US exports as a share of GDP, top US-bound product."""
    a = annual(df, year)
    ex = a[(a.flow == "Domestic export") & (a["product"] == TOTAL)].set_index("province")
    imp = a[(a.flow == "Import") & (a["product"] == TOTAL)].set_index("province")
    prod = a[(a.flow == "Domestic export") & (~a["product"].isin(EXCLUDED_PRODUCTS))]
    gdp_y = g[g.year == year].set_index("province")["gdp_millions"]
    rows = []
    for p in PROVINCES:
        pp = prod[prod.province == p].set_index("product")["us"].sort_values(ascending=False)
        rows.append({
            "province": p, "abbr": ABBR[p],
            "exports_thousands": ex.loc[p, "all_countries"], "us_exports_thousands": ex.loc[p, "us"],
            "us_share_pct": 100 * ex.loc[p, "us"] / ex.loc[p, "all_countries"],
            "gdp_millions": gdp_y.loc[p],
            "us_exports_pct_gdp": 100 * (ex.loc[p, "us"] / 1000) / gdp_y.loc[p],
            "top_us_product": pp.index[0], "top_us_product_share_pct": 100 * pp.iloc[0] / pp.sum(),
            "imports_us_share_pct": 100 * imp.loc[p, "us"] / imp.loc[p, "all_countries"],
        })
    return pd.DataFrame(rows)


def product_table(df: pd.DataFrame, year: int = 2025) -> pd.DataFrame:
    """US-bound exports by province and product, and the US share of each product's exports."""
    a = annual(df, year)
    prod = a[(a.flow == "Domestic export") & (~a["product"].isin(EXCLUDED_PRODUCTS))].copy()
    prod["us_share_pct"] = np.where(prod.all_countries > 0, 100 * prod.us / prod.all_countries, np.nan)
    return prod


def ytd_change(df: pd.DataFrame) -> pd.DataFrame:
    """Same months of the latest year against two years earlier (before the tariffs) and one year earlier."""
    last = df.month.max()
    sel = df[(df.flow == "Domestic export") & (df["product"] == TOTAL) & (df.month.dt.month <= last.month)]
    by = sel.groupby(["province", sel.month.dt.year.rename("year")])[["us", "non_us"]].sum()
    rows = []
    for p in PROVINCES + ["Canada (10 provinces)"]:
        b = by.groupby("year").sum() if p.startswith("Canada") else by.loc[p]
        y = last.year
        rows.append({"province": p, "months": f"Jan to {last.strftime('%b')}",
                     "us_vs_2y_pct": 100 * (b.loc[y, "us"] / b.loc[y - 2, "us"] - 1),
                     "non_us_vs_2y_pct": 100 * (b.loc[y, "non_us"] / b.loc[y - 2, "non_us"] - 1),
                     "us_vs_1y_pct": 100 * (b.loc[y, "us"] / b.loc[y - 1, "us"] - 1),
                     "non_us_vs_1y_pct": 100 * (b.loc[y, "non_us"] / b.loc[y - 1, "non_us"] - 1)})
    return pd.DataFrame(rows)


def checks(df: pd.DataFrame) -> list[dict]:
    ex = df[df.flow == "Domestic export"]
    parts = ex[~ex["product"].isin({TOTAL, "Other balance of payments adjustments"})].groupby(["province", "month"])[["all_countries", "us"]].sum()
    total = ex[ex["product"] == TOTAL].set_index(["province", "month"])[["all_countries", "us"]]
    gap = (parts - total).abs().max().max()
    over = (df["us"] > df["all_countries"] + 1).sum()
    months = df.groupby(["province", "flow", "product"])["month"].nunique()
    return [
        {"check": "product sections add up to the all-merchandise total (all countries and US)", "passed": bool(gap <= 50),
         "detail": f"largest monthly gap ${gap:,.0f} thousand over {len(total)} province-months"},
        {"check": "US exports never exceed exports to all countries", "passed": bool(over == 0),
         "detail": f"{over} series-months where they do"},
        {"check": "every series has all 70 months", "passed": bool((months == 70).all()),
         "detail": f"{len(months)} series, {months.min()} to {months.max()} months"},
    ]
