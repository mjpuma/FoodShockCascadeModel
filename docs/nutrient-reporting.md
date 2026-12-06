# FSC nutrient reporting

[Repository home](../README.md) · [Scenario design guide](scenario-design.md)

Choose the reporting basis before converting. The archived scenario library is already in kilocalories; the annual workbook runner uses metric tons. Product-level nutrient accounting is a separate [research extension](scenario-design.md#research-extension-nutrient-shocks).

## FoodNutritionDB energy reporting

Use the [FoodNutritionDB grain-equivalent registry](https://mjpuma.github.io/FoodNutritionDB/grain-equivalents.html) ([machine-readable JSON](https://github.com/mjpuma/FoodNutritionDB/blob/main/docs/reference/grain_equivalents.json)) as the reference for physical grain-equivalent conversions. A registry entry is not automatic authorization: a verified FSC input package still requires a scoped, approved conversion review and its recorded inputs. Mass extraction and kcal composition are separate.

The [FoodNutritionDB reporter](https://github.com/mjpuma/FoodNutritionDB/blob/fe397b5b00f0402e2688efc5798130115d51447d/docs/model-energy-reporting.md#foodshockcascademodel-fsc) adds illustrative kcal equivalents to a separate CSV. From this repository, with FoodNutritionDB checked out alongside it:

```sh
python ../FoodNutritionDB/scripts/report_model_energy.py fsc \
  outputs/flood_benchmarks/allocation_comparison.csv fsc_energy.csv \
  --mass-column consumption_loss_mt
```

For these outputs, the cascade ran in metric tons and rice was already milled. Reporting converts selected results afterward. A domestic-use equivalent is not a dietary estimate, and food kcal per metric ton is not a primary-crop extraction multiplier.

The [wheat extraction pilot](https://github.com/mjpuma/FoodNutritionDB/blob/692edd8b22c38f5e819c949e3637a179b3f1e634/docs/benchmarks/wheat-extraction/README.md) also checks a pre-run conversion on the 2020 wheat network. Four paired stock-then-split scenarios in metric tons and kcal agree after scaling the tolerance and converting back. This test does not change the annual runner, approve the bread coefficient, or simulate a bakery disruption.

See the [annual input and provenance guide](annual-inputs-and-provenance.md) for the distinction among reviewed mass conversions, the archived kcal inputs, and optional post-run reporting. See [Research Model Connections](https://mjpuma.github.io/model-connections.html) for the cross-project map.
