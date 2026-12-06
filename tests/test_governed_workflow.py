"""Synthetic raw tables -> reviewed export -> annual run; no real coefficients are approved.

Run from any working directory with Python (pandas, openpyxl), R, dplyr and magrittr.
Set FSC_TEST_RSCRIPT to a full path if Rscript is not on PATH.
"""
from __future__ import annotations

import csv
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

from openpyxl import Workbook

ROOT = Path(__file__).resolve().parents[1]
FIXTURE_SOURCE = "Synthetic unit-test fixture; not a scientific review"
CROPS = [(15, 15, "Wheat"), (27, 31, "Rice, Milled"), (56, 56, "Corn"), (236, 236, "Oilseed, Soybean")]


def write_csv(path, header, rows):
    with path.open("w", newline="", encoding="utf-8") as out:
        w = csv.writer(out)
        w.writerow(header)
        w.writerows(rows)


def workbook(path, duplicate=False):
    wb = Workbook()
    ws = wb.active
    ws.title = "shocks"
    ws.append(["crop", "iso3", "year", "unit", "product_form", "shock_y0_t", "shock_y1_t", "shock_total_t",
               "production_mt", "capped_at_production"])
    row = ["wheat", "USA", 2020, "metric_tonnes", "wheat_grain", 500, 100, 600, 100000, False]
    ws.append(row)
    if duplicate:
        ws.append(row)
    wb.save(path)


def profile(out):
    with (ROOT / "ancillary/conversion_review.pending.csv").open(newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        fields = reader.fieldnames
        records = list(reader)
    applicable = {i for i, _, _ in CROPS} | {i for _, i, _ in CROPS}
    for r in records:
        code = int(r["cropid"])
        if code in applicable:
            r.update(status="vetted", tonne_factor="0.67" if code == 27 else "1",
                     source=FIXTURE_SOURCE, reason="Synthetic calibration for test only",
                     reviewed_by="Fixture author", reviewed_on="2026-01-01",
                     operation="multiply" if code == 27 else "identity",
                     source_rate="0.67" if code == 27 else "1")
    write_csv(out, fields, ([r[k] for k in fields] for r in records))


class GovernedWorkflow(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.r = os.environ.get("FSC_TEST_RSCRIPT") or shutil.which("Rscript")
        if not cls.r:
            raise RuntimeError("Rscript is required to run the governed workflow integration test")

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.d = Path(self.tmp.name)
        self.package = self.d / "package"
        self.annual = self.package / "annual_networks_2002_2024"
        self.review = self.d / "fixture_review.csv"
        profile(self.review)
        self.production = self.d / "fixture_production.csv"
        self.trade = self.d / "fixture_trade.csv"
        self.psd = self.d / "fixture_psd.csv"
        self.countries = self.d / "fixture_crosswalk.csv"
        self.book = self.d / "synthetic_scenarios.xlsx"
        workbook(self.book)
        years = range(2002, 2025)
        write_csv(self.production, ["Area Code", "Item Code", "Element", "Year", "Unit", "Value"],
                  ((a, p, "Production", year, "t", n)
                   for p, _, _ in CROPS for year in years for a, n in ((231, 100000), (33, 50000))))
        write_csv(self.trade, ["Reporter Country Code", "Partner Country Code", "Item Code", "Element", "Year", "Unit", "Value"],
                  ((231, 33, t, "Export Quantity", year, "t", 1000)
                   for _, t, _ in CROPS for year in years))
        write_csv(self.psd, ["Commodity_Description", "Country_Code", "Country_Name", "Market_Year",
                             "Attribute_Description", "Unit_Description", "Value"],
                  ((name, code, country, year, attr, "1000 MT", val)
                   for _, _, name in CROPS for year in years for code, country in (("US", "United States"), ("CA", "Canada"))
                   for attr, val in (("Beginning Stocks", 1), ("Domestic Consumption", 10))))
        write_csv(self.countries, ["FAOSTAT", "ISO code", "USDA PSD"], [(231, 840, "US"), (33, 124, "CA")])

    def execute(self, cmd, *, env=None, pass_=True, contains=None):
        p = subprocess.run(cmd, cwd=ROOT, env=env, capture_output=True, text=True, timeout=240)
        msg = p.stdout + "\n" + p.stderr
        self.assertEqual(p.returncode == 0, pass_, msg)
        if contains:
            self.assertIn(contains.lower(), msg.lower(), msg)
        return msg

    def build(self, pass_=True, contains=None, extra=()):
        return self.execute([sys.executable, "main/export_inputs.py",
            "--production", str(self.production), "--trade", str(self.trade),
            "--psd", str(self.psd), "--country-table", str(self.countries),
            "--fsc-countries", str(ROOT / "ancillary/country_list195_2012to2016.csv"),
            "--factors", str(ROOT / "ancillary/mass_equivalent_factors.csv"),
            "--conversion-review", str(self.review),
            "--out", str(self.package), "--zip", str(self.d / "fixture_package.zip"), *extra],
            pass_=pass_, contains=contains)

    def run_book(self, out, pass_=True, contains=None):
        env = {**os.environ, "FSC_INPUT_MODE":"verified", "FSC_FLOOD_TABLE":str(self.book),
               "FSC_NETWORK_DIR":str(self.annual), "FSC_OUTPUT_DIR":str(out), "FSC_RUN_BY":"CI synthetic fixture",
               "FSC_MISSING_STOCKS":"zero"}
        return self.execute([self.r, "main/run_flood_shocks.R"], env=env, pass_=pass_, contains=contains)

    def test_verified_pipeline_can_reproduce_and_reject_invalid_inputs(self):
        self.build()
        ledger = json.loads((self.package / "inputs_manifest.json").read_text())
        self.assertEqual(ledger["status"], "verified")
        self.assertEqual(ledger["units"], "metric_tonnes")
        p = self.annual / "wheat_production_2002_2024_mt.csv"
        hash_ = hashlib.sha256(p.read_bytes()).hexdigest()
        self.assertEqual(ledger["files"][f"annual_networks_2002_2024/{p.name}"], hash_)
        run = self.d / "run"
        self.run_book(run)
        m = json.loads((run / "run_manifest.json").read_text())
        s = json.dumps(m)
        for val in [hash_, "CI synthetic fixture", "synthetic_scenarios.xlsx",
                    hashlib.sha256(self.book.read_bytes()).hexdigest(),
                    hashlib.sha256((run / "flood_shock_summary.csv").read_bytes()).hexdigest()]:
            self.assertIn(val, s)
        with (run / "flood_shock_summary.csv").open() as f:
            rows = list(csv.DictReader(f))
        self.assertEqual(len(rows), 4)
        primary = [x for x in rows if x["allocation_rule"] == "stock_then_split"]
        self.assertEqual(len(primary), 2)
        self.assertTrue(all(r["converged"] == "TRUE" and float(r["production_loss_mt"]) == 600 for r in primary))
        self.run_book(run, pass_=False)
        workbook(self.book, duplicate=True)
        self.run_book(self.d / "duplicate_run", pass_=False, contains="duplicate")
        workbook(self.book)
        p.write_bytes(p.read_bytes() + b"\n")
        self.run_book(self.d / "tampered_run", pass_=False, contains="SHA-256 mismatch")

    def test_verified_annual_window_can_be_one_year(self):
        self.build(extra=("--year-start", "2020", "--year-end", "2020",
                          "--baseline-start", "2020", "--baseline-end", "2020"))
        p = self.annual / "wheat_production_2020_2020_mt.csv"
        self.assertTrue(p.exists())
        run = self.d / "one-year-run"
        self.run_book(run)
        m = json.loads((run / "run_manifest.json").read_text())
        self.assertIn(hashlib.sha256(p.read_bytes()).hexdigest(), json.dumps(m))

    def test_observed_blocked_bread_prevents_input_release(self):
        with self.trade.open("a") as f:
            f.write("231,33,20,Export Quantity,2020,t,1\n")
        self.build(pass_=False, contains="20")
        self.assertFalse((self.package / "inputs_manifest.json").exists())


if __name__ == "__main__":
    unittest.main()
