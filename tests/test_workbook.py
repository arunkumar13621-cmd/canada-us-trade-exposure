"""Workbook: built fresh, its formulas point at the right rows; the saved copy's values match the Python results."""
import pandas as pd
import pytest
from openpyxl import load_workbook

from src import run as runner

ROOT = runner.ROOT
SAVED = ROOT / "outputs" / "Canada_US_Trade_Exposure_Workbook.xlsx"


@pytest.fixture(scope="module")
def built(tmp_path_factory):
    out = tmp_path_factory.mktemp("out")
    runner.run(out_dir=out, processed_dir=out / "processed", pdf=False)
    return out


def test_formulas_reference_the_matching_rows(built):
    wb = load_workbook(built / "Canada_US_Trade_Exposure_Workbook.xlsx")
    sc, eff = wb["Scenario"], wb["Effective multipliers"]
    for k in (0, 57, 109):
        r, er = 34 + k, 5 + k
        assert sc[f"C{r}"].value == f"='Exports by product'!D{er}"
        assert sc[f"F{r}"].value == f"=$E{r}*'Effective multipliers'!C{er}"
        assert sc[f"A{r}"].value == wb["Exports by product"][f"A{er}"].value
        assert sc[f"B{r}"].value == wb["Exports by product"][f"B{er}"].value == eff[f"B{er}"].value
    assert sc["B5"].font.color.rgb.endswith("0000FF") and sc["B5"].fill.fgColor.rgb.endswith("FFFF00")
    n = sum(1 for ws in wb for row in ws.iter_rows() for c in row if isinstance(c.value, str) and c.value.startswith("="))
    assert n > 2000


def test_saved_workbook_values_match_python():
    wb = load_workbook(SAVED, data_only=True)
    ws = wb["Scenario"]
    if ws["C20"].value is None:
        pytest.skip("saved workbook has no calculated values (open and save it in Excel, or recalculate with LibreOffice)")
    bp = pd.read_csv(ROOT / "outputs" / "tables" / "scenario_uniform_10_by_province.csv").set_index("province")
    for r in range(20, 31):
        p = ws[f"A{r}"].value
        assert ws[f"C{r}"].value == pytest.approx(bp.loc[p, "gdp_within"], rel=1e-9)
        assert ws[f"H{r}"].value == pytest.approx(bp.loc[p, "jobs_all_provinces"], rel=1e-9)
    checks = wb["Checks"]
    assert all(checks.cell(row=r, column=2).value == "PASS" for r in range(5, checks.max_row + 1))
