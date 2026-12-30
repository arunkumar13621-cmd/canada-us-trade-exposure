# Sources

All Statistics Canada data were retrieved on 2026-12-12 through the Web Data Service (`getDataFromCubePidCoordAndLatestNPeriods`, `getCubeMetadata`). Each extract in `data/raw` records the product id, the coordinates requested and the number of periods, so `python -m src.fetch_statcan` can repeat the pull exactly. Series that the service returned without data are listed in each extract under `requested_without_data`.

| Table | Title | Released | Coverage used | Link |
|---|---|---|---|---|
| 12-10-0175-01 | International merchandise trade by province, commodity, and Principal Trading Partners | 2026-12-08 | 10 provinces; domestic exports by 11 product sections, special transactions and total; total imports; US and all countries; Jan 2021 to Oct 2026; 280 series | https://doi.org/10.25318/1210017501-eng |
| 36-10-0113-01 | Input-output multipliers, provincial and territorial, summary level | 2026-11-20 | 10 provinces; 2023; 7 industries; output, GDP, labour income, jobs, imports; 7 multiplier types; 2 coverages; 4,340 values | https://doi.org/10.25318/3610011301-eng |
| 36-10-0711-01 | Gross domestic product (GDP) at basic prices, by industry, provinces and territories | 2026-11-05 | 10 provinces; 12 industries; current dollars; 2021 to 2025 (2023 used) | https://doi.org/10.25318/3610071101-eng |
| 36-10-0222-01 | Gross domestic product, expenditure-based, provincial and territorial, annual | 2026-11-05 | 10 provinces; GDP at market prices, current prices; 2023 to 2025 | https://doi.org/10.25318/3610022201-eng |
| 14-10-0327-01 | Labour force characteristics by gender and detailed age group, annual | 2026-01-09 | 10 provinces; employment, total gender, 15 years and over; 2023 to 2025 | https://doi.org/10.25318/1410032701-eng |

Province boundaries (map only): Natural Earth, 1:50m Admin 1 states and provinces, public domain (https://www.naturalearthdata.com), Canadian features only.

Context used in the write-up: Statistics Canada's monthly trade releases in The Daily (2025 and 2026) attribute much of the growth in exports to countries other than the US to unwrought gold, mainly to the United Kingdom, and to crude oil shipped to Asia and Europe.

## Licence and attribution

Statistics Canada data are used under the Statistics Canada Open Licence (https://www.statcan.gc.ca/en/reference/licence).

- Extracts in `data/raw`: Source: Statistics Canada, the tables above, reference periods as listed. Reproduced and distributed on an "as is" basis with the permission of Statistics Canada.
- Charts, tables, workbook, briefing note and report: Adapted from Statistics Canada, the tables above. This does not constitute an endorsement by Statistics Canada of this product.
