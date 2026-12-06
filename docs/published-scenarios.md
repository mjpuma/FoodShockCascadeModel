# Published and legacy FSC scenarios

[Repository home](../README.md) · [Scenario design guide](scenario-design.md)

Reproduce the bundled kilocalorie runs or inspect their inputs and outputs. For new work on year-specific networks, use the [annual input guide](annual-inputs-and-provenance.md). Run commands from the repository root.

[Run an example](#how-to-run-a-published-scenario) · [Inputs](#input-files) · [Scenario numbers](#scenario-library) · [Outputs](#outputs-of-a-published-run)

## How to run a published scenario

This is the archival scenario pathway, not the verified annual input workflow. The bundled processed scenarios are already in kcal; do not apply FoodNutritionDB factors to them again.

Install the R packages once:

```
Rscript main/Requirements.R
```

The dynamic model takes three arguments: mode (0, 1, or 2), scenario number, alpha.

```
Rscript main/main.R 0 1 0.5
```

That line is PTA, scenario 1 (the one-year wheat shock), and half of beginning stocks available.

```
Rscript main/main.R 1 4 1
```

That line is RTA, scenario 4 (four-year US wheat shock), and all beginning stocks available.

```
Rscript main/main.R 2 1 0
```

That line is stock-then-split, scenario 1, and no beginning stocks available.

The static model applies the specified production loss and any export restrictions configured for that scenario. It does not reallocate trade. It takes the scenario number:

```
Rscript main/main_static.R 1
```

`main.R` and `main_static.R` write fixed file names under `outputs/`. Running them replaces the saved scenario outputs. Use a separate checkout to reproduce an archived case without replacing outputs you want to keep. For an illustrative metric-ton comparison, see the [legacy flood benchmarks](legacy-flood-benchmarks.md).

Processed kilocalorie networks for the scenario library already live in `inputs_processed/`. You can skip input preparation for scenarios 1 to 4 and the static scenarios listed below.

To rebuild a processed network, set the crop, years and units on the command line. Use a new prefix to keep the existing named network:

```
Rscript main/ProcessInputs.R --crop wheat --years 2015:2017 --unit kcal --prefix Wheat_rebuild_check
```

`unit` is `kcal` or `tonnes`. The scenario library was built in kilocalories. Soybean has no kilocalorie factor in the ancillary tables, so a soybean kilocalorie build stops on purpose.

## Input files

### Ancillary lists

| File | Contents |
|---|---|
| `ancillary/country_list195_2012to2016.csv` | The 195 countries: FAO code, ISO3, name |
| `ancillary/cropcommodity_tradelist.csv` | Legacy trade commodities and composition values (kcal per metric ton) |
| `ancillary/cropcommodity_prodlist.csv` | Legacy production commodity composition values |
| `ancillary/cropcommodity_reserveslist.csv` | Legacy reserve commodity composition values |
| `ancillary/mass_equivalent_factors.csv` | Legacy mass-equivalent multipliers, not a reviewed conversion registry; see the [annual guide](annual-inputs-and-provenance.md) |

China mainland is FAO 41, ISO3 CHN. Taiwan is FAO 214, ISO3 TWN. They are not combined. Angola is not on the 195-country list.

### Raw data for a new build

Production and trade are FAOSTAT bulk files. Stocks are USDA PSD. Current bulk addresses:

```
https://bulks-faostat.fao.org/production/Production_Crops_Livestock_E_All_Data_(Normalized).zip
https://bulks-faostat.fao.org/production/Trade_DetailedTradeMatrix_E_All_Data_(Normalized).zip
https://apps.fas.usda.gov/psdonline/downloads/psd_alldata_csv.zip
```

The trade zip is served from the production folder on that host. The older `fenixservices.fao.org` links in earlier notes no longer answer.

```
python3 main/fetch_faostat_bulk.py --min-year 2024
```

That script streams the zip to disk, checks that the newest year is at least 2024, and replaces the local production CSV. The trade CSV is large (several gigabytes). The script writes it to the FoodTradeNetwork path used by the exporter. It does not modify any other repository.

### Shock files

A shock file is a table of fractional production declines by country and year. Positive means a decline. Examples:

- `inputs/Scenario1_COVID_WheatDeclineFraction_1Year_195countries.csv`
- `inputs/Scenario4_USDustBowl_WheatDeclineFraction_4Years_195countries.csv`
- `inputs/placeholder_flood_shocks.csv` for the flood comparison

### Processed files

`ProcessInputs.R` writes `inputs_processed/`: an export matrix `E0`, production `P0`, and reserves `R0`, plus the shock file copied forward. The published scenarios are in kilocalories on a 2015 to 2017 mean network.

## Scenario library

Scenarios 1 to 4 are the dynamic runs in `main.R`. The static script uses the same production-shock files for scenarios 1 to 3, can also apply configured bans, and includes separate wheat, maize and rice cases from 11 upward. Baselines for this library are 2015 to 2017 means, in kilocalories. Production fractions below are declines.

### Dynamic scenarios

**1. Wheat, one year.** COVID-19 and locust disruption, 2020. Kenya 0.4916, Saudi Arabia 0.4483, Yemen 0.2335, Ukraine 0.205, Kazakhstan 0.1818, Iran 0.1024, Pakistan 0.0976, Ethiopia 0.0874, Russia 0.0768.

**2. Maize, one year.** Same class of shock. Saudi Arabia 0.5281, Somalia 0.4844, Iran 0.2975, Yemen 0.2518, Kenya 0.1521, Brazil 0.1328, Ethiopia 0.1301, Argentina 0.119, Ukraine 0.0878, Pakistan 0.0717.

**3. Rice, one year.** Kenya 0.3425, Pakistan 0.197, Iran 0.1883, Thailand 0.021, India 0.0192, Viet Nam 0.0012.

**4. U.S. wheat, four years.** Dust Bowl analogue. U.S. decline fractions are 0.33, 0.36, 0.24 and 0.24. The dynamic runner carries stock changes between years; each step starts from the same underlying production and trade baseline rather than a new calendar-year network.

### Static scenarios

Scenarios 1 to 3 use the production shocks above without trade reallocation; the static script also applies configured bans.

Scenarios 11 to 16 are wheat on the 2015 to 2017 network. Scenarios 21 to 26 are maize. Scenarios 31 to 34 are rice. Input names:

| Number | Run name | Shock or restriction file |
|---|---|---|
| 11 | Wheat_breadbasket_Year2008 | `Scenario_Wheat_DeclineFraction_breadbasket_Year2008_195countries.csv` |
| 12 | Wheat_locust_Year2020 | `Scenario_Wheat_DeclineFraction_locust_Year2020_195countries.csv` |
| 13 | Wheat_locust_Year2020_breadbasket_Year2008 | `Scenario_Wheat_DeclineFraction_locust_Year2020_breadbasket_year2008_195countries.csv` |
| 14 | Wheat_ExportRestrictionFraction_Year2008 | `Scenario_Wheat_ExportRestrictionFraction_Year2008_195countries.csv` |
| 15 | Wheat_ExportRestrictionFraction_Year2008with_RUS_25 | `Scenario_Wheat_ExportRestrictionFraction_Year2008_with_RUS_25%_195countries.csv` |
| 16 | Wheat_ExportRestrictionFraction_Year2008with_RUS_50 | `Scenario_Wheat_ExportRestrictionFraction_Year2008_with_RUS_50%_195countries.csv` |
| 21 | Maize_breadbasket_Year2008 | `Scenario_Maize_DeclineFraction_breadbasket_Year2008_195countries.csv` |
| 22 | Maize_locust_Year2020 | `Scenario_Maize_DeclineFraction_locust_Year2020_195countries.csv` |
| 23 | Maize_locust_Year2020_breadbasket_Year2008 | `Scenario_Maize_DeclineFraction_locust_Year2020_breadbasket_year2008_195countries.csv` |
| 24 | Maize_ExportRestrictionFraction_Year2008 | `Scenario_Maize_ExportRestrictionFraction_Year2008_195countries.csv` |
| 25 | Maize_ExportRestrictionFraction_Year2008with_ARG_25 | `Scenario_Maize_ExportRestrictionFraction_Year2008_with_ARG_25%_195countries.csv` |
| 26 | Maize_ExportRestrictionFraction_Year2008with_ARG_50 | `Scenario_Maize_ExportRestrictionFraction_Year2008_with_ARG_50%_195countries.csv` |
| 31 | Rice_breadbasket_Year2008 | `Scenario_Rice_DeclineFraction_breadbasket_Year2008_195countries.csv` |
| 32 | Rice_locust_Year2020 | `Scenario_Rice_DeclineFraction_locust_Year2020_195countries.csv` |
| 33 | Rice_locust_Year2020_breadbasket_Year2008 | `Scenario_Rice_DeclineFraction_locust_Year2020_breadbasket_year2008_195countries.csv` |
| 34 | Rice_ExportRestrictionFraction_Year2008 | `Scenario_Rice_ExportRestrictionFraction_Year2008_195countries.csv` |

Those CSV paths sit under `inputs/2021_C2P2_scenarios/`. Scenarios 14 to 16, 24 to 26, and 34 are export restrictions with no production decline. The others are production declines with no export restriction.

## Outputs of a published run

`main.R` writes three groups of CSV files under `outputs/`. Units follow `ProcessInputs.R`, usually kilocalories.

Bilateral exports, origin by destination, with one block of columns per year:

- `BilateralExportMatrix_TimeSeries.csv`

Country time series (`iso3`, country name, year, value):

- `Production_TimeSeries.csv`
- `Reserve_TimeSeries.csv`
- `Shortage_TimeSeries.csv`
- `ConsumptiontoC0_TimeSeries.csv` (use divided by initial use)
- `ReserveChangetoC0_TimeSeries.csv` (stock change divided by initial use)

Network summaries at the start and the end of the run:

- `Export_InitialTotalByCountry.csv`, `Export_FinalTotalByCountry.csv`
- `Import_InitialTotalByCountry.csv`, `Import_FinalTotalByCountry.csv`
- `NumberExportTradePartners_InitialTotalByCountry.csv`, `NumberExportTradePartners_FinalTotalByCountry.csv`
- `NumberImportTradePartners_InitialTotalByCountry.csv`, `NumberImportTradePartners_FinalTotalByCountry.csv`
