# Canada-US Trade Exposure: Provinces, Tariffs and Economic Impact

Which provinces depend most on selling to the United States, how their exports shifted after the US tariffs of March 2025, and how much GDP and how many jobs a fall in US-bound exports would put at risk. Built on five Statistics Canada tables. One command checks the data, runs the analysis and produces charts, an Excel workbook with live formulas and a two-page briefing note for non-technical readers.

| | |
|---|---|
| Data | 5 Statistics Canada tables through the Web Data Service: 280 monthly trade series (10 provinces, 11 product sections, US and all countries, Jan 2021 to Oct 2026), 4,340 input-output multipliers, GDP by industry, GDP and employment by province |
| Exposure | US share of exports, US-bound exports as a share of GDP, product mix, Jan to Oct 2026 against the same months of 2024 |
| Tariff shift | Difference-in-differences on 5,014 province-product-months: US-bound against other exports of the same province, product and month (fractional logit, equivalent to PPML with fixed effects), errors clustered by province-product, event study by quarter, 8 robustness checks including a placebo |
| Impact model | 2023 provincial input-output multipliers: direct, indirect and induced effects on GDP, jobs, labour income and output, inside the exporting province and in the rest of Canada |
| Checks | 6 data checks before anything is published, plus 4 live checks in the workbook |
| Tests | 24 (data checks, hand calculations, PPML equivalence, recovery of a known effect, clustered errors against statsmodels, workbook formulas against the Python results, data refresh) |
| Outputs | 5 charts including a province map, Excel workbook (2,175 formulas), briefing note PDF, tidy CSVs ready for Power BI or Excel |

## Results

| Province | US share of exports | US-bound exports, % of GDP | Largest US-bound product | Shift since March 2025 (95% CI) | GDP at risk, % of GDP | Jobs at risk in the province |
|---|---|---|---|---|---|---|
| Newfoundland and Labrador | 34.2% | 10.6% | Energy (52%) | -53% (-66 to -34) | 0.79% | 1,100 |
| Prince Edward Island | 80.0% | 17.7% | Consumer goods (55%) | +14% (-19 to +61) | 1.02% | 900 |
| Nova Scotia | 69.2% | 6.5% | Motor vehicles and parts (34%) | +6% (-18 to +38) | 0.38% | 2,400 |
| New Brunswick | 90.4% | 27.6% | Energy (39%) | -7% (-24 to +13) | 0.94% | 3,700 |
| Quebec | 71.6% | 13.0% | Metal and mineral products (22%) | -26% (-37 to -14) | 0.82% | 36,700 |
| Ontario | 71.4% | 15.1% | Motor vehicles and parts (33%) | -43% (-68 to +2) | 0.83% | 69,200 |
| Manitoba | 65.8% | 12.8% | Consumer goods (22%) | -30% (-55 to +9) | 0.79% | 5,200 |
| Saskatchewan | 54.3% | 20.5% | Energy (54%) | -11% (-19 to -4) | 1.56% | 4,500 |
| Alberta | 85.4% | 31.5% | Energy (82%) | -43% (-64 to -9) | 2.53% | 35,800 |
| British Columbia | 50.9% | 6.2% | Forestry and building materials (24%) | -9% (-13 to -4) | 0.47% | 13,900 |
| **Canada (10 provinces)** | **71.9%** | **16.0%** | | **-33% (-49 to -13)** | **1.28%*** | **217,300*** |

Exposure is for 2025. The shift is the change in US-bound exports relative to exports to other countries of the same province, product and month. GDP and jobs at risk are the within-province effects of a 10% drop in each province's 2025 US-bound exports. *Canada row includes effects in every province.

What the numbers say:

- **Dependence is uneven.** US-bound exports were worth 31.5% of GDP in Alberta and 27.6% in New Brunswick, but about 6% in Nova Scotia and British Columbia. The US took 76.2% of the ten provinces' exports in 2024 and 71.9% in 2025.
- **US-bound exports held level; everything else grew.** From January to October 2026, US-bound exports were $453.7 billion against $453.9 billion in the same months of 2024, while exports to other countries rose 51%.
- **Relative to other markets, US-bound exports are a third lower.** The main estimate is -33.5% (95% CI -49.4% to -12.5%). The gap opened in the second quarter of 2025 and has stayed between -19% and -37% in every quarter since; before the tariffs it was close to zero, and a placebo start date a year earlier gives -6.0% (CI -15.0% to +4.0%).
- **Not all of it is the tariffs.** Metal and mineral products moved most (-64%): that section mixes steel and aluminum, which faced 50% US tariffs from June 2025, with unwrought gold, whose shipments to the United Kingdom rose with its price. Energy (-48%) was also pulled toward Asia by the Trans Mountain expansion; measured from June 2024 only, it is -36%. Leaving out both sections, the shift for all other goods is -13.0% (CI -17.9% to -7.7%).
- **A 10% drop in US-bound exports would cost about $41.2 billion of GDP and 217,300 jobs.** The lost sales are $50.9 billion. Alberta would lose the most relative to its size (2.53% of GDP), then Saskatchewan (1.56%); Ontario would lose the most jobs (69,200). About 18% of the GDP loss lands outside the exporting province, through supply chains.

## Method in brief

**Tariff shift.** For each province, product section and month, the share of exports going to the US is modelled as a logistic function of a province-product effect and a dummy for March 2025 onward, weighted by the cell's total exports. This is the same estimator as Poisson pseudo-maximum likelihood (PPML) on US and non-US exports with province-product-month and province-product-destination fixed effects (a test checks the two agree to seven decimals). Comparing destinations within the same province, product and month cancels prices, harvests, plant shutdowns and the exchange rate whenever they hit both destinations alike. Standard errors are clustered by province-product (109 clusters). See `docs/methods.md`.

**Impact.** The shock is the drop times 2025 US-bound exports by province and product. Single-industry sections go to their input-output industry (all manufactured goods to manufacturing, ores to mining). Mixed sections (energy, farm and food, forestry) are split across their industries by each industry's 2023 output in the province: GDP by industry divided by its GDP-to-output ratio. Output weights are used because an export value is a sales value; GDP weights would understate refineries and food plants, which add little value per dollar of sales. Effects are the shock times Statistics Canada's 2023 provincial multipliers.

## Running it

```bash
pip install -r requirements.txt
python -m src.run            # checks, exposure, tariff shift, scenario, charts, workbook, briefing note
python -m src.run --no-pdf   # same, without the briefing PDF (no Chrome needed)
python -m pytest             # 24 tests
python -m src.fetch_statcan  # refresh the data from Statistics Canada, then run again
```

To try another scenario, add it to `config/scenarios.yaml` (a default drop and optional drops by product section), or type drops into the yellow cells on the workbook's Scenario sheet.

The workbook's formulas calculate when it is opened in Excel or LibreOffice. One test compares those calculated values with the Python results, so it runs on a workbook that has been opened and saved (or recalculated with LibreOffice) and skips otherwise. After saving the workbook with calculated values, `python -m src.run --manifest-only` refreshes the file hashes in `outputs/run_manifest.json`.

## Project layout

```
config/scenarios.yaml        scenario definitions (drop in US-bound exports by product section)
data/raw/                    Statistics Canada extracts (JSON, with the exact requests behind them) and province boundaries
data/processed/              tidy CSVs written by the run
src/statcan.py               reads the extracts and labels every series from the table's own dimension lists
src/fetch_statcan.py         refreshes the extracts from the Web Data Service
src/exposure.py              exposure tables and data checks
src/did.py                   tariff-shift model, robustness checks, event study, clustered errors
src/io_scenario.py           industry weights, effective multipliers, scenario impacts
src/charts.py                charts (PNG)
src/workbook.py              Excel workbook with live formulas
src/briefing.py              two-page briefing note (HTML to PDF)
src/run.py                   runs everything; stops before publishing if a check fails
tests/                       24 tests
outputs/                     charts, tables, workbook, briefing note, summary.json, checks.json, run_manifest.json
docs/                        methods, sources, data dictionary
```

## Data sources

| Table | Content | Used for |
|---|---|---|
| 12-10-0175-01 | International merchandise trade by province, commodity, and principal trading partners | Domestic exports by province, product section and destination; imports by province (monthly, customs basis) |
| 36-10-0113-01 | Input-output multipliers, provincial and territorial, summary level | 2023 direct, indirect, induced and total multipliers |
| 36-10-0711-01 | GDP at basic prices, by industry, provinces and territories | 2023 industry weights for mixed product sections |
| 36-10-0222-01 | GDP, expenditure-based, provincial and territorial, annual | 2025 GDP at market prices |
| 14-10-0327-01 | Labour force characteristics by gender and detailed age group, annual | 2025 employment |

Adapted from Statistics Canada, the tables above. This does not constitute an endorsement by Statistics Canada of this product. The extracts in `data/raw` are reproduced and distributed on an "as is" basis with the permission of Statistics Canada, under the Statistics Canada Open Licence. Province boundaries for the map are from Natural Earth (public domain). Release dates and links are in `docs/sources.md`.

## Limits

- The tariff-shift estimate compares destinations; it cannot say how much of the relative fall came from weaker US demand and how much from stronger demand elsewhere. Gold prices and new pipeline capacity moved trade at the same time, which is why the estimate without metal products and energy is reported alongside the main one.
- Product sections are broad. A section-level estimate mixes goods that faced different tariffs (for example steel and gold), and CUSMA-compliant goods largely crossed duty-free.
- Input-output results are gross, one-year estimates: fixed input patterns, spare capacity, unchanged prices and no redirection of lost sales. Applying 2023 jobs multipliers to 2025 dollars overstates jobs slightly, and export values include transport and wholesale margins. Jobs are a count, not full-time equivalents.
- Trade values are customs basis, current dollars and not seasonally adjusted. Imports are recorded in the province where goods clear customs.
