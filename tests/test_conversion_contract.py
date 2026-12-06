"""Unit tests for the candidate machine-validated conversion workflow.

Fixture reviews are fabricated for testing. Passing these tests does not
independently establish that any real-world factor has been reviewed.
"""
import csv
from dataclasses import replace
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import pandas as pd

from main.conversion_contract import ContractError, check_source_stability, digest_file, source_digests
from main.export_inputs import (PRIMARY_CROP_BY_ITEM, PRIMARY_FACTOR_BY_ITEM, load_trade_factors,
                                read_production, read_trade, validate_review, write_manifest)

ROOT = Path(__file__).resolve().parents[1]


class ContractCases(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.work = Path(temp.name)
        self.table = self.work / "mass.csv"
        self.registry = self.work / "review.csv"
        self.rows = self.read(ROOT / "ancillary/mass_equivalent_factors.csv")
        self.review_rows = self.read(ROOT / "ancillary/conversion_review.pending.csv")
        self.set_review(15, "1", "identity", "1")
        self.write(self.table, self.rows)

    @staticmethod
    def read(path):
        with path.open(newline="") as src:
            return list(csv.DictReader(src))

    @staticmethod
    def write(path, rows):
        with path.open("w", newline="") as out:
            writer = csv.DictWriter(out, fieldnames=rows[0].keys())
            writer.writeheader()
            writer.writerows(rows)

    def set_review(self, item, factor, op, rate, status="vetted"):
        row = next(x for x in self.review_rows if int(x["cropid"]) == item)
        row.update(status=status, tonne_factor=factor, operation=op, source_rate=rate,
                   source="Synthetic fixture, not an approved coefficient", reason="Testing registry checks",
                   reviewed_by="Fixture reviewer", reviewed_on="2026-01-01")

    def load(self):
        self.write(self.registry, self.review_rows)
        factors, crops = load_trade_factors(self.table)
        review = validate_review(self.table, self.registry, factors, crops,
                                 PRIMARY_FACTOR_BY_ITEM, PRIMARY_CROP_BY_ITEM)
        return factors, crops, review

    def trade_fixture(self, codes, unit="t", values=None):
        p = self.work / "trade.csv"
        pd.DataFrame({
            "Reporter Country Code": 231, "Partner Country Code": 33,
            "Item Code": codes, "Element": "Export Quantity", "Year": 2020, "Unit": unit,
            "Value": values if values is not None else 100,
        }).to_csv(p, index=False)
        return p

    def test_bread_direction_is_checked(self):
        self.set_review(20, "0.90", "divide", "0.9085")
        with self.assertRaisesRegex(ContractError, "factor .* disagrees with operation divide"):
            self.load()
        self.set_review(20, "1.100715", "divide", "0.9085")
        with self.assertRaisesRegex(ContractError, "must equal configured effective"):
            self.load()
        next(row for row in self.rows if row["cropid"] == "20")["tonne_factor"] = "1.100715"
        self.write(self.table, self.rows)
        factors, crops, review = self.load()
        got, _ = read_trade(self.trade_fixture([20]), factors, crops, 2020, 2020, [], review)
        self.assertAlmostEqual(got.mt.iloc[0], 110.0715)

    def test_missing_item_and_mismatched_effective_rice_are_rejected(self):
        self.review_rows.pop()
        with self.assertRaisesRegex(ContractError, "missing factor-table items"):
            self.load()
        next(row for row in self.rows if row["cropid"] == "27")["tonne_factor"] = "0.73"
        self.write(self.table, self.rows)
        with self.assertRaisesRegex(ContractError, "disagrees with actual exporter for item 27"):
            self.load()

    def test_blocked_or_excluded_trade_cannot_silently_be_used(self):
        factors, crops, review = self.load()
        trade = self.trade_fixture([15, 20])
        with self.assertRaisesRegex(ContractError, "Unvetted conversion.*20"):
            read_trade(trade, factors, crops, 2020, 2020, [], review)
        self.set_review(20, "0", "exclude", "", status="excluded")
        factors, crops, review = self.load()
        audit = {}
        got, _ = read_trade(trade, factors, crops, 2020, 2020, [], review, audit)
        self.assertEqual(got.mt.iloc[0], 100)
        self.assertEqual(audit["bilateral_trade"], {"15": 1, "20": 1})

    def test_dates_and_raw_units_are_checked(self):
        next(x for x in self.review_rows if x["cropid"] == "15")["reviewed_on"] = "20260101"
        with self.assertRaisesRegex(ContractError, "YYYY-MM-DD"):
            self.load()
        self.set_review(15, "1", "identity", "1")
        factors, crops, review = self.load()
        with self.assertRaisesRegex(SystemExit, "Unrecognised trade unit"):
            read_trade(self.trade_fixture([15], "kcal"), factors, crops, 2020, 2020, [], review)
        with self.assertRaisesRegex(ContractError, "negative quantity"):
            read_trade(self.trade_fixture([15], values=[-1]), factors, crops, 2020, 2020, [], review)

    def test_duplicates_are_rejected_across_chunks(self):
        factors, crops, review = self.load()
        prod = self.work / "prod.csv"
        prod.write_text("Area Code,Item Code,Element,Year,Unit,Value\n231,15,Production,2020,t,100\n" * 1
                        + "231,15,Production,2020,t,101\n")
        # Force one CSV row per input chunk, independent of the runtime default.
        read_csv = pd.read_csv
        def one_row_chunks(*args, **kw):
            kw["chunksize"] = 1
            return read_csv(*args, **kw)
        with patch("main.export_inputs.pd.read_csv", one_row_chunks):
            with self.assertRaisesRegex(ContractError, "Duplicate .*production"):
                read_production(prod, factors, crops, 2020, 2020, [], review)
            with self.assertRaisesRegex(ContractError, "Duplicate .*bilateral trade"):
                read_trade(self.trade_fixture([15, 15]), factors, crops, 2020, 2020, [], review)

    def test_manifest_freezes_source_and_annual_files(self):
        _, _, review = self.load()
        annual = self.work / "annual_networks_2002_2024"
        annual.mkdir()
        file = annual / "annual.csv"
        file.write_text("toy\n")
        records, stamps = source_digests({"conversion_review": self.registry})
        check_source_stability({"conversion_review": self.registry}, stamps)
        write_manifest(self.work, [file], records, {"year_start": 2020, "year_end": 2020}, {}, review)
        m = json.loads((self.work / "inputs_manifest.json").read_text())
        self.assertEqual(m["status"], "verified")
        self.assertEqual(m["conversion_review_sha256"], digest_file(self.registry))
        self.assertEqual(m["files"], {"annual_networks_2002_2024/annual.csv": digest_file(file)})
        self.assertEqual(m["source_inputs"]["conversion_review"]["basename"], self.registry.name)
        self.registry.write_text("different")
        with self.assertRaisesRegex(ContractError, "changed during package build"):
            check_source_stability({"conversion_review": self.registry}, stamps)
        write_manifest(self.work, [file], {}, {}, {})
        self.assertEqual(json.loads((self.work / "inputs_manifest.json").read_text())["status"], "legacy")


if __name__ == "__main__":
    unittest.main()
