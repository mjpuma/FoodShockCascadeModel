# Annual FSC inputs, conversions, and run records

[Repository home](../README.md) · [Scenario design guide](scenario-design.md) · [Model reference](model-reference.md)

This is the input contract for a **new annual Food Shock Cascade run**. It deliberately separates conversion evidence, software verification, and model interpretation. Passing the software checks does not validate a conversion for every product, validate a shock estimate, or establish predictive accuracy.

[Prepare inputs](#1-freeze-the-raw-inputs) · [Review factors](#2-review-the-conversion-direction-and-basis) · [Build](#3-build-an-annual-package) · [Workbook](#4-author-the-shock-workbook-before-running) · [Run and archive](#5-run-and-archive-the-result)

## Choose the workflow first

| Workflow | Inputs and units | Appropriate use |
|---|---|---|
| Annual cascade, verified mode | Item-level FAOSTAT production and exports, beginning stocks from USDA PSD, a reviewed mass-conversion registry, a hashed annual network package, and an explicit shock workbook. Each crop-year is run in metric tons on one commodity basis. | New simulations with traceable inputs. A qualifying network package must be rebuilt from the item-level snapshot. |
| Annual cascade, legacy mode | Tracked partner-package networks or another older annual package in metric tons; explicit legacy selection. | Reproducing or diagnosing an earlier result. Not evidence that the aggregate network used reviewed conversions. |
| [Published scenario library](published-scenarios.md) | Preprocessed kilocalorie networks and legacy commodity factors. | Reproducing the published scenario pathway. Its kcal inputs are already converted; do not apply FoodNutritionDB factors again. |
| [Mean-network benchmark](legacy-flood-benchmarks.md) | Illustrative production losses and export restrictions on the fixed 2018–2021 mean network. | Comparing model allocation rules, not reconstructing a historical event. |

The annual workbook runner supports wheat, maize, and milled rice. The exporter also produces a soybean network; that does not imply support for soybean in the annual workbook runner. Neither annual mode simulates recipes, mills, bakeries, substitution among crops, prices, or household diets.

## Environment

Use the project Python 3.12 dependencies in [`requirements-annual.txt`](../requirements-annual.txt) and R with `dplyr`. From the repository root:

```bash
python3 -m venv .venv
. .venv/bin/activate
python3 -m pip install -r requirements-annual.txt
Rscript -e 'stopifnot(requireNamespace("dplyr", quietly = TRUE))'
```

Keep the virtual environment active for the exporter and R runner so their subprocesses use the same Python environment. Record the R runtime and package versions with the analysis; the annual run manifest records the versions used.

## 1. Freeze the raw inputs

Archive the exact FAOSTAT production and bilateral trade snapshots, USDA PSD stocks snapshot, and crosswalk tables. Record their release/access dates and checksums. The byte-level hashes identify the versions; filenames alone do not. The raw trade export must retain item codes: the exporter combines converted products into crop-level edges, so bread cannot be recovered from the saved wheat total.

| Input | Required meaning |
|---|---|
| FAOSTAT production CSV | Crop production by item code, producing country, and calendar year. For the annual path, wheat and maize production are primary grain; paddy rice is converted to the package's milled-rice basis. |
| FAOSTAT bilateral trade CSV | Positive `Export Quantity` observations by product item, exporting country, importing country, and calendar year. Records with different units must be normalized before applying the commodity conversion. Value-of-trade rows are not metric tons. |
| USDA PSD CSV | Beginning stocks. The exporter converts PSD thousand metric tons to metric tons. PSD milled rice is already milled. The existing package joins the PSD market-year number to the same FAOSTAT calendar-year number; report that convention. |
| FSC and source country tables | Country membership and the specific code crosswalk. Use explicit file paths. Keep these tables with the input snapshot even when they have the same names as earlier releases. |
| Factor table and review registry | The factor table gives effective model multipliers. The review registry records each item's basis, evidence, and review status. A raw item code identifies the source commodity, not a food composition sample. |

Do not commit restricted raw data or a collaborator's workbook. Keep input ownership and source documentation in the approved project archive. The command line and manifests are not substitutes for preserving the bytes needed to reproduce a run.

## 2. Review the conversion direction and basis

Use the [FoodNutritionDB grain-equivalent registry](https://mjpuma.github.io/FoodNutritionDB/grain-equivalents.html) ([machine-readable JSON](https://github.com/mjpuma/FoodNutritionDB/blob/main/docs/reference/grain_equivalents.json)) to locate and review source-backed mass extraction or conversion factors. Registry records can inform a new FSC review, but FSC only accepts factors covered by the approved, scoped review provided with the input package.

Use an explicit mass ledger:

> target-basis metric tons = source-product metric tons × (target-basis metric tons per source-product metric ton)

An extraction yield has the opposite direction if it states product per primary crop. At a milling yield of 0.79 metric tons of flour per metric ton of wheat, 100 metric tons of flour represent about 126.6 metric tons of gross wheat equivalent, not 79 metric tons. Paddy to milled rice goes in the forward direction; applying that factor again to already-milled rice is an error.

For each reviewed item, record the source product, target basis, units and direction, effective factor, primary evidence, assumptions, and scope of applicability. Distinguish:

- **Vetted:** The evidence and scope support the stated factor for this input release.
- **Blocked:** The evidence is ambiguous, unresolved, or not appropriate for this release. A positive observation needing this conversion stops a verified build.
- **Excluded:** The item is deliberately outside the specified network basis. Record why; this is not a zero nutrient content or a zero observed quantity.

Start with [`ancillary/conversion_review.pending.csv`](../ancillary/conversion_review.pending.csv). This is an inventory of **open reviews**, not a production-approved factor release. Make a separate reviewed copy; preserve one row for every factor-table item.

| Review CSV column | Meaning |
|---|---|
| `crop`, `cropid` | FSC crop key and exact FAOSTAT item code. Use `rice` or `rice_milled` for the rice group. |
| `status` | `vetted`, `blocked`, or `excluded`, as defined above. |
| `product_form`, `target_basis` | Unambiguous source commodity form and output mass basis, for example paddy rice to milled rice. |
| `source`, `reason` | Citable evidence or a stable archived source reference, plus scope and rationale for the decision. Required for all rows. |
| `operation`, `source_rate` | For a vetted row: `identity` with rate 1, `multiply` by a positive rate, or `divide` by a positive rate. An excluded row uses `exclude` and leaves the rate blank. A blocked row may leave both fields blank. |
| `tonne_factor` | For a vetted row, the effective target-metric tons-per-source-metric ton multiplier; it must match the actual exporter and factor table. An excluded row uses zero or blank; a blocked row leaves this blank or records the existing unapproved factor. |
| `reviewed_by`, `reviewed_on` | Review attribution and ISO date (`YYYY-MM-DD`); required for vetted or excluded rows. Use a project-approved attribution label. |

A required primary production input cannot be excluded. The validator recomputes the multiplier from the declared operation and rate, with tolerance only for documented coefficient rounding. In reviewed builds the supplied factor table is the source of multipliers for both production and trade. The same reviewed paddy-to-milled factor applies to paddy in both streams; already-milled rice and PSD milled stocks do not receive it. Legacy builds keep the historical constants. Reviewed packages must list every FSC item, including blocked and explicitly excluded items. Omitting an item from both input tables is not an exclusion. The program checks the review's consistency, not the scientific adequacy of its evidence.

The legacy FSC lookup multiplies bread metric tons by 0.90. The [bread-factor audit](https://github.com/mjpuma/FoodNutritionDB/blob/e8f280ff2a63d6f6fe4653d181010e41c5c3bd47/docs/benchmarks/wheat-extraction/bread-factor-audit.md) found an older 0.9085 bread-per-wheat yield used by the virtual-water code **as a divisor**. A mass-direction mix-up is plausible, not proven. Do not approve either the old multiplier or its proposed replacement by inference alone. Review the exact FAOSTAT product coverage, process basis, and treatment of co-products before using an approved value. Do not omit bread from a wheat network just to get a build to pass; document and justify any change in scope.

FoodNutritionDB provides **food composition** evidence and source identifiers. It is not a substitute for primary-crop mass extraction, co-product allocation, or origin tracing. For example, the bread food-form record gives kcal per unit of bread; it does not identify wheat input per unit of bread. For optional output reporting, pin the exact FoodNutritionDB reference and keep the reported calorie equivalent separate from simulated domestic use. For a new kcal-input experiment, use a consistent mass or energy basis across production, trade, stocks and shock, preserve each product identity up to conversion, and review solver tolerances in the chosen unit. The [single-crop wheat pilot](https://github.com/mjpuma/FoodNutritionDB/blob/692edd8b22c38f5e819c949e3637a179b3f1e634/docs/benchmarks/wheat-extraction/README.md) tested equivalence under a constant unit conversion only. It did not establish a processed-food or cross-crop model.

## 3. Build an annual package

Run from the repository root in a pinned checkout. Use new destinations and explicitly pass every source file, including the local country crosswalk.

```bash
python3 main/export_inputs.py \
  --production /data/pinned/production.csv \
  --trade /data/pinned/bilateral-trade.csv \
  --psd /data/pinned/psd.csv \
  --country-table /data/pinned/country_conversion_table.csv \
  --fsc-countries ancillary/country_list195_2012to2016.csv \
  --factors /data/reviewed/mass_equivalent_factors.csv \
  --conversion-review /data/reviewed/conversion_review.csv \
  --out /work/fsc/annual-network-v1 \
  --zip /work/fsc/annual-network-v1.zip
```

The paths above are placeholders, not bundled or approved input files. Do not fill in a `vetted` label to bypass a failed build. If an item has no acceptable evidence, keep that row blocked and resolve it before relying on the affected model run. Older builds without a review are legacy. Existing tracked network files are not promoted to verified by adding a manifest after the fact.

Use a new or empty `--out` directory; the `--zip` path must be new and outside it. A verified export requires FAOSTAT production and bilateral export coverage, plus at least one reported beginning-stock observation, for all four exporter crops and every requested year. Use `--year-start` and `--year-end` for a narrower available period, and check the baseline options when using a mean-network comparison. Beginning-stock reports may still be missing and flagged. A verified run separately enforces its explicit stock-data policy. Disclose any coverage limitation.

Keep `inputs_manifest.json` at the package root beside `annual_networks_2002_2024/`. The directory name is stable even for narrower period selections, but each CSV filename suffix uses the actual requested years. The verified runner reads these from the manifest's `scope`; it does not infer the period from the directory name. Schema version 1 records `status`, `units`, source basenames and SHA-256 digests, review rows and hash, effective conversions, observed item counts, and a relative-path-to-SHA-256 map for the annual CSVs and the balance check report. The verified runner compares files against that map. Editing a required CSV or mixing files from incompatible packages fails the check. Hash validation identifies bytes; it is not an independent scientific approval or a signature.

### Annual network tables

For each crop, the exporter writes separate production, reserves, and bilateral trade CSVs. Legacy headers ending in `_mt` mean individual **metric tons (t)**. For presentation only, **MMT** means million metric tons (1 MMT = 1,000,000 t). Neither an `_mt` header nor the schema-v1 JSON token `metric_tonnes` rescales a value.

| Series | Model reads | Interpretation |
|---|---|---|
| Production | `production_mt` by `year`, `iso3` | Production on the modeled crop basis. Zero production and a missing record are different states. |
| Beginning stocks | `beginning_stocks_mt` by `year`, `iso3` | The workbook runner uses reported stocks. In verified mode missing reports stop the run by default; an explicit zero policy is available. Imputed stocks are never used by this runner. |
| Bilateral trade | `trade_mt_net` by `year`, `exporter_iso3`, `importer_iso3` | Annual primary-equivalent or milled-equivalent trade after the configured hub netting. `trade_mt_reported` is the pre-netting diagnostic; it is not a second flow to add. |

Hub netting in this exporter removes a share of exports at selected hubs; it does **not** trace the removed flow back to an upstream producing country. Publish which trade basis and netting settings were used.

### Check baseline balances before running

FSC calculates implied baseline domestic use for each country as **production + imports − exports**, on the model's selected commodity basis and using `trade_mt_net`. This residual is not a direct measure of consumption and does not include a beginning-stock draw. A residual below −1 metric ton blocks the reviewed export: `BASELINE_DEFICITS.csv` lists the affected crop, year, country, production, and reported and net trade totals. A failed build writes no verified manifest or archive. The annual runner separately checks every requested baseline before starting any scenario.

To audit an existing export without rebuilding or modifying it:

```bash
python3 main/audit_baseline.py \
  outputs/export_for_partners/annual_networks_2002_2024 \
  /work/fsc/archived-baseline-deficits.csv
```

The command exits with status 1 if it finds deficits. It checks wheat, maize and milled rice by default; pass `--crops wheat maize rice_milled soybean` for all four. Pass the declared year range for a shortened package. A deficit is a reason to check the underlying item flows, production coverage, country matching, conversion basis and re-exports. A deficit appearing only after netting warrants examination of which incoming routes the netting removed. The audit does not clamp residuals or rescale flows. A gross extraction factor for a milling co-product (such as wheat germ) is not a grain allocation rule: combining gross equivalents for flour and germ can count the same input grain twice.

## 4. Author the shock workbook before running

The Excel workbook has a sheet named `shocks`. One row is a single crop, ISO3 country, and network year. Keep the original shock calculation and its sources with the workbook.

| Field | Required meaning |
|---|---|
| `crop` | Exact annual key: `wheat`, `maize`, or `rice_milled`. |
| `iso3` | Country ISO3 key in that crop-year network, not a country name or FAO code. |
| `year` | Integer network year, supported by the package. |
| `shock_y0_t` | Nonnegative same-year production loss, already on the crop's modeled metric ton basis. |
| `shock_y1_t` | Nonnegative carryover loss applied in this row's year, on the same basis. |
| `shock_total_t` | Sum of the two loss components. The runner applies this field once. It must not exceed baseline production. |
| `production_mt` | The selected annual network's baseline production, metric tons. It is a cross-check, not a user override. |
| `capped_at_production` | Boolean flag (`true/false`, `yes/no`, or `1/0`). If true, submitted loss must match submitted production within 0.2 t. Keep the uncapped estimate and procedure outside the solver workbook. |
| `unit` | Required in verified mode. Prefer `metric_tons`; older workbooks with `metric_tonnes` remain valid. Both labels mean the same unit, with no rescaling. |
| `product_form` | Required in verified mode: `wheat_grain` for wheat, `maize_grain` for maize, `milled_rice` for `rice_milled`. |

Use literal values on the `shocks` sheet, not Excel formulas or error cells. Duplicate crop/year/ISO3 rows are not allowed. The components must reconcile to the total within 0.2 t, and declared production must match network production within 1 t. The total loss must not exceed either baseline (apart from the solver's floating-point epsilon).

Use milled-rice metric tons for rice losses; if the source is paddy, record the conversion and convert once before loading the workbook. Do not put a wheat-equivalent bakery or flour disruption in a production-shock row by default: converting the units does not identify the point in the supply chain that failed.

## 5. Run and archive the result

Use an explicit input path and an output path that does not yet exist. If omitted, the output path is unique under `outputs/flood_shocks/`. Verified mode requires a nonblank self-reported operator (`FSC_RUN_BY`). Use a real, project-approved person or team label; the program records it but does not authenticate identity. Legacy mode records `unknown` if no label is supplied.

```bash
FSC_FLOOD_TABLE=/data/scenarios/shock-v1.xlsx \
FSC_NETWORK_DIR=/work/fsc/annual-network-v1/annual_networks_2002_2024 \
FSC_OUTPUT_DIR=/work/fsc/runs/shock-v1 \
FSC_RUN_BY="project analysis team" \
Rscript main/run_flood_shocks.R
```

The default input mode is `verified`. `FSC_MISSING_STOCKS=error` is the default in this mode. If the study explicitly treats absent stock reports as no usable stock, set `FSC_MISSING_STOCKS=zero`; the run records the policy and missing-stock counts. This is a scenario assumption, not evidence that the country's true stock was zero. Verified mode also stops for materially negative baseline domestic use (below −1 t). For an explicit reproduction using legacy inputs, set `FSC_INPUT_MODE=legacy` in the same command and keep those outputs separate; legacy defaults missing stocks to zero. Do not present such a run as a verified conversion analysis. The workbook filename and hashes belong in the manifest; a run must not inherit the name of an earlier draft.

The runner applies all supplied losses for each crop-year together. It compares stock-then-split and modified PTA at reserve availability 0 and 1; reserves, if used, are reported beginning stocks only. Each crop-year is independent: modeled reserve draws do not carry over to the next year. There is no new ban, price step, or imputed stock scenario. Those assumptions are part of the run definition, not universal FSC defaults.

Keep `run_manifest.json`, the input manifest, summaries, country and bilateral outputs, and the exact accessible input snapshots together. The run manifest is written last: a folder without it is not a completed archive. It records the workbook basename and hash, package and network hashes, solver code identity, scenario keys and settings, software versions, completion time, diagnostics and output hashes. Check convergence and the recorded accounting diagnostics before any inference; an input can pass structural/provenance checks and still yield a nonconverged scenario. In verified mode a failed primary-run convergence or physical-accounting check stops output publication. The aggregate mass-gap bound allows up to the 1-metric ton stopping tolerance per node (plus a small floating-point allowance); that is a numerical check, not independent validation of input quality. The Markdown report keeps crop-years and reserve/rule scenarios separate. It omits estimates for capped-iteration modified PTA cases; raw sensitivity diagnostics are retained and flagged in CSV. Do not use those diagnostics as results or rankings.

### Publication checklist

1. Cite the FSC code revision and preserve the input and run manifests with the analysis archive or release.
2. Identify the raw data releases, crop/commodity forms, exact conversion profile and direction, country crosswalk, and workbook version. Attach the review itself where permitted.
3. Identify the reserve assumption, allocation rule, baseline year selection, units, convergence and any discrepancies. Keep scenario and sensitivity outputs separate.
4. Preserve the analysis command, configuration, and postprocessing version. If a result is reported in kcal, distinguish whether the solver ran in kcal or the value was converted afterward.
5. If any data cannot be redistributed, record the archive custodian and acquisition procedure; never substitute a newer snapshot silently.

### Check the software before a release

From the same activated Python environment used to run FSC:

```bash
python3 -m unittest discover -s tests -p 'test_*.py' -v
for script in tests/test_*.R; do Rscript "$script" || exit; done
```

The integration tests build and run a synthetic annual package, then check rejection of blocked conversions, duplicate workbook rows, overwritten output directories, and changed network files. Synthetic approval records serve as test fixtures only. The R tests cover the legacy numerical routines and scientific safety checks. These checks are necessary but do not replace review of real data, definitions, and coefficients.
