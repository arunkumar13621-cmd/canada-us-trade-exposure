# Methods

## 1. Exposure

For each province, 2025 domestic exports (customs basis) give the US share of exports and US-bound exports as a share of GDP at market prices (table 36-10-0222-01). Domestic exports are goods produced or materially transformed in the province; re-exports are excluded. The product mix uses the 11 product sections of the North American Product Classification System (NAPCS); special transactions are left out of section-level work. Jan to Oct 2026 is compared with the same months of 2024, the last year before tariff threats.

## 2. Tariff shift

**Data.** One row per province p, product section s and month t from January 2023 to October 2026: exports to the US (US) and to all other countries (OTHER = all countries minus US). 5,060 rows; 43 months with no exports at all are dropped, as is one province-product pair whose US share never varies (always 0% or 100%), leaving 5,014 rows in 109 province-product cells.

**Model.** Poisson pseudo-maximum likelihood (PPML) on both destinations:

    E[X_psdt] = exp(a_psd + g_pst + b * US_d * POST_t)

g_pst is a fixed effect for every province-product-month, so anything that moves both destinations in the same month (prices, harvests, plant shutdowns, the exchange rate) drops out. a_psd lets each province-product have its own usual US share. POST_t = 1 from March 2025 (tariffs took effect on March 4, 2025). With two destinations and the g_pst effects, PPML gives exactly the same b as a fractional logit of the US share of each cell's exports, weighted by the cell's total exports:

    E[share_pst] = logistic(a_ps + b * POST_t),  weights = total exports of the cell

That form is estimated (statsmodels GLM, binomial family). `tests/test_did.py` fits both on a subset and checks they agree to seven decimals.

**Reading b.** exp(b) - 1 is the change in US-bound exports relative to exports elsewhere. It is a relative change: a fall in US-bound exports and a rise in other exports both push it down.

**Standard errors.** Cluster-robust (sandwich) by province-product cell, with the G/(G-1) small-sample correction; the cell fixed effects are nested within clusters, so they are not counted again. A test checks the code against statsmodels.

**Event study.** POST is replaced by a dummy for each quarter, with 2024 Q3 (before the November 2024 tariff threat) as the base.

**Robustness checks.** Calendar-month effects; dropping December 2024 to February 2025, when shipments were rushed ahead of the tariffs; a pre-period from June 2024 only, after the Trans Mountain pipeline expansion opened routes to Asia (May 2024); a longer pre-period from January 2022; equal weights for every row; a placebo with a fake start in March 2024 using data to February 2025 only; and dropping metal and mineral products (gold), then energy as well.

**Heterogeneity.** Separate post-tariff effects by product section and by province in one model each.

## 3. GDP and jobs at risk

**Shock.** Drop (%) x 2025 US-bound exports, by province and product section. The default scenario is a 10% drop for every section (`config/scenarios.yaml`).

**From products to industries.** Statistics Canada's provincial multipliers are published for input-output industries (summary level). Each product section is assigned to the industries that make it:

| Product section | Input-output industries (weights from 2023 output in the province) |
|---|---|
| Energy products | Mining, quarrying, and oil and gas extraction (oil and gas extraction; coal mining); Utilities (electric power); Manufacturing (petroleum and coal products) |
| Farm, fishing and intermediate food products | Crop and animal production; Fishing, hunting and trapping; Manufacturing (food manufacturing) |
| Forestry products and building and packaging materials | Forestry and logging; Manufacturing (wood products; paper) |
| Metal ores and non-metallic minerals | Mining, quarrying, and oil and gas extraction (single industry) |
| All other sections | Manufacturing (single industry) |

Output for each industry = 2023 GDP at basic prices (table 36-10-0711-01) / the industry's GDP-to-output ratio, which is its direct GDP multiplier in table 36-10-0113-01. Output is used rather than GDP because an export value is a sales value: refineries and food plants add little value per dollar of sales, so GDP weights would understate them. For New Brunswick, for example, GDP weights would send 58% of energy exports to electricity; output weights send 26%.

**Effects.** For each province, section, measure (GDP at basic prices, jobs, labour income, output) and coverage:

    effect = shock x sum over industries i of (weight_i x multiplier_i)

Totals use the published total multipliers; the direct, indirect and induced split uses the published components, which can differ from the total by rounding (largest gap 0.001 per dollar). Within-province multipliers count effects inside the exporting province; all-provinces multipliers add the rest of Canada, so the difference is the spillover. The national total adds each province's all-provinces effect. GDP effects are divided by 2025 GDP at market prices and jobs by 2025 Labour Force Survey employment.

**Limits.** Fixed input patterns, spare capacity, unchanged prices and no redirection of lost sales: the results are gross, upper-end estimates for one year. Statistics Canada notes that induced effects tend to overstate impacts within one production cycle. 2023 jobs multipliers applied to 2025 dollars overstate jobs by roughly the price growth since 2023. Export values include transport and wholesale margins that a stricter model would assign to those industries.

## 4. Quality assurance

Before anything is published the run checks that product sections add up to the all-merchandise total for every province and month (both destinations), that US exports never exceed exports to all countries, that every series has all 70 months, that the published multipliers add up (direct + indirect = simple; simple + induced = total; within-province never above all provinces), that industry weights add to 1 and that the effective multipliers add up. The workbook repeats four of these as live formulas. `outputs/run_manifest.json` records SHA-256 hashes of every input and output.
