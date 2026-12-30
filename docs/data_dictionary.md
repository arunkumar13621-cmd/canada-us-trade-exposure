# Data dictionary

Money is in Canadian dollars, current prices. Trade values in the raw data are in thousands of dollars; outputs say their unit in the column name (`_thousands`, `_millions`, `_billions`, `_pct`).

## data/processed

| File | Columns |
|---|---|
| trade_province_product_monthly.csv | province, flow (Domestic export, Import), product (NAPCS section or Total of all merchandise), month, all_countries, us, non_us ($ thousands; non_us = all_countries - us) |
| io_multipliers_2023.csv | province, industry, variable (output, gdp, labour_income, jobs, imports), type (direct, indirect, simple, induced, total, type_i, type_ii), coverage (within, all_provinces), value (per $ of output; jobs per $1M of output) |
| gdp_by_industry_2023.csv | province, naics, gdp_millions (GDP at basic prices, 2023) |

## outputs/tables

| File | Content |
|---|---|
| province_exposure_2025.csv | exports, US-bound exports, US share, GDP, US-bound exports as % of GDP, largest US-bound product and its share, US share of imports |
| exports_by_province_product_2025.csv | 2025 exports by province and product section, all countries, US, other countries, US share |
| exports_jan_oct_change.csv | Jan to Oct of the latest year against two years and one year earlier, US-bound and other exports |
| did_main_and_robustness.csv | specification, pct (exp(b) - 1, %), pct_lo, pct_hi (95% CI), b, se, p, n, clusters, converged |
| did_by_product.csv, did_by_province.csv | the same estimate for each product section or province, with the 2024 US share and 2024 exports |
| did_event_study.csv | quarter, pct, pct_lo, pct_hi, b, se, p, base (2024Q3) |
| io_industry_weights.csv | province, product, weight for each input-output industry, basis |
| io_effective_multipliers.csv | province, product, measure, coverage, effect (direct, indirect, induced, total), multiplier |
| scenario_uniform_10_by_province.csv | shock_millions; output, gdp, labour_income ($ millions) and jobs for within, spillover and all_provinces; gdp_within split into direct, indirect and induced; gdp_within_pct_of_gdp; jobs_within_pct_of_employment (Canada row: all effects over national totals) |
| scenario_uniform_10_by_product.csv | effects in all provinces by product section, GDP per dollar of lost exports, jobs per $1M |

## outputs

| File | Content |
|---|---|
| summary.json | the numbers quoted in the briefing note and README |
| checks.json | data checks and results |
| run_manifest.json | SHA-256 hashes of inputs, config and outputs |
| Canada_US_Trade_Exposure_Workbook.xlsx | Scenario calculator, exposure, tariff-shift estimates, exports by product, multipliers, industry weights, effective multipliers, monthly exports, checks |
| Briefing_Note.pdf | two-page note for non-technical readers |
| charts/*.png | exposure map, exports by destination, event study, effects by product, GDP at risk by province |
