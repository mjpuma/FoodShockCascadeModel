# FSC scenario design guide

[Repository home](../README.md) · [Annual inputs and run instructions](annual-inputs-and-provenance.md)

Start with the question the scenario is meant to answer. **Direct exposure** is what is at risk before anyone adjusts. A **simulated impact** depends on how stocks, trade, or processing respond. Report the two separately.

## Choose a scenario

1. **Who is exposed to an export restriction?** Apply the policy to observed shipments of the covered products before aggregating trade or removing re-exports. Report metric tons at risk and the share of the importer’s baseline supply, with the denominator stated. FSC has [crop-level examples](legacy-flood-benchmarks.md#benchmark-and-figures); a grain-only versus flour-only policy needs separate item-level accounting.
2. **Where does a harvest loss spread?** Use the [annual workbook runner](annual-inputs-and-provenance.md#4-author-the-shock-workbook-before-running) for wheat, maize or milled rice. Compare reserve assumptions and distinguish the production loss from domestic-use losses at home and abroad. The annual runner does not impose a new export ban.
3. **Does the system recover between shocks?** Link the years through stocks and compare annual and cumulative losses with a baseline. The [four-year wheat example](published-scenarios.md#dynamic-scenarios) carries stocks on a fixed baseline. The annual workbook runs independent crop-years.
4. **Can wheat grain replace imported flour?** Model grain and flour separately, limiting substitution by milling capacity, yields, stocks and time. The aggregate wheat-equivalent network does not model this.
5. **Where was the grain behind a shipment grown?** Use observed sourcing where available; otherwise estimate origin shares or compare sourcing assumptions. Origin tracing is not part of the annual runner. Use it for questions such as groundwater exposure or an origin-specific rule, not just because a scenario lasts more than one year.
6. **Which nutrients are at risk?** Match each product to a composition profile before summing kcal or kg of protein. Report unmatched products. [Post-run energy reporting](nutrient-reporting.md) gives grain or milled equivalents; it cannot recover the original product mix.
7. **Who might eat less, and what would help?** Combine modeled disruption with evidence on prices, household access, diets and response options. FSC estimates domestic use, not dietary intake.

## One year or several?

- **Independent annual runs** answer whether the same shock has different effects on different years’ networks. A workbook can supply a carryover *production loss* in `shock_y1_t`, but FSC applies it in the year of that row. The annual runner does not carry over stock draws.
- **Linked years** answer whether stocks recover or losses compound. Start baseline and shock paths from the same opening stocks; carry each path’s ending stocks forward and specify how they are replenished. Track stock recovery separately from recovery in domestic use.
- **Start small.** For a linked policy pilot, compare one- and two-year restrictions over the same three-year horizon with fixed trade rules. Leave flour out of a grain-only ban. Add milling or supplier switching only if the question requires it.

## Examples from the literature

- [Puma et al. (2015)](https://doi.org/10.1088/1748-9326/10/2/024007) used hypothetical export bans to compare wheat and rice network exposure, not to distinguish grain from flour restrictions.
- [Marchand et al. (2016)](https://doi.org/10.1088/1748-9326/11/9/095009) modeled the short-run response of trade and reserves to a production shock. It predates FSC’s stock-then-split rule.
- [Heslin et al. (2020)](https://doi.org/10.3389/fsufs.2020.00026) used a four-year U.S. Dust Bowl analogue to show that repeated harvest losses can draw down reserves even when the effect on domestic use is relatively small.
- [Dalin et al. (2017)](https://doi.org/10.1038/nature21403) traced crop trade through intermediaries to attribute groundwater depletion to the **growing** country. That is distinct from counting shipments affected by an export ban.

## Research extension: nutrient shocks

**When does replacing lost calories fail to replace lost nutrients?** Prior work has modeled [wheat yield and export shocks](https://doi.org/10.3390/foods10061414) (Tanaka et al., 2021), [production shocks and micronutrient supply](https://www.sciencedirect.com/science/article/pii/S0959652626017415) (Yin et al., 2026), and [shocks through trade and processing](https://doi.org/10.1038/s43016-023-00771-4) (Laber et al., 2023).

A pilot could use [India’s 2022 grain and flour restrictions](https://www.pib.gov.in/PressReleasePage.aspx?PRID=1854353&lang=2&reg=48) to compare replacements that restore the same calories but different amounts of iron or zinc. Check the replacements against observed shipments and test sensitivity to milling capacity and documented fortification. The goal is to see whether nutrient accounting changes **which importers or replacements to prioritize**, not just the units on a map. The outcome is nutrient availability, not intake or deficiency.
