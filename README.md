<p align="center">
  <img src="clean_vector_logo_on_white_background_a_circular.png" width="320" alt="Food Shock Cascade model logo">
</p>

# Food Shock Cascade Model

A harvest failure in one country can reduce food supply elsewhere. The Food Shock Cascade model (FSC) tests how much of a loss is absorbed by stocks, how much remains at home, and how much passes to trading partners. It runs one crop at a time. Its estimates of domestic use are not estimates of dietary intake.

## Start here

<a name="scenario-design-guide"></a>
<a name="examples-from-the-literature"></a>
<a name="research-extension-nutrient-shocks"></a>

- **Design a study:** Use the [Scenario Design Guide](docs/scenario-design.md) to choose a method for an export restriction, harvest shock, or linked multi-year scenario. It distinguishes what runs now from research extensions, including [nutrient shocks](docs/scenario-design.md#research-extension-nutrient-shocks).
- **Run a new annual scenario:** Follow [Annual Inputs and Provenance](docs/annual-inputs-and-provenance.md) to build a reviewed network, format the workbook and keep the run records together. The annual runner uses the network for each crop-year independently and supports wheat, maize and milled rice.
- **Reproduce earlier work:** Use the [Published and Legacy Scenarios](docs/published-scenarios.md) for the kilocalorie runs, the [2015 export-ban model](erl2015/README.md) for the Python replication, or the [Legacy Flood Benchmarks](docs/legacy-flood-benchmarks.md) for illustrative runs on a fixed 2018–2021 network.

## Quick start

<a name="new-annual-work-verified-input-package-required"></a>
<a name="annual-workbook-runs"></a>

**New analysis:** The verified annual workflow requires a rebuilt input package using reviewed factors, plus an explicit shock workbook. The tracked partner package is for legacy reproduction, not a verified input release. See the [build instructions](docs/annual-inputs-and-provenance.md#3-build-an-annual-package) and the [annual run command](docs/annual-inputs-and-provenance.md#5-run-and-archive-the-result).

<a name="reproduce-previous-work"></a>
<a name="how-to-run-a-published-scenario"></a>
<a name="scenario-library"></a>
<a name="dynamic-scenarios"></a>
<a name="static-scenarios"></a>
<a name="outputs-of-a-published-run"></a>

**Try a bundled example:** From the repository root, the following runs published proportional trade allocation (PTA), scenario 1, with half of beginning stocks usable. Use a separate checkout if you want to keep existing outputs; the published scripts write to fixed paths.

```bash
Rscript main/Requirements.R
Rscript main/main.R 0 1 0.5
```

See the [scenario numbers and output files](docs/published-scenarios.md#scenario-library). These archived inputs are already in kcal; do not convert them again.

## Reference

<a name="lineage"></a>
<a name="what-a-run-is"></a>
<a name="shocks-and-parameters"></a>
<a name="three-modes"></a>
<a name="scripts"></a>
<a name="runtime"></a>
<a name="input-files"></a>
<a name="ancillary-lists"></a>
<a name="raw-data-for-a-new-build"></a>
<a name="shock-files"></a>
<a name="processed-files"></a>
<a name="network-package"></a>
<a name="flood-scenarios"></a>
<a name="data-that-stays-local"></a>
<a name="what-was-run-and-what-was-not"></a>
<a name="benchmark-and-figures"></a>
<a name="which-allocation-rule-for-a-flood-run"></a>
<a name="checks-on-the-flood-package"></a>
<a name="foodnutritiondb-energy-reporting"></a>

- [Model reference](docs/model-reference.md): lineage, equations, allocation rules and code map.
- [Published scenario inputs](docs/published-scenarios.md#input-files): country and commodity lists, raw sources and bundled shock files.
- [Legacy flood benchmarks](docs/legacy-flood-benchmarks.md): placeholder scenarios, figures and limitations of the old network package.
- [Nutrient reporting](docs/nutrient-reporting.md): when to use FoodNutritionDB, which factors belong in input preparation, and which are only for reporting.
- [Release checks](docs/annual-inputs-and-provenance.md#check-the-software-before-a-release): tests, convergence and provenance requirements.

## How to cite

Record the FSC code revision and cite the paper for the method used: [Puma et al. (2015)](https://doi.org/10.1088/1748-9326/10/2/024007) for the export-ban accounting; [Marchand et al. (2016)](https://doi.org/10.1088/1748-9326/11/9/095009) and [Heslin et al. (2020)](https://doi.org/10.3389/fsufs.2020.00026) for the reserve and cascade models. See [CITATION.cff](CITATION.cff) and the [publication checklist](docs/annual-inputs-and-provenance.md#publication-checklist).
