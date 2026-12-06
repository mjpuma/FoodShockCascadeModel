# Legacy flood and export-ban benchmarks

[Repository home](../README.md) · [Scenario design guide](scenario-design.md)

These comparisons use illustrative shocks on the **2018–2021 mean network**. They do not reconstruct historical flood impacts or establish validated conversion factors. Run commands from the repository root; use a separate checkout if preserving the tracked outputs.

[Assumptions](#what-was-run-and-what-was-not) · [Legacy network](#network-package) · [Commands and figures](#benchmark-and-figures) · [Allocation and checks](#which-allocation-rule-for-a-flood-run)

## Flood scenarios

### Data that stays local

Keep collaborator shock workbooks and derived results out of Git. Store them with their manifests in the project archive. The tracked placeholder shocks, legacy metric-ton network and benchmark outputs contain no collaborator workbooks.

### What was run, and what was not

The flood figures on the 2018 to 2021 mean use the FSC rules listed below. Year-specific workbooks use a separate workflow with stock-then-split as the primary rule and modified PTA as a sensitivity.

| Run | Rule in the code | Stocks | Trade |
|---|---|---|---|
| PTA, frozen | `freeze_empty_reserves = TRUE` | Unused when alpha is 0 | Every exporter with zero usable reserves is frozen. At alpha 0 that is everyone. |
| PTA, reroute | `freeze_empty_reserves = FALSE` | Unused when alpha is 0 | Other exporters can still move grain on existing links. A ban stays closed. |
| RTA | `sim_cascade_RTA` | Same alpha | Extra trade is offered only out of remaining reserves. At alpha 0 there is no offer. |

Alpha 1 in those runs means all USDA beginning stocks may be drawn. The published default remains PTA with the freeze on. Turning the freeze off is a comparison switch for the flood figures. It is not a new default.

The placeholder shocks are illustrative, not estimates of historical flood losses. Each row is marked `illustrative_placeholder`. A US shock affects the whole United States node, not just a Midwest subset. The year column is metadata. These runs stay on the 2018 to 2021 mean even when the year is earlier. Several rows with the same `event_id` are one scenario, so more than one country can lose production together.

| Event | Crop | Node | Production loss | Reactive ban |
|---|---|---|---|---|
| Thailand 2011 | Milled rice | THA | 15% | 95% |
| Pakistan 2022 | Wheat | PAK | 10% | 95% |
| Pakistan 2022 | Milled rice | PAK | 10% | 95% |
| Myanmar 2008 | Milled rice | MMR | 15% | 95% |
| US Midwest 2011 | Maize | USA | 10% | 95% |
| US Midwest 2011 | Wheat | USA | 5% | 95% |

To reproduce the illustrative comparison on its original mean network:

```
Rscript main/run_allocation_comparison.R
```

Each row needs `event_id`, `crop`, `year`, `iso3` or `fao_code`, and either `production_loss_fraction` or `production_loss_mt`. A fraction is a positive share of baseline production. Metric tons are positive losses. `reactive_ban_fraction` is optional and is the sensitivity, not the flood experiment. `shock_source` records provenance. `main/read_flood_shocks.R` rejects an unknown country, a duplicate country inside one event, a fraction outside (0, 1], and a metric ton loss above that country's baseline production. Do not overwrite the tracked placeholder inputs for a new analysis. This benchmark does not produce a verified annual run. Do not treat the current maps as historical results. Do not switch these benchmarks onto the annual networks unless that is an explicit later decision. The annual files remain in the network package.

### Annual workbook runs are separate

The [annual input and provenance guide](annual-inputs-and-provenance.md#4-author-the-shock-workbook-before-running) is the reference for the workbook schema, solver settings and required checks. Do not reuse `main/plot_flood_report.py` to label new results: it uses fixed paths from an archived draft. Use the actual run manifest and CSVs instead.

### Network package

The following notes describe the tracked legacy partner package and its conventions. They are not an approval of the historical mass factors, including the bread factor.

`main/export_inputs.py` writes `outputs/export_for_partners/` and `outputs/export_for_partners.zip`. Units are metric tons. Years are 2002 to 2024. Crops are milled rice, wheat, maize, and soybean. `README_FSC_Inputs.md` in that folder is the column-by-column note.

Rice production is FAO item 27 (paddy) times 0.67. Rice trade uses 0.67 for paddy, 0.8375 for husked rice, and 1 for milled rice, broken rice, and rice flour. PSD `Rice, Milled` is already milled and is not scaled again. Wheat trade adds flour, pasta, bread, bulgur, germ, and pastry as wheat-grain equivalents. Maize trade adds germ and flour. Maize oil and green maize are excluded. Soybean is beans only. Oil and cake are excluded. The factors are in `ancillary/mass_equivalent_factors.csv`. They are project assumptions. PSD values are published in thousand metric tons and stored here in metric tons. The PSD market year is joined to the FAO calendar year on the year number. There is no marketing-year shift.

Trade is FAOSTAT export quantity. Self-trade is dropped. Flows outside the 195-country list are dropped. Re-exports are netted for Hong Kong, the United Arab Emirates, Singapore, the Netherlands, and Italy. For each hub, re-exports are `min(exports, imports)`, and the export row is scaled down by that amount. The removed flow is not assigned to an upstream seller. `trade_mt_net` is the column to use. Its world sum is a sum of bilateral flows, so it can sit above a published "world trade" total.

`beginning_stocks_mt` is blank when USDA has no row. `PSD_Missing_Flag` is 1 only then. `reserves_imputed_mt` is optional: the same-year median stock-to-use of countries with a reported stock, times domestic use. The flood benchmark fills missing stocks with this imputation, then with zero if needed. Both columns are in the file.

EU stocks are one USDA row and are shared across the EU-28 member list in `ProcessInputs_funcs.R`, including the United Kingdom. Malta is in the 195 and is not in that member list.

See the [exact-path build command](annual-inputs-and-provenance.md#3-build-an-annual-package) for a reviewed annual release. Running the exporter without `--conversion-review` is the legacy path. Keep raw snapshots and crosswalks pinned; do not overwrite or promote a tracked historical package. `main/export_inputs.R` is a thin wrapper around the same Python script.

### Benchmark and figures

The benchmark builds 2018 to 2021 mean networks from the metric-ton network package and runs export bans plus the placeholder flood shocks.

```
Rscript main/run_flood_benchmarks.R
```

Bans cover wheat exporters (Russia, Canada, EU-28, the United States, Ukraine, Australia, Argentina, Kazakhstan, Pakistan) and rice exporters (India, Thailand, Vietnam, Pakistan, the United States, Myanmar). Restrictions are 50% and 95%. Durations are a full year and six months, with the six-month case counted as half of the annual fraction. Alpha is 0, 0.25, 0.5, and 1. Results go to `outputs/flood_benchmarks/benchmark_results.csv`. The rice price column in that file uses an uncalibrated index (`beta_surplus = -1`, `beta_stu = -0.5`). It is not a world-price forecast and it is not plotted.

Country and edge detail for the figures:

```
Rscript main/export_figure_cases.R
python3 main/plot_report_figures.py
```

Figures and `REPORT.md` land in `outputs/flood_benchmarks/`. The figure cases are full-year 95% bans at alpha 0 and alpha 1, for the frozen PTA rule, the reroute PTA rule, and RTA on the headline shocks. The longer model note, with the food-security framing, is `outputs/flood_benchmarks/FSC_model_food_security.docx`.

Headline availability results on the 2018 to 2021 mean, 95% bans. MMT means million metric tons:

| Shock | Stocks unused, trade frozen | Stocks unused, trade can reroute | Beginning stocks usable |
|---|---|---|---|
| Russia wheat | 33.85 MMT (4.44% of world use) | 33.85 MMT (4.44%) | 0.18 MMT (0.02%) |
| India rice | 13.41 MMT (2.60%) | 13.41 MMT (2.60%) | 0.22 MMT (0.04%) |
| US maize | 55.86 MMT (4.86%) | 55.86 MMT (4.86%) | 4.02 MMT (0.35%) |

In these examples, rerouting does not change the global loss under the benchmark assumptions. The loss matches the grain held back as stocks. Rerouting changes which countries have lower modeled domestic use. With trade frozen, an Indian rice ban cuts Gulf use by about 70%. With rerouting, that Gulf loss is about 15%, and the metric tons show up as lower use in other rice exporters.

These percentages are shares of that commodity's use. They are not shares of calories or of a household diet.

### Which allocation rule for a flood run

`main/run_allocation_comparison.R` runs the same 2018 to 2021 mean network under three existing settings. It does not add a new trade rule.

| Name in the output | Code | Role |
|---|---|---|
| `modified_pta` | `sim_cascade_PTA`, `freeze_empty_reserves = FALSE` | Legacy benchmark alternative, not the primary rule in the verified annual runner. Other exporters can still move grain on existing links when usable reserves are zero. An explicit ban stays closed. The proportional update can multiply a thin existing link. |
| `published_pta` | `sim_cascade_PTA`, `freeze_empty_reserves = TRUE` | The published reference. At alpha 0 every exporter is frozen. `main.R` still uses this. |
| `rta` | `sim_cascade_RTA`, `rexp = 0.2` | Reserves-offer sensitivity. Extra exports come only from remaining reserves, and only one fifth of those reserves is offered on each pass. At alpha 0 that offer is zero, so the result matches published PTA. |

The grid is every placeholder flood, four values of alpha (0, 0.25, 0.5, 1), and two policies: the production shock alone, and that shock plus the reactive ban in the shock file. The production shock alone is the flood experiment. The ban is a sensitivity. The same script also repeats the wheat and rice export-ban grid under all three rules. `benchmark_results.csv` is left as the published PTA record.

On the placeholders, with reserves closed, the world consumption loss is the same under all three rules. The shocked country's share of that loss is not. Modified PTA keeps that share between 1.8 and 9.9 percent. Published PTA keeps it near 1 percent for a large exporter and much higher for a smaller one. Domestic use still takes only 1 percent of the remaining shortage on each pass, so the loss still leaves mostly through trade. That step was not changed.

Modified PTA often reaches the 50-iteration cap when alpha is 0. In longer diagnostic runs the global total can be stable even when country totals still move. Do not use capped runs for partner rankings. The cap was not raised. Mass-balance notes, including the constant maize residual and the EU-28 wheat gap under the published rule, are in `outputs/flood_benchmarks/ALLOCATION_COMPARISON.md`.

```
Rscript main/run_allocation_comparison.R
```

### Checks on the flood package

Historical checks reported for the tracked partner package (not verified release checks): production has 195 countries in every year from 2002 to 2024, no duplicate country-years, and no negative metric tons. Rice production uses the single factor 0.67. Trade files have no self-trade and no negative flows. 2024 production in the package is 798 MMT of wheat, 1,215 MMT of maize, 398 MMT of soybean, and 549 MMT of milled rice. Missing USDA wheat stock reports are flagged and left blank in the reported-stock column.

Wheat and rice ban runs close the world balance within 1 kt, except the EU-28 wheat ban with trade frozen, where the gap is about 0.37 MMT. Every maize run carries the same gap of about 0.12 MMT. That equals baseline maize use below zero in Slovenia and Luxembourg: their processed-product exports exceed production plus imports. The diagnostic floors that negative use at zero. The cascade does not create the gap, and the outputs are not adjusted to hide it. Rice has the same kind of gap, about 0.65 kt, in Slovenia. Modified PTA often hits the 50-iteration cap when alpha is 0. Do not use country estimates or rankings from capped-iteration cases.

```
Rscript tests/test_fsc_safety.R
Rscript tests/test_allocation_specs.R
Rscript tests/test_rice_price_step.R
Rscript tests/test_process_inputs.R
```

The safety test checks non-negative production, use, and exports, a zero diagonal, the alpha clamp, and the export-ban accounting. It does not reproduce a published table from the 2020 paper.
