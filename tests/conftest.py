import sys
import warnings
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
warnings.filterwarnings("ignore", category=UserWarning, module="statsmodels")

from src import exposure as ex, io_scenario as io  # noqa: E402


@pytest.fixture(scope="session")
def trade():
    return ex.trade()


@pytest.fixture(scope="session")
def gdp():
    return ex.gdp()


@pytest.fixture(scope="session")
def emp():
    return ex.employment()


@pytest.fixture(scope="session")
def m():
    return io.multipliers()


@pytest.fixture(scope="session")
def weights(trade, m):
    return io.weights(trade, m, io.industry_gdp())


@pytest.fixture(scope="session")
def eff(weights, m):
    return io.effective(weights, m)


@pytest.fixture(scope="session")
def products(trade):
    return io.products(trade)


@pytest.fixture(scope="session")
def ten_pct(trade, products, eff, gdp, emp):
    sc = io.load_scenarios(ROOT / "config" / "scenarios.yaml", products)[0]
    sh = io.shocks(trade, sc["drop_pct"])
    imp = io.impacts(sh, eff)
    return {"shocks": sh, "impacts": imp, "by_province": io.by_province(imp, gdp, emp, sh)}
