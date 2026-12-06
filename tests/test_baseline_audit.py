import unittest

import pandas as pd

from main.audit_baseline import baseline_deficits


class BaselineAudit(unittest.TestCase):
    def setUp(self):
        self.prod = pd.DataFrame(
            [("wheat", 2020, "AAA", 70), ("wheat", 2020, "BBB", 20), ("wheat", 2020, "CCC", 20)],
            columns=["crop", "year", "iso3", "production_mt"],
        )
        self.trade = pd.DataFrame(
            [("wheat", 2020, "AAA", "BBB", 70, 40),
             ("wheat", 2020, "BBB", "CCC", 85, 85)],
            columns=["crop", "year", "exporter_iso3", "importer_iso3", "trade_mt_reported", "trade_mt_net"],
        )

    def test_netting_can_expose_a_deficit_without_changing_the_inputs(self):
        trade_before = self.trade.copy()
        got = baseline_deficits(self.prod, self.trade)
        self.assertEqual(got["iso3"].tolist(), ["BBB"])
        self.assertEqual(got["implied_use_reported_mt"].tolist(), [5])
        self.assertEqual(got["implied_use_net_mt"].tolist(), [-25])
        self.assertFalse(got["below_threshold_before_netting"].iloc[0])
        pd.testing.assert_frame_equal(self.trade, trade_before)

    def test_rounding_boundary_and_missing_country(self):
        self.trade.loc[1, ["trade_mt_reported", "trade_mt_net"]] = [61, 61]
        self.assertTrue(baseline_deficits(self.prod, self.trade).empty)
        with self.assertRaisesRegex(ValueError, "lack production"):
            baseline_deficits(self.prod.iloc[:-1], self.trade)
