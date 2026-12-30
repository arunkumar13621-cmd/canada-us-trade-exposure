"""Two-page briefing note for non-technical readers (HTML rendered to PDF with headless Chrome)."""
from __future__ import annotations

import base64
import shutil
import subprocess
import tempfile
from pathlib import Path

NAMES = {"NL": "Newfoundland and Labrador", "PE": "Prince Edward Island", "NS": "Nova Scotia", "NB": "New Brunswick",
         "QC": "Quebec", "ON": "Ontario", "MB": "Manitoba", "SK": "Saskatchewan", "AB": "Alberta", "BC": "British Columbia"}
MONTHS = {"01": "January", "02": "February", "03": "March", "04": "April", "05": "May", "06": "June", "07": "July",
          "08": "August", "09": "September", "10": "October", "11": "November", "12": "December"}


def _img(path: Path) -> str:
    return "data:image/png;base64," + base64.b64encode(path.read_bytes()).decode()


def _row(records: list[dict], key: str, value: str) -> dict:
    return next(r for r in records if r[key] == value)


def _level(pct: float) -> str:
    return "almost exactly level with" if abs(pct) < 0.5 else f"{pct:+.1f}% compared with"


def _jobs(n: float) -> str:
    return f"{round(n, -2):,.0f}"


def html(s: dict, charts: dict) -> str:
    c, d, sc = s["canada"], s["did"], s["scenario"]
    main, core, placebo = d["main"], d["excl_metals_energy"], d["placebo"]
    P = s["provinces"]
    ranked = sorted(P, key=lambda a: -P[a]["us_exports_pct_gdp"])
    top3 = ranked[:3]
    low2 = ranked[-2:]
    jo = s["jan_oct"]["Canada (10 provinces)"]
    prod = d["by_product"]
    metals = _row(prod, "product", "Metal and non-metallic mineral products")
    energy = _row(prod, "product", "Energy products")
    energy_short = _row(d["by_product_short_pre"], "product", "Energy products")
    autos = _row(prod, "product", "Motor vehicles and parts")
    es = {r["quarter"]: r for r in d["event_study"]}
    post_q = [r["pct"] for q, r in es.items() if q >= "2025Q2"]
    ca, bp = sc["canada"], sc["by_province"]
    sp = sorted(bp, key=lambda a: -bp[a]["gdp_within_pct_of_gdp"])
    spill_share = 100 * ca["gdp_spillover"] / ca["gdp_all_provinces"]
    yy, mm = s["data_through"].split("-")
    through = f"{MONTHS[mm]} {yy}"

    rows = "".join(
        f"<tr><td>{NAMES[a]}</td><td>{bp[a]['shock_millions'] / 1000:,.1f}</td><td>{bp[a]['gdp_within'] / 1000:,.2f}</td>"
        f"<td>{bp[a]['gdp_within_pct_of_gdp']:.2f}%</td><td>{_jobs(bp[a]['jobs_within'])}</td>"
        f"<td>{_jobs(bp[a]['jobs_spillover'])}</td></tr>" for a in sp)
    rows += (f"<tr class='tot'><td>Canada (10 provinces)</td><td>{ca['shock_millions'] / 1000:,.1f}</td>"
             f"<td>{ca['gdp_all_provinces'] / 1000:,.2f}*</td><td>{ca['gdp_within_pct_of_gdp']:.2f}%*</td>"
             f"<td>{_jobs(ca['jobs_all_provinces'])}*</td><td></td></tr>")

    return f"""<!DOCTYPE html><html><head><meta charset="utf-8"><style>
@page {{ size: Letter; margin: 0.55in 0.6in 0.55in 0.6in; }}
body {{ font-family: 'DejaVu Sans', Arial, sans-serif; font-size: 9.3pt; color: #191919; line-height: 1.35; }}
h1 {{ font-size: 16pt; margin: 0 0 2px 0; }}
.sub {{ color: #555; font-size: 8.8pt; margin-bottom: 9px; }}
h2 {{ font-size: 11pt; margin: 11px 0 4px 0; color: #1F4E79; }}
.tiles {{ display: flex; gap: 8px; margin: 6px 0 4px 0; }}
.tile {{ flex: 1; border: 1px solid #d9d9d9; border-radius: 6px; padding: 7px 9px; }}
.tile .n {{ font-size: 15pt; font-weight: bold; }}
.tile .l {{ font-size: 8pt; color: #444; }}
img {{ width: 100%; margin: 3px 0 2px 0; }}
img.map {{ width: 48%; display: block; margin: 0 auto; }}
img.idx {{ width: 74%; display: block; margin: 0 auto; }}
img.sc {{ width: 88%; display: block; margin: 0 auto; }}
table {{ border-collapse: collapse; width: 100%; font-size: 8.5pt; margin: 4px 0; }}
th, td {{ border-bottom: 1px solid #e0e0e0; padding: 2.5px 5px; text-align: right; }}
th:first-child, td:first-child {{ text-align: left; white-space: nowrap; }}
th {{ background: #f2f2f2; font-weight: bold; }}
tr.tot td {{ font-weight: bold; border-top: 1px solid #999; }}
.note {{ font-size: 7.8pt; color: #555; }}
.pb {{ page-break-before: always; }}
p {{ margin: 3px 0 5px 0; }}
</style></head><body>
<h1>How much do the provinces rely on the US?</h1>
<div class="sub">A quick look at who sells the most to the US, what changed after the tariffs of March 2025, and what a 10% drop in those sales could cost. Trade data to {through}; data adapted from Statistics Canada.</div>
<div class="tiles">
 <div class="tile"><div class="n">{c['us_share_2025_pct']:.1f}%</div><div class="l">of 2025 exports went to the US ({c['us_share_2024_pct']:.1f}% in 2024)</div></div>
 <div class="tile"><div class="n">{abs(main['pct']):.0f}% lower</div><div class="l">US sales vs. sales elsewhere since March 2025</div></div>
 <div class="tile"><div class="n">${ca['gdp_all_provinces'] / 1000:,.1f}B</div><div class="l">of GDP at stake if US sales fell 10% ({ca['gdp_within_pct_of_gdp']:.1f}% of GDP)</div></div>
 <div class="tile"><div class="n">{round(ca['jobs_all_provinces'], -3):,.0f}</div><div class="l">jobs at stake in the same scenario</div></div>
</div>

<h2>Who depends most on the US?</h2>
<p>The ten provinces sold ${c['us_2025_billions']:,.0f} billion of goods to the US in 2025, about {c['us_exports_pct_gdp_2025']:.0f}% of their combined GDP. But it varies a lot. Those sales were equal to {P[top3[0]]['us_exports_pct_gdp']:.1f}% of GDP in {NAMES[top3[0]]}, {P[top3[1]]['us_exports_pct_gdp']:.1f}% in {NAMES[top3[1]]} and {P[top3[2]]['us_exports_pct_gdp']:.1f}% in {NAMES[top3[2]]}, but only {P[low2[0]]['us_exports_pct_gdp']:.1f}% in {NAMES[low2[0]]} and {P[low2[1]]['us_exports_pct_gdp']:.1f}% in {NAMES[low2[1]]}. What a province sells matters too: energy makes up {P['AB']['top_us_product_share_pct']:.0f}% of Alberta's US sales and {P['SK']['top_us_product_share_pct']:.0f}% of Saskatchewan's, while vehicles and auto parts lead in Ontario ({P['ON']['top_us_product_share_pct']:.0f}%).</p>
<img class="map" src="{_img(charts['map'])}">

<h2>What changed after March 2025?</h2>
<p>Sales to the US didn't collapse. From January to {MONTHS[mm]} {yy}, they were {_level(jo['us_vs_2y_pct'])} the same months of {int(yy) - 2}. The big change was everywhere else: sales to other countries grew {jo['non_us_vs_2y_pct']:.0f}%. Comparing the two for the same products from the same provinces, month by month, US sales now run about {abs(main['pct']):.0f}% lower than they would if both had moved together (likely between {abs(main['pct_hi']):.0f}% and {abs(main['pct_lo']):.0f}% lower). The gap opened in spring 2025 and has stayed between {abs(max(post_q)):.0f}% and {abs(min(post_q)):.0f}% every quarter since. Before the tariffs there was no real gap, and a test that pretends they started a year earlier finds none either.</p>

<img class="idx" src="{_img(charts['index'])}">
<div class="pb"></div>
<h2>Not all of it is the tariffs</h2>
<p>Two big product groups had other things going on. Metal and mineral products moved the most ({abs(metals['pct']):.0f}% lower). That group mixes steel and aluminum, which faced 50% US tariffs from June 2025, with gold, and gold sales to the United Kingdom and other buyers jumped as its price climbed. Energy moved {abs(energy['pct']):.0f}%, partly because the Trans Mountain pipeline expansion opened a route to Asia in May 2024. Counting only from June 2024, after it opened, the energy shift drops to {abs(energy_short['pct']):.0f}%. Take both groups out, and the shift for everything else is about {abs(core['pct']):.0f}% (likely between {abs(core['pct_hi']):.0f}% and {abs(core['pct_lo']):.0f}%), with vehicles and auto parts at {abs(autos['pct']):.0f}%.</p>

<h2>What would a 10% drop cost?</h2>
<p>Say every province's US sales fell 10% from their 2025 level. That's ${ca['shock_millions'] / 1000:,.1f} billion in lost sales. Suppliers and households would then cut back too, so GDP would come out about ${ca['gdp_all_provinces'] / 1000:,.1f} billion lower ({ca['gdp_within_pct_of_gdp']:.1f}%) and about {round(ca['jobs_all_provinces'], -3):,.0f} jobs would be at stake. {NAMES[sp[0]]} would feel it most for its size, losing {bp[sp[0]]['gdp_within_pct_of_gdp']:.1f}% of its GDP, followed by {NAMES[sp[1]]} at {bp[sp[1]]['gdp_within_pct_of_gdp']:.1f}%. Ontario has the most jobs at stake ({_jobs(bp['ON']['jobs_within'])}) because it sells the most to the US. And about {spill_share:.0f}% of the GDP hit lands outside the province that made the goods, through supply chains.</p>
<img class="sc" src="{_img(charts['scenario'])}">
<table>
<tr><th>Province</th><th>Lost sales ($B)</th><th>GDP lost ($B)</th><th>Share of GDP</th><th>Jobs in the province</th><th>Jobs elsewhere</th></tr>
{rows}
</table>
<p class="note">* The Canada row counts effects in every province; the other rows show GDP and jobs inside each province, plus jobs in other provinces through supply chains. How to read this: the 10% drop is a what-if scenario, not a forecast. It uses Statistics Canada's 2023 input-output multipliers and assumes the lost sales aren't made up elsewhere and prices stay the same, so treat the numbers as upper-end estimates for one year. Jobs are a count of jobs, not full-time positions.</p>
<p class="note">Adapted from Statistics Canada, Tables 12-10-0175-01 (trade), 36-10-0113-01 (input-output multipliers), 36-10-0711-01 (GDP by industry), 36-10-0222-01 (GDP) and 14-10-0327-01 (employment). This does not constitute an endorsement by Statistics Canada of this product. Trade figures are customs basis, in current dollars and not seasonally adjusted.</p>
</body></html>"""


def render_pdf(html_text: str, out: Path) -> Path:
    chrome = shutil.which("google-chrome") or shutil.which("chromium") or shutil.which("chromium-browser")
    if not chrome:
        raise RuntimeError("Chrome or Chromium is needed to render the briefing note")
    with tempfile.TemporaryDirectory() as tmp:
        src = Path(tmp) / "briefing.html"
        src.write_text(html_text, encoding="utf-8")
        subprocess.run([chrome, "--headless=new", "--disable-gpu", "--no-sandbox", "--no-pdf-header-footer",
                        f"--print-to-pdf={out}", src.as_uri()], check=True, capture_output=True, timeout=180)
    return out
