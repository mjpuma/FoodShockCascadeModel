# FSC model reference

[Repository home](../README.md) · [Scenario design guide](scenario-design.md)

The equations and allocation rules explain what FSC does after a shock. Use the [annual input guide](annual-inputs-and-provenance.md) for input preparation and checks.

[Lineage](#lineage) · [Baseline and units](#what-a-run-is) · [Shocks and assumptions](#shocks-and-parameters) · [Allocation rules](#three-modes) · [Code map](#scripts)

## Lineage

The repository includes distinct model generations. Use the same entry point and data basis when reproducing a result.

| Step | Paper | What it added | Where it lives |
|---|---|---|---|
| 1. Export-ban accounting | Puma et al. 2015, ERL, doi:10.1088/1748-9326/10/2/024007 | Annual bilateral wheat and rice networks, network metrics, and continental export bans. Losses are counted with no reallocation (static) or with the remaining world exports handed to importers in descending GDP order (dynamic). No stocks and no iteration. | `erl2015/`, Python, FAOSTAT through 2024 |
| 2. Reserves and proportional cascade | Marchand et al. 2016, ERL, doi:10.1088/1748-9326/11/9/095009 | Production shocks, stock draws, and an iterated proportional trade update along existing links | https://github.com/pmarchand1/cereals-network-shocks |
| 2b. Cascade scenarios in MATLAB | Precursor runs for Heslin et al. 2020 (Dust Bowl); unpublished Laki, volcanic and generic shocks | The Marchand et al. cascade run on cereal networks for multi-year historical and hypothetical shocks, with network statistics before and after | `cascade2016/`, MATLAB 2016–2018, kept as a record |
| 3. Food Shock Cascade, PTA and RTA | Heslin et al. 2020, Front. Sustain. Food Syst., doi:10.3389/fsufs.2020.00026 | Published PTA and RTA rules, alpha for usable stocks, kilocalorie scenario library | `main/main.R` modes 0 and 1 |
| 4. Stock-then-split | This repository, flood work | Remaining shortage split between exports and domestic use after stocks are drawn | `main/main.R` mode 2 |

The original MATLAB behind step 1 is kept unchanged in [`erl2015/original/`](../erl2015/original/), and the MATLAB for step 2b in [`cascade2016/`](../cascade2016/). Neither is maintained; they are a record of the computations.

The 2015 module shares no code with the R cascade and does not change PTA, RTA, or stock-then-split. Its rules, data, and differences from the 2015 paper are in [`erl2015/README.md`](../erl2015/README.md).

## What a run is

Each country is one node. The time step is one year. Iterations within a year resolve the modeled cascade; they do not represent days or months. A run starts from a baseline network:

- `P`: production
- `R`: beginning stocks that the scenario is allowed to use
- `E`: bilateral exports. `E_ij` is the flow from country `i` to country `j`. The diagonal is zero.
- `C`: domestic use

Baseline use, before any stock change, is

```
C_i = P_i + imports_i - exports_i
```

Imports are the column sum of `E`. Exports are the row sum.

Supply during the cascade is

```
S_i = P_i + imports_i - exports_i - dR_i
```

`dR_i` is the stock change. A positive `dR` is grain held back, so it reduces supply. A reserve draw makes `dR` smaller and raises supply. Shortage is booked use minus supply:

```
shortage_i = C_i - S_i
```

The code stops if shortage is materially negative. That check is there so the books cannot create grain. The tolerance is `1e-8` times the local scale of use or production, which keeps the same test valid in kilocalories and in metric tons.

## Shocks and parameters

A production shock is a loss. In the scenario files a positive fraction means a decline. Inside the simulator the applied change `dP` is zero or negative, and it cannot exceed baseline production:

```
P_i <- max(P_i + dP_i, 0)
dP_i <= 0
dP_i >= -P_i
```

Alpha is the share of beginning stocks that may be drawn. It is applied once, before the loop, and it is clamped to the interval from 0 to 1:

```
R_i <- alpha * max(R_i, 0)
```

In the legacy export-ban experiments, a ban removes a fraction `f_i` of country `i`'s export row. The withdrawn grain is added to stocks and recorded as a stock build, so the exporter's own supply does not jump when exports fall. Partners lose the imports.

```
q_i = f_i * (sum of row i)
E_ij <- (1 - f_i) * E_ij
R_i <- R_i + q_i
dR_i <- dR_i + q_i
```

The affected exporter remains restricted in the benchmark trade rule. These are assumptions of that experiment, not a claim that exporters actually put all retained grain into stocks. The verified annual workbook runner does not impose a new ban.

The published PTA and RTA paths then apply the following steps. Stock-then-split uses a different rule, described below.

1. Draw reserves, up to the shortage and up to usable stocks.

```
draw_i = min(max(shortage_i, 0), R_i)
dR_i <- dR_i - draw_i
R_i <- R_i - draw_i
```

2. Cut domestic use by a small share of the remaining shortage. The share is `gamma = 0.01`. The cut cannot drive use below zero.

```
cut_i = min(gamma * max(shortage_i, 0), max(C_i, 0))
```

3. Reallocate trade. The rule depends on the mode below.

The loop stops when the trade matrix stops changing, or after 50 iterations. Because each pass takes only `cfrac` of a shortage out of domestic use, that rule can stop while much of the shortage is still unresolved. `sim_cascade_PTA(..., shortage_tol = 1)` instead runs until no country's shortage is at or above 1 unit. The published default (`shortage_tol = NULL`) is unchanged, and the annual flood runner uses the 1 t rule with up to 5000 passes. At the end, use is set to supply, and exports are cut if supply would otherwise be negative:

```
C_i = max(S_i, 0)
```

World trade cancels. The change in world use equals the production change minus the net stock build, aside from any country whose supply was clipped at zero.

With `gamma = 0.01`, the published comparison often shifts much of a production loss into trade. The result depends on the network and available stocks. That is the published FSC behavior. It is a different question from "what share of a harvest loss stays in the country that lost the crop?"

## Three modes

`main/main.R` selects the mode with its first argument. PTA is the published default. RTA is the published alternative. Stock-then-split is a third option added for the flood work.

| Argument | Mode | What trade does |
|---|---|---|
| 0 | Proportional trade allocation (PTA) | A country with unmet need cuts its own exports and raises imports along links that already exist. No new link is opened. |
| 1 | Reserves-based trade allocation (RTA) | Exports are cut in proportion to need. Exporters may then offer 20 percent of remaining usable reserves along existing links. |
| 2 | Stock-then-split | Usable stocks are drawn first. A remaining shortage is split between an export cut and a domestic-use cut in proportion to exports and domestic use. Export cuts pass along existing links only. No shipment is raised and no new link is opened. |

PTA. Let `F` be the set of frozen exporters. Country `j` can cover its need from its own exports plus imports from exporters that are not frozen:

```
T_j = exports_j + imports_j from countries not in F
pi_j = min(1, need_j / T_j)
E_ij <- max(0, (1 + 1_{i not in F} * pi_j - pi_i) * E_ij)
```

In the published code, a country is frozen when its usable reserves are zero, and also when a ban has been applied to it. At `alpha = 0` every country has zero usable reserves, so PTA freezes the whole network. Partners of a banned exporter cannot be resupplied by anyone else.

`sim_cascade_PTA` has an extra argument, `freeze_empty_reserves`, default `TRUE`. Set it to `FALSE` to leave stocks unused and still let other exporters shift volume along existing links. Only an explicit ban stays frozen. The flood figures use both settings. The published `main.R` path does not. It always freezes empty reserves.

RTA. After the export cut, an exporter offers

```
offer_i = 0.20 * R_i
```

A banned exporter's offer is set to zero. With `alpha = 0` there is nothing to offer, so RTA leaves the loss on the importers. That is why an RTA run with no stocks looks like PTA with the network frozen.

Stock-then-split (`sim_cascade_split`). After the reserve draw, country `i` with a remaining shortage `s_i` at or above the tolerance cuts

```
export cut_i = s_i * X_i / (X_i + U_i)
use cut_i    = s_i * U_i / (X_i + U_i)
```

where `X_i` is its current exports and `U_i` its current domestic use. The export cut is taken pro rata from its existing export links, so its importers now carry a shortage of their own. The loop repeats until every shortage is below the tolerance. The default tolerance is 1, meaning 1 metric ton in the metric-ton flood runs. `main.R` mode 2 works on the kilocalorie scenario library, so it sets the tolerance to one billionth of the largest baseline use instead. Unlike PTA and RTA, this mode does not end by resetting use to supply. For new annual runs, the input checks reject a materially negative baseline domestic use before solving.

Adding mode 2 does not change the PTA or RTA equations, their defaults, or the published outputs. See the [benchmark guide](legacy-flood-benchmarks.md#which-allocation-rule-for-a-flood-run) for the experimental settings.

## Scripts

| Script | Role |
|---|---|
| `main/main.R` | Dynamic FSC. Argument 1 is PTA (0), RTA (1), or stock-then-split (2). Argument 2 is the scenario. Argument 3 is alpha. Writes `outputs/`. |
| `main/main_static.R` | Production shock only. One argument, the scenario number. Writes `outputs/`. |
| `main/ProcessInputs.R` | Builds `E0`, `P0`, `R0` from FAOSTAT and PSD. |
| `main/FSC_sim_funcs.R` | `sim_cascade_PTA`, `sim_cascade_RTA`, and `sim_cascade_split`. |
| `main/FSC_component_funcs.R` | Supply, shortage, reserve draw, trade update, export bans. |
| `main/fetch_faostat_bulk.py` | Downloads FAOSTAT production and trade through at least 2024. |
| `main/export_inputs.py` | Builds the annual metric-ton package from item-level inputs and writes its provenance manifest. |
| `main/run_flood_benchmarks.R` | Export-ban and placeholder-flood grid. Writes `outputs/flood_benchmarks/`. |
| `main/run_allocation_comparison.R` | Same baseline under modified PTA, published PTA, and RTA. |
| `main/run_flood_shocks.R` | Runs a shock workbook on each year's network and writes a separate run manifest. Stock-then-split and modified PTA. |
| `main/plot_flood_report.py` | Maps, stock-to-use, trade networks, and the flood report. |
| `main/export_figure_cases.R` | Country and edge results for the figures. |
| `main/plot_report_figures.py` | Maps and charts, and `outputs/flood_benchmarks/REPORT.md`. |
| `R/rice_price_step.R` | Uncalibrated rice price index. Not used in the figures. |


Building the annual inputs requires much more disk space and time than one cascade.
The FAOSTAT bilateral matrix expands to several gigabytes. Pin and archive the
input releases instead of downloading them again for each run.
