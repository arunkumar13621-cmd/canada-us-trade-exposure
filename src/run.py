"""Run the project end to end.

    python -m src.run              # checks, exposure tables, tariff-shift estimates, scenario, charts, workbook, briefing
    python -m src.run --no-pdf     # skip the briefing PDF (no Chrome needed)
    python -m src.run --manifest-only

Nothing is published if any data check fails: the run stops before writing outputs.
"""
from __future__ import annotations

import argparse
import json
import sys
import warnings
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd

from . import briefing, charts, did, exposure as ex, io_scenario as io, statcan, workbook

ROOT = statcan.ROOT
GEOJSON = statcan.RAW / "ne_50m_canada_provinces.geojson"


def _plain(o):
    if isinstance(o, dict):
        return {str(k): _plain(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [_plain(v) for v in o]
    if isinstance(o, np.integer):
        return int(o)
    if isinstance(o, (np.floating, float)):
        return None if np.isnan(o) else round(float(o), 6)
    if isinstance(o, np.bool_):
        return bool(o)
    return o


def run(out_dir: Path = ROOT / "outputs", processed_dir: Path = ROOT / "data" / "processed", raw_dir: Path = statcan.RAW,
        pdf: bool = True, config: Path = ROOT / "config" / "scenarios.yaml") -> dict:
    warnings.filterwarnings("ignore", category=UserWarning, module="statsmodels")
    tables, chart_dir = out_dir / "tables", out_dir / "charts"
    for d in (out_dir, tables, chart_dir, processed_dir):
        d.mkdir(parents=True, exist_ok=True)

    tr, g, e = ex.trade(raw_dir), ex.gdp(raw_dir), ex.employment(raw_dir)
    m, gi = io.multipliers(raw_dir), io.industry_gdp(raw_dir)
    w = io.weights(tr, m, gi)
    eff = io.effective(w, m)

    checks = {"trade": ex.checks(tr), "input_output": io.checks(m, w, eff)}
    failed = [f"{k}: {c['check']} ({c['detail']})" for k, cs in checks.items() for c in cs if not c["passed"]]
    (out_dir / "checks.json").write_text(json.dumps(_plain(checks), indent=2), encoding="utf-8")
    if failed:
        raise SystemExit("Data checks failed, nothing published:\n  " + "\n  ".join(failed))

    # Tidy data
    tr.to_csv(processed_dir / "trade_province_product_monthly.csv", index=False, date_format="%Y-%m")
    m.to_csv(processed_dir / "io_multipliers_2023.csv", index=False)
    gi.to_csv(processed_dir / "gdp_by_industry_2023.csv", index=False)

    # Exposure
    pt, prod, ytd = ex.province_table(tr, g), ex.product_table(tr), ex.ytd_change(tr)
    pt.to_csv(tables / "province_exposure_2025.csv", index=False)
    prod.to_csv(tables / "exports_by_province_product_2025.csv", index=False)
    ytd.to_csv(tables / "exports_jan_oct_change.csv", index=False)

    # Tariff shift
    rob = did.robustness(tr)
    dprod, dprov = did.by_group(tr, "product"), did.by_group(tr, "province")
    dprod_short = did.by_group(tr, "product", start="2024-06-01")
    es = did.event_study(tr)
    main = did.main_estimate(tr)
    rob.to_csv(tables / "did_main_and_robustness.csv", index=False)
    dprod.to_csv(tables / "did_by_product.csv", index=False)
    dprov.to_csv(tables / "did_by_province.csv", index=False)
    es.to_csv(tables / "did_event_study.csv", index=False)

    # Scenario
    product_list = io.products(tr)
    scenarios = io.load_scenarios(config, product_list)
    w.to_csv(tables / "io_industry_weights.csv", index=False)
    eff.to_csv(tables / "io_effective_multipliers.csv", index=False)
    scen_out = {}
    for s in scenarios:
        sh = io.shocks(tr, s["drop_pct"])
        imp = io.impacts(sh, eff)
        bp, bprod = io.by_province(imp, g, e, sh), io.by_product(imp, sh)
        bp.to_csv(tables / f"scenario_{s['id']}_by_province.csv", index=False)
        bprod.to_csv(tables / f"scenario_{s['id']}_by_product.csv", index=False)
        scen_out[s["id"]] = {"name": s["name"], "by_province": bp, "by_product": bprod, "shocks": sh}
    head = scenarios[0]["id"]
    bp = scen_out[head]["by_province"]

    monthly = tr[(tr.flow == "Domestic export") & (tr["product"] == ex.TOTAL)].groupby("month")[["us", "non_us"]].sum().reset_index()
    years = monthly.assign(year=monthly.month.dt.year).groupby("year")[["us", "non_us"]].sum()

    # Charts
    chart_files = {
        "map": charts.exposure_map(pt, GEOJSON, chart_dir / "exposure_map.png"),
        "index": charts.us_vs_other(tr, chart_dir / "us_vs_other_index.png"),
        "event": charts.event_study(es, chart_dir / "event_study.png"),
        "products": charts.product_effects(dprod, chart_dir / "product_effects.png"),
        "scenario": charts.scenario_by_province(bp, g, chart_dir / "scenario_by_province.png"),
    }

    canada = bp[bp.abbr == "CAN"].iloc[0]
    rob_i = rob.set_index("specification")
    summary = _plain({
        "data_through": tr.month.max().strftime("%Y-%m"),
        "canada": {"exports_2025_billions": years.loc[2025].sum() / 1e6, "us_2025_billions": years.loc[2025, "us"] / 1e6,
                   "us_share_2024_pct": 100 * years.loc[2024, "us"] / years.loc[2024].sum(),
                   "us_share_2025_pct": 100 * years.loc[2025, "us"] / years.loc[2025].sum(),
                   "us_exports_pct_gdp_2025": 100 * (years.loc[2025, "us"] / 1000) / g[g.year == 2025].gdp_millions.sum()},
        "provinces": pt.drop(columns=["province"]).set_index("abbr").to_dict(orient="index"),
        "jan_oct": ytd.set_index("province").to_dict(orient="index"),
        "did": {"main": main, "robustness": rob.to_dict(orient="records"), "by_product": dprod.to_dict(orient="records"),
                "by_product_short_pre": dprod_short.to_dict(orient="records"), "by_province": dprov.to_dict(orient="records"),
                "event_study": es.to_dict(orient="records"),
                "excl_metals_energy": rob_i.loc["Excluding metal and mineral products and energy"].to_dict(),
                "placebo": rob_i.loc["Placebo: fake start in Mar 2024, data to Feb 2025 only"].to_dict()},
        "scenario": {"id": head, "name": scen_out[head]["name"], "canada": canada.drop(["province", "abbr"]).to_dict(),
                     "by_province": bp[bp.abbr != "CAN"].set_index("abbr").drop(columns=["province"]).to_dict(orient="index"),
                     "by_product": scen_out[head]["by_product"].set_index("product").to_dict(orient="index")},
    })
    (out_dir / "summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")

    sources = []
    for key in ["trade", "io", "gdp_industry", "gdp", "employment"]:
        x = statcan.load_extract(key, raw_dir)
        sources.append({"table": x["table"], "title": x["title"], "released": x["release_time"][:10],
                        "retrieved": x["retrieved"], "link": x["doi"]})
    wb_path = workbook.build(out_dir / "Canada_US_Trade_Exposure_Workbook.xlsx", pt=pt, ytd=ytd, emp=e, prod=prod,
                             product_list=product_list, weights=w, m=m, default_drop=scenarios[0]["drop_pct"],
                             did_main=main, robustness=rob, did_products=dprod, did_provinces=dprov, event=es,
                             monthly=monthly, sources=sources, checks=checks)

    pdf_path = None
    if pdf:
        pdf_path = briefing.render_pdf(briefing.html(summary, chart_files), out_dir / "Briefing_Note.pdf")
    write_manifest(out_dir, raw_dir, config)
    return {"summary": summary, "workbook": wb_path, "briefing": pdf_path, "checks": checks}


def write_manifest(out_dir: Path = ROOT / "outputs", raw_dir: Path = statcan.RAW,
                   config: Path = ROOT / "config" / "scenarios.yaml") -> Path:
    """SHA-256 of every input and output, so any file can be checked against this run."""
    checks = json.loads((out_dir / "checks.json").read_text(encoding="utf-8"))
    manifest = {
        "written_at_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "inputs": {p.name: statcan.sha256(p) for p in sorted(raw_dir.glob("*.*json"))},
        "config": {config.name: statcan.sha256(config)},
        "checks_passed": sum(1 for gr in checks.values() for c in gr if c["passed"]),
        "checks_total": sum(len(gr) for gr in checks.values()),
        "outputs": {str(p.relative_to(out_dir)): statcan.sha256(p) for p in sorted(out_dir.rglob("*"))
                    if p.is_file() and p.name != "run_manifest.json"},
    }
    path = out_dir / "run_manifest.json"
    path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    return path


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--no-pdf", action="store_true", help="skip the briefing note PDF")
    ap.add_argument("--manifest-only", action="store_true",
                    help="only rewrite outputs/run_manifest.json (for example after saving the workbook with calculated values)")
    args = ap.parse_args(argv)
    if args.manifest_only:
        print(f"Manifest: {write_manifest()}")
        return 0
    r = run(pdf=not args.no_pdf)
    s = r["summary"]
    d, c = s["did"]["main"], s["scenario"]["canada"]
    print(f"Checks passed: {sum(len(v) for v in r['checks'].values())}")
    print(f"US share of exports: {s['canada']['us_share_2024_pct']:.1f}% (2024) -> {s['canada']['us_share_2025_pct']:.1f}% (2025)")
    print(f"US-bound vs other exports since Mar 2025: {d['pct']:+.1f}% (95% CI {d['pct_lo']:.1f} to {d['pct_hi']:.1f})")
    print(f"10% drop: GDP ${c['gdp_all_provinces'] / 1000:,.1f}B ({c['gdp_within_pct_of_gdp']:.2f}% of GDP), "
          f"{c['jobs_all_provinces']:,.0f} jobs")
    print(f"Workbook: {r['workbook']}")
    if r["briefing"]:
        print(f"Briefing note: {r['briefing']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
