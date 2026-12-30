"""Excel workbook: exposure tables, a scenario calculator with live formulas, and the tariff-shift estimates.

Conventions: blue text on yellow = inputs you can change; black = formulas; green = formulas that pull from
another sheet. Plain numbers came from Statistics Canada or from the estimation code (noted on each sheet).
"""
from __future__ import annotations

from pathlib import Path

import pandas as pd
from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side

from .exposure import SHORT
from .io_scenario import IO_INDUSTRIES
from .statcan import PROVINCES

FONT = "Arial"
F_TITLE = Font(name=FONT, size=13, bold=True)
F_HEAD = Font(name=FONT, size=10, bold=True, color="FFFFFF")
F_BOLD = Font(name=FONT, size=10, bold=True)
F_BODY = Font(name=FONT, size=10)
F_INPUT = Font(name=FONT, size=10, color="0000FF")
F_LINK = Font(name=FONT, size=10, color="008000")
F_NOTE = Font(name=FONT, size=9, italic=True, color="555555")
FILL_HEAD = PatternFill("solid", fgColor="1F4E79")
FILL_INPUT = PatternFill("solid", fgColor="FFFF00")
FILL_TOTAL = PatternFill("solid", fgColor="F2F2F2")
TOP = Border(top=Side(style="thin", color="7F7F7F"))
M1 = '#,##0.0;(#,##0.0);"-"'
M0 = '#,##0;(#,##0);"-"'
PCT = '0.0%;(0.0%);"-"'
PCT2 = '0.00%;(0.00%);"-"'
MULT = "0.000"
MEASURE_ROWS = [("gdp", "within", "GDP at basic prices ($ per $ of output)", "Within province"),
                ("gdp", "all_provinces", "GDP at basic prices ($ per $ of output)", "All provinces"),
                ("jobs", "within", "Jobs (per $1M of output)", "Within province"),
                ("jobs", "all_provinces", "Jobs (per $1M of output)", "All provinces"),
                ("labour_income", "within", "Labour income ($ per $ of output)", "Within province"),
                ("labour_income", "all_provinces", "Labour income ($ per $ of output)", "All provinces")]


def _head(ws, row, values, col=1, height=None):
    for i, v in enumerate(values):
        c = ws.cell(row=row, column=col + i, value=v)
        c.font, c.fill = F_HEAD, FILL_HEAD
        c.alignment = Alignment(wrap_text=True, vertical="center", horizontal="center")
    if height:
        ws.row_dimensions[row].height = height


def _widths(ws, widths: dict):
    for col, w in widths.items():
        ws.column_dimensions[col].width = w


def _put(ws, row, col, value, fmt=None, font=F_BODY):
    c = ws.cell(row=row, column=col, value=value)
    c.font = font
    if fmt:
        c.number_format = fmt
    return c


def _title(ws, title, note):
    ws["A1"] = title
    ws["A1"].font = F_TITLE
    ws["A2"] = note
    ws["A2"].font = F_NOTE


def build(path: Path, *, pt: pd.DataFrame, ytd: pd.DataFrame, emp: pd.DataFrame, prod: pd.DataFrame,
          product_list: list[str], weights: pd.DataFrame, m: pd.DataFrame, default_drop: dict[str, float],
          did_main: dict, robustness: pd.DataFrame, did_products: pd.DataFrame, did_provinces: pd.DataFrame,
          event: pd.DataFrame, monthly: pd.DataFrame, sources: list[dict], checks: dict) -> Path:
    wb = Workbook()
    n_p, n_s = len(PROVINCES), len(product_list)
    long_rows = [(p, s) for p in PROVINCES for s in product_list]
    L0, L1 = 5, 5 + len(long_rows) - 1          # long tables share one row order on every sheet

    # ------------------------------------------------------------------ About
    ws = wb.active
    ws.title = "About"
    ws["A1"] = "Canada-US trade exposure workbook"
    ws["A1"].font = F_TITLE
    lines = [
        "What it holds: each province's exposure to the US market in 2025, a calculator for the GDP and jobs at risk if US-bound",
        "exports fall, the input-output multipliers behind it, and estimates of how trade shifted after the US tariffs of March 2025.",
        "",
        "How to use the calculator: on the Scenario sheet, type the percent drop for each product section in the yellow cells.",
        "Every result updates. Dollar results are in $ millions; jobs are a count of jobs for one year of activity.",
        "",
        "Colour key: blue text on yellow = inputs; black text = formulas; green text = formulas that pull from another sheet.",
    ]
    for i, t in enumerate(lines, start=3):
        _put(ws, i, 1, t)
    _put(ws, 11, 1, "Assumptions and limits", font=F_BOLD)
    notes = [
        "Multipliers are Statistics Canada's 2023 provincial input-output multipliers, the latest year published.",
        "Mixed product sections (energy, farm and food, forestry) are split across industries by each industry's 2023 output in the province.",
        "Export values include transport and wholesale margins, so applying them to producing industries overstates the shock slightly.",
        "The model assumes fixed input patterns, spare capacity and no price changes, and no exports redirected to other markets.",
        "Results are therefore gross, upper-end estimates. 2023 jobs multipliers applied to 2025 dollars also overstate jobs a little.",
        "Within province counts effects inside the exporting province; All provinces adds effects in the rest of Canada.",
        "Trade values are customs basis, current dollars, not seasonally adjusted; 2026 covers January to October.",
        "The tariff-shift estimates compare US-bound with other exports of the same province, product and month (see that sheet).",
    ]
    for i, t in enumerate(notes, start=12):
        _put(ws, i, 1, f"- {t}")
    r0 = 22
    _put(ws, r0, 1, "Sources", font=F_BOLD)
    _head(ws, r0 + 1, ["Table", "Title", "Released", "Retrieved", "Link"])
    for i, s in enumerate(sources, start=r0 + 2):
        for j, k in enumerate(["table", "title", "released", "retrieved", "link"], start=1):
            _put(ws, i, j, s[k])
    _put(ws, r0 + 3 + len(sources), 1, "Adapted from Statistics Canada, the tables listed above. This does not constitute an "
         "endorsement by Statistics Canada of this product. Used under the Statistics Canada Open Licence.", font=F_NOTE)
    _widths(ws, {"A": 22, "B": 70, "C": 12, "D": 22, "E": 48})

    # ------------------------------------------------------------------ Exposure
    ws = wb.create_sheet("Exposure")
    _title(ws, "Exposure to the US market by province, 2025",
           "Values from Statistics Canada tables 12-10-0175-01, 36-10-0222-01 and 14-10-0327-01; shares and totals are formulas.")
    _head(ws, 4, ["Province", "Exports 2025 ($M)", "US-bound exports 2025 ($M)", "US share of exports", "GDP 2025 ($M)",
                  "US-bound exports, % of GDP", "Employment 2025 (thousands)", "Largest US-bound product",
                  "Its share of US-bound exports", "US share of imports", "US-bound exports, Jan-Oct 2026 vs 2024",
                  "Other exports, Jan-Oct 2026 vs 2024"], height=58)
    pti, yti = pt.set_index("province"), ytd.set_index("province")
    emp_y = emp[emp.year == 2025].set_index("province")["employment_thousands"]
    for i, p in enumerate(PROVINCES):
        r = 5 + i
        _put(ws, r, 1, p)
        _put(ws, r, 2, pti.loc[p, "exports_thousands"] / 1000, M1)
        _put(ws, r, 3, pti.loc[p, "us_exports_thousands"] / 1000, M1)
        _put(ws, r, 4, f"=C{r}/B{r}", PCT)
        _put(ws, r, 5, pti.loc[p, "gdp_millions"], M1)
        _put(ws, r, 6, f"=C{r}/E{r}", PCT)
        _put(ws, r, 7, emp_y.loc[p], M1)
        _put(ws, r, 8, SHORT.get(pti.loc[p, "top_us_product"], pti.loc[p, "top_us_product"]))
        _put(ws, r, 9, pti.loc[p, "top_us_product_share_pct"] / 100, PCT)
        _put(ws, r, 10, pti.loc[p, "imports_us_share_pct"] / 100, PCT)
        _put(ws, r, 11, yti.loc[p, "us_vs_2y_pct"] / 100, PCT)
        _put(ws, r, 12, yti.loc[p, "non_us_vs_2y_pct"] / 100, PCT)
    rt = 5 + n_p
    _put(ws, rt, 1, "Canada (10 provinces)", font=F_BOLD)
    for col, f in ((2, M1), (3, M1), (5, M1), (7, M1)):
        L = "ABCDEFG"[col - 1]
        _put(ws, rt, col, f"=SUM({L}5:{L}{rt - 1})", f, F_BOLD)
    _put(ws, rt, 4, f"=C{rt}/B{rt}", PCT, F_BOLD)
    _put(ws, rt, 6, f"=C{rt}/E{rt}", PCT, F_BOLD)
    _put(ws, rt, 11, yti.loc["Canada (10 provinces)", "us_vs_2y_pct"] / 100, PCT, F_BOLD)
    _put(ws, rt, 12, yti.loc["Canada (10 provinces)", "non_us_vs_2y_pct"] / 100, PCT, F_BOLD)
    for c in range(1, 13):
        ws.cell(row=rt, column=c).fill = FILL_TOTAL
        ws.cell(row=rt, column=c).border = TOP
    _put(ws, rt + 2, 1, "GDP is at market prices. Employment is the Labour Force Survey annual average (persons). "
         "Jan-Oct changes compare the same ten months of 2026 and 2024 (values from the analysis code).", font=F_NOTE)
    _widths(ws, {"A": 26, "B": 12, "C": 13, "D": 10, "E": 12, "F": 11, "G": 12, "H": 30, "I": 12, "J": 10, "K": 14, "L": 14})
    ws.freeze_panes = "B5"
    exp_rows = {p: 5 + i for i, p in enumerate(PROVINCES)}

    # ------------------------------------------------------------------ US exports by product
    ws = wb.create_sheet("Exports by product")
    _title(ws, "Domestic exports by province and product section, 2025 ($ millions)",
           "Values from Statistics Canada table 12-10-0175-01 (customs basis); the US share is a formula.")
    _head(ws, 4, ["Province", "Product section", "Exports 2025 ($M)", "US-bound exports 2025 ($M)", "US share"], height=44)
    pr = prod.set_index(["province", "product"])
    for k, (p, s) in enumerate(long_rows):
        r = L0 + k
        _put(ws, r, 1, p)
        _put(ws, r, 2, s)
        _put(ws, r, 3, pr.loc[(p, s), "all_countries"] / 1000, M1)
        _put(ws, r, 4, pr.loc[(p, s), "us"] / 1000, M1)
        _put(ws, r, 5, f"=IF(C{r}>0,D{r}/C{r},0)", PCT)
    _widths(ws, {"A": 26, "B": 56, "C": 13, "D": 14, "E": 10})
    ws.freeze_panes = "C5"

    # ------------------------------------------------------------------ Multipliers
    ws = wb.create_sheet("Multipliers")
    _title(ws, "Input-output total multipliers by province, 2023",
           "Values from Statistics Canada table 36-10-0113-01 (summary level). Total = direct + indirect + induced.")
    _head(ws, 4, ["Province", "Measure", "Coverage"] + IO_INDUSTRIES, height=58)
    lk = {(r.province, r.industry, r.variable, r.type, r.coverage): r.value for r in m.itertuples()}
    mrow = {}
    for i, p in enumerate(PROVINCES):
        for j, (v, c, vlabel, clabel) in enumerate(MEASURE_ROWS):
            r = 5 + i * len(MEASURE_ROWS) + j
            mrow[(p, v, c)] = r
            _put(ws, r, 1, p)
            _put(ws, r, 2, vlabel)
            _put(ws, r, 3, clabel)
            for k, ind in enumerate(IO_INDUSTRIES):
                _put(ws, r, 4 + k, lk[(p, ind, v, "total", c)], MULT)
    _widths(ws, {"A": 26, "B": 38, "C": 15, "D": 12, "E": 12, "F": 12, "G": 14, "H": 11, "I": 14})
    ws.freeze_panes = "D5"

    # ------------------------------------------------------------------ Industry weights
    ws = wb.create_sheet("Industry weights")
    _title(ws, "Share of each product section assigned to each input-output industry",
           "Mixed sections are split by each industry's 2023 output in the province (GDP by industry, table 36-10-0711-01, "
           "divided by the industry's GDP-to-output ratio from table 36-10-0113-01). Values from the analysis code.")
    _head(ws, 4, ["Province", "Product section"] + IO_INDUSTRIES + ["Sum", "Basis"], height=58)
    wi = weights.set_index(["province", "product"])
    for k, (p, s) in enumerate(long_rows):
        r = L0 + k
        _put(ws, r, 1, p)
        _put(ws, r, 2, s)
        for j, ind in enumerate(IO_INDUSTRIES):
            _put(ws, r, 3 + j, float(wi.loc[(p, s), ind]), MULT)
        _put(ws, r, 9, f"=SUM(C{r}:H{r})", MULT)
        _put(ws, r, 10, wi.loc[(p, s), "basis"])
    _widths(ws, {"A": 26, "B": 56, "C": 12, "D": 12, "E": 12, "F": 14, "G": 11, "H": 14, "I": 8, "J": 18})
    ws.freeze_panes = "C5"

    # ------------------------------------------------------------------ Effective multipliers
    ws = wb.create_sheet("Effective multipliers")
    _title(ws, "Multipliers for each province and product section (weights x industry multipliers)",
           "Every cell is SUMPRODUCT of the row's industry weights and the province's multipliers.")
    _head(ws, 4, ["Province", "Product section", "GDP, within province", "GDP, all provinces", "Jobs per $1M, within province",
                  "Jobs per $1M, all provinces", "Labour income, within province", "Labour income, all provinces"], height=58)
    for k, (p, s) in enumerate(long_rows):
        r = L0 + k
        _put(ws, r, 1, p)
        _put(ws, r, 2, s)
        for j, (v, c, _, _) in enumerate(MEASURE_ROWS):
            mr = mrow[(p, v, c)]
            _put(ws, r, 3 + j, f"=SUMPRODUCT('Industry weights'!$C{r}:$H{r},Multipliers!$D{mr}:$I{mr})", MULT, F_LINK)
    _widths(ws, {"A": 26, "B": 56, "C": 12, "D": 12, "E": 13, "F": 13, "G": 13, "H": 13})
    ws.freeze_panes = "C5"

    # ------------------------------------------------------------------ Scenario
    ws = wb.create_sheet("Scenario", 1)
    _title(ws, "Scenario calculator: GDP and jobs at risk if US-bound exports fall",
           "Type the drop for each product section in the yellow cells (default 10%). Results are one year of activity; see About for limits.")
    _head(ws, 4, ["Product section", "Drop in 2025 US-bound exports", "US-bound exports 2025, Canada ($M)",
                  "Lost exports ($M)"], height=44)
    I0 = 5
    I1 = I0 + n_s - 1
    D0, D1 = 34, 34 + len(long_rows) - 1        # detail rows
    for k, s in enumerate(product_list):
        r = I0 + k
        _put(ws, r, 1, s)
        c = _put(ws, r, 2, default_drop[s] / 100, PCT, F_INPUT)
        c.fill = FILL_INPUT
        _put(ws, r, 3, f"=SUMIFS('Exports by product'!$D${L0}:$D${L1},'Exports by product'!$B${L0}:$B${L1},A{r})", M1, F_LINK)
        _put(ws, r, 4, f"=SUMIFS($E${D0}:$E${D1},$B${D0}:$B${D1},A{r})", M1)
    r = I1 + 1
    _put(ws, r, 1, "All products", font=F_BOLD)
    _put(ws, r, 3, f"=SUM(C{I0}:C{I1})", M1, F_BOLD)
    _put(ws, r, 4, f"=SUM(D{I0}:D{I1})", M1, F_BOLD)
    _put(ws, r, 2, f"=IF(C{r}>0,D{r}/C{r},0)", PCT, F_BOLD)
    for c in range(1, 5):
        ws.cell(row=r, column=c).fill = FILL_TOTAL
        ws.cell(row=r, column=c).border = TOP

    S0 = 19
    _put(ws, S0 - 1, 1, "Results by province", font=F_BOLD)
    _head(ws, S0, ["Province", "Lost exports ($M)", "GDP lost in the province ($M)", "GDP lost in other provinces ($M)",
                   "GDP lost, all provinces ($M)", "Jobs lost in the province", "Jobs lost in other provinces",
                   "Jobs lost, all provinces", "Labour income lost in the province ($M)",
                   "GDP lost in the province, % of its GDP", "Jobs lost in the province, % of its employment"], height=72)
    for i, p in enumerate(PROVINCES):
        r = S0 + 1 + i
        sumif = lambda col: f"SUMIFS(${col}${D0}:${col}${D1},$A${D0}:$A${D1},$A{r})"
        _put(ws, r, 1, p)
        _put(ws, r, 2, "=" + sumif("E"), M1)
        _put(ws, r, 3, "=" + sumif("F"), M1)
        _put(ws, r, 4, f"=E{r}-C{r}", M1)
        _put(ws, r, 5, "=" + sumif("G"), M1)
        _put(ws, r, 6, "=" + sumif("H"), M0)
        _put(ws, r, 7, f"=H{r}-F{r}", M0)
        _put(ws, r, 8, "=" + sumif("I"), M0)
        _put(ws, r, 9, "=" + sumif("J"), M1)
        _put(ws, r, 10, f"=C{r}/Exposure!E{exp_rows[p]}", PCT2, F_LINK)
        _put(ws, r, 11, f"=F{r}/(Exposure!G{exp_rows[p]}*1000)", PCT2, F_LINK)
    rt = S0 + 1 + n_p
    _put(ws, rt, 1, "Canada (10 provinces)", font=F_BOLD)
    for col, fmt in ((2, M1), (3, M1), (4, M1), (5, M1), (6, M0), (7, M0), (8, M0), (9, M1)):
        L = "ABCDEFGHI"[col - 1]
        _put(ws, rt, col, f"=SUM({L}{S0 + 1}:{L}{rt - 1})", fmt, F_BOLD)
    _put(ws, rt, 10, f"=E{rt}/Exposure!E{5 + n_p}", PCT2, F_LINK)
    _put(ws, rt, 11, f"=H{rt}/(Exposure!G{5 + n_p}*1000)", PCT2, F_LINK)
    for c in range(1, 12):
        ws.cell(row=rt, column=c).fill = FILL_TOTAL
        ws.cell(row=rt, column=c).border = TOP
    _put(ws, rt + 1, 1, "Canada row: the % columns use all effects (inside and outside each exporting province) over national totals.",
         font=F_NOTE)

    _put(ws, D0 - 2, 1, "Detail by province and product section", font=F_BOLD)
    _head(ws, D0 - 1, ["Province", "Product section", "US-bound exports 2025 ($M)", "Drop", "Lost exports ($M)",
                       "GDP lost in the province ($M)", "GDP lost, all provinces ($M)", "Jobs lost in the province",
                       "Jobs lost, all provinces", "Labour income lost in the province ($M)",
                       "Labour income lost, all provinces ($M)"], height=58)
    for k, (p, s) in enumerate(long_rows):
        r, er = D0 + k, L0 + k
        _put(ws, r, 1, p)
        _put(ws, r, 2, s)
        _put(ws, r, 3, f"='Exports by product'!D{er}", M1, F_LINK)
        _put(ws, r, 4, f"=INDEX($B${I0}:$B${I1},MATCH(B{r},$A${I0}:$A${I1},0))", PCT)
        _put(ws, r, 5, f"=C{r}*D{r}", M1)
        for j, col in enumerate("CDEFGH"):
            fmt = M0 if j in (2, 3) else M1
            _put(ws, r, 6 + j, f"=$E{r}*'Effective multipliers'!{col}{er}", fmt, F_LINK)
    _widths(ws, {"A": 40, "B": 30, "C": 14, "D": 14, "E": 14, "F": 13, "G": 13, "H": 13, "I": 15, "J": 14, "K": 15})
    ws.freeze_panes = "B5"

    # ------------------------------------------------------------------ Tariff shift
    ws = wb.create_sheet("Tariff shift", 3)
    _title(ws, "How US-bound exports moved relative to exports elsewhere after March 2025",
           "Estimates from the analysis code (src/did.py); values, not formulas. % = change in US-bound exports relative to "
           "exports to other countries, same province, product and month.")
    _put(ws, 4, 1, "Main estimate", font=F_BOLD)
    _head(ws, 5, ["Specification", "Change (%)", "95% CI low (%)", "95% CI high (%)", "p-value", "Observations", "Clusters"], height=30)
    for i, rr in enumerate(robustness.itertuples(), start=6):
        _put(ws, i, 1, rr.specification)
        _put(ws, i, 2, rr.pct, "0.0")
        _put(ws, i, 3, rr.pct_lo, "0.0")
        _put(ws, i, 4, rr.pct_hi, "0.0")
        _put(ws, i, 5, rr.p, "0.000")
        _put(ws, i, 6, rr.n, M0)
        _put(ws, i, 7, rr.clusters, M0)
    r = 6 + len(robustness) + 1
    _put(ws, r, 1, "Rows after the first are robustness checks. Clusters are province-product pairs.", font=F_NOTE)
    r += 2
    for title, df, key in (("By product section", did_products, "product"), ("By province", did_provinces, "province")):
        _put(ws, r, 1, title, font=F_BOLD)
        _head(ws, r + 1, [key.capitalize(), "Change (%)", "95% CI low (%)", "95% CI high (%)", "p-value",
                          "US share of exports, 2024", "Exports 2024 ($M)"], height=30)
        for i, rr in enumerate(df.sort_values("pct").itertuples(), start=r + 2):
            _put(ws, i, 1, getattr(rr, key))
            _put(ws, i, 2, rr.pct, "0.0")
            _put(ws, i, 3, rr.pct_lo, "0.0")
            _put(ws, i, 4, rr.pct_hi, "0.0")
            _put(ws, i, 5, rr.p, "0.000")
            _put(ws, i, 6, rr.us_share_2024_pct / 100, PCT)
            _put(ws, i, 7, rr.exports_2024_thousands / 1000, M1)
        r = r + 2 + len(df) + 1
    _put(ws, r, 1, "By quarter (event study, base 2024 Q3)", font=F_BOLD)
    _head(ws, r + 1, ["Quarter", "Change (%)", "95% CI low (%)", "95% CI high (%)", "p-value"], height=30)
    for i, rr in enumerate(event.itertuples(), start=r + 2):
        _put(ws, i, 1, rr.quarter)
        _put(ws, i, 2, rr.pct, "0.0")
        _put(ws, i, 3, rr.pct_lo, "0.0")
        _put(ws, i, 4, rr.pct_hi, "0.0")
        _put(ws, i, 5, None if rr.base else rr.p, "0.000")
    _widths(ws, {"A": 62, "B": 11, "C": 12, "D": 12, "E": 9, "F": 13, "G": 13})

    # ------------------------------------------------------------------ Monthly exports
    ws = wb.create_sheet("Monthly exports")
    _title(ws, "Canada's domestic exports by destination, monthly ($ millions)",
           "Ten provinces, customs basis, not seasonally adjusted. Values from table 12-10-0175-01; total and share are formulas.")
    _head(ws, 4, ["Month", "To the United States ($M)", "To other countries ($M)", "Total ($M)", "US share"], height=30)
    for i, rr in enumerate(monthly.itertuples(), start=5):
        _put(ws, i, 1, rr.month.strftime("%Y-%m"))
        _put(ws, i, 2, rr.us / 1000, M1)
        _put(ws, i, 3, rr.non_us / 1000, M1)
        _put(ws, i, 4, f"=B{i}+C{i}", M1)
        _put(ws, i, 5, f"=B{i}/D{i}", PCT)
    _widths(ws, {"A": 10, "B": 16, "C": 16, "D": 14, "E": 10})
    ws.freeze_panes = "A5"

    # ------------------------------------------------------------------ Checks
    ws = wb.create_sheet("Checks")
    _title(ws, "Checks", "Live checks recalculate with the workbook; the rest were run by the analysis code before publishing.")
    _head(ws, 4, ["Check", "Result", "Detail"])
    live = [
        ("Industry weights add to 1 in every row",
         f"=IF(SUMPRODUCT(--(ABS('Industry weights'!I{L0}:I{L1}-1)>0.000001))=0,\"PASS\",\"FAIL\")", "Industry weights sheet"),
        ("Within-province multipliers never exceed all-province multipliers",
         f"=IF(SUMPRODUCT(--('Effective multipliers'!C{L0}:C{L1}>'Effective multipliers'!D{L0}:D{L1}+0.000001))"
         f"+SUMPRODUCT(--('Effective multipliers'!E{L0}:E{L1}>'Effective multipliers'!F{L0}:F{L1}+0.000001))=0,\"PASS\",\"FAIL\")",
         "Effective multipliers sheet"),
        ("US-bound exports never exceed total exports",
         f"=IF(SUMPRODUCT(--('Exports by product'!D{L0}:D{L1}>'Exports by product'!C{L0}:C{L1}+0.001))=0,\"PASS\",\"FAIL\")",
         "Exports by product sheet"),
        ("Scenario: province results add to the detail table",
         f"=IF(ABS(Scenario!E{S0 + 1 + n_p}-SUM(Scenario!G{D0}:G{D1}))<0.001,\"PASS\",\"FAIL\")", "Scenario sheet"),
    ]
    r = 5
    for name, formula, detail in live:
        _put(ws, r, 1, name)
        _put(ws, r, 2, formula)
        _put(ws, r, 3, detail)
        r += 1
    for group, items in checks.items():
        for c in items:
            _put(ws, r, 1, f"{group}: {c['check']}")
            _put(ws, r, 2, "PASS" if c["passed"] else "FAIL")
            _put(ws, r, 3, c["detail"])
            r += 1
    _widths(ws, {"A": 90, "B": 9, "C": 70})

    wb.save(path)
    return path
