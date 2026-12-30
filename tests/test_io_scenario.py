"""Input-output scenario: weights, effective multipliers and impacts checked against hand calculations."""
import pytest
import yaml

from src import io_scenario as io


def test_checks_pass(m, weights, eff):
    assert all(c["passed"] for c in io.checks(m, weights, eff))


def test_weights_sum_to_one_and_single_industry_sections(weights):
    assert weights[io.IO_INDUSTRIES].sum(axis=1).round(12).eq(1).all()
    w = weights.set_index(["province", "product"])
    assert w.loc[("Ontario", "Motor vehicles and parts"), io.MFG] == 1
    assert w.loc[("Quebec", "Metal ores and non-metallic minerals"), io.MINING] == 1
    assert w.loc[("Alberta", "Energy products"), io.MINING] > 0.8       # crude oil and gas
    assert w.loc[("Quebec", "Energy products"), "Utilities"] > 0.5      # hydroelectricity


def test_output_weights_follow_gdp_over_the_gdp_to_output_ratio(weights, m):
    gi = io.industry_gdp().set_index(["province", "naics"]).gdp_millions
    lk = io.lookup(m)
    p = "New Brunswick"
    ratio = lambda ind: lk[(p, ind, "gdp", "direct", "within")]
    out = {"mining": (gi[(p, "Oil and gas extraction")] + gi[(p, "Coal mining")]) / ratio(io.MINING),
           "utilities": gi[(p, "Electric power generation, transmission and distribution")] / ratio("Utilities"),
           "mfg": gi[(p, "Petroleum and coal product manufacturing")] / ratio(io.MFG)}
    w = weights.set_index(["province", "product"]).loc[(p, "Energy products")]
    assert w[io.MFG] == pytest.approx(out["mfg"] / sum(out.values()))


def test_single_industry_effective_multiplier_is_the_published_one(eff, m):
    lk = io.lookup(m)
    e = eff.set_index(["province", "product", "measure", "coverage", "effect"]).multiplier
    for v in io.MEASURES:
        for c in ("within", "all_provinces"):
            assert e[("Ontario", "Motor vehicles and parts", v, c, "total")] == pytest.approx(lk[("Ontario", io.MFG, v, "total", c)])


def test_one_cell_by_hand(ten_pct, m, trade):
    sh = ten_pct["shocks"].set_index(["province", "product"])
    exports = trade[(trade.province == "Ontario") & (trade["product"] == "Motor vehicles and parts")
                    & (trade.flow == "Domestic export") & (trade.month.dt.year == 2025)].us.sum() / 1000
    assert sh.loc[("Ontario", "Motor vehicles and parts"), "shock_millions"] == pytest.approx(0.1 * exports)
    imp = ten_pct["impacts"].set_index(["province", "product", "measure", "coverage", "effect"]).value
    jobs_mult = io.lookup(m)[("Ontario", io.MFG, "jobs", "total", "within")]
    assert imp[("Ontario", "Motor vehicles and parts", "jobs", "within", "total")] == pytest.approx(0.1 * exports * jobs_mult)


def test_province_table_adds_up(ten_pct):
    bp = ten_pct["by_province"]
    prov, can = bp[bp.abbr != "CAN"], bp[bp.abbr == "CAN"].iloc[0]
    for col in ("shock_millions", "gdp_within", "gdp_all_provinces", "jobs_within", "jobs_all_provinces"):
        assert can[col] == pytest.approx(prov[col].sum())
    assert (prov.gdp_spillover >= 0).all()
    assert (prov.gdp_all_provinces - prov.gdp_within - prov.gdp_spillover).abs().max() < 1e-9


def test_impacts_scale_with_the_drop(trade, eff, products):
    a = io.impacts(io.shocks(trade, dict.fromkeys(products, 10.0)), eff)
    b = io.impacts(io.shocks(trade, dict.fromkeys(products, 20.0)), eff)
    assert b.value.sum() == pytest.approx(2 * a.value.sum())
    z = io.impacts(io.shocks(trade, dict.fromkeys(products, 0.0)), eff)
    assert z.value.abs().sum() == 0


def test_scenario_file_is_validated(tmp_path, products):
    bad = tmp_path / "s.yaml"
    bad.write_text(yaml.safe_dump({"scenarios": [{"id": "x", "name": "x", "default_drop_pct": 10,
                                                  "drop_pct_by_product": {"Not a product": 5}}]}))
    with pytest.raises(KeyError):
        io.load_scenarios(bad, products)
    bad.write_text(yaml.safe_dump({"scenarios": [{"id": "x", "name": "x", "default_drop_pct": 120}]}))
    with pytest.raises(ValueError):
        io.load_scenarios(bad, products)
