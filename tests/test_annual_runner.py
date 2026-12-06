"""Tests of the verified annual interface, with synthetic inputs (no FAOSTAT).
Set FSC_TEST_RSCRIPT if the Rscript executable is not on PATH.
"""
import csv
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
RUNNER = ROOT / "main" / "run_flood_shocks.R"
spec = importlib.util.spec_from_file_location(
    "fsc_annual_provenance", ROOT / "main" / "fsc_annual_provenance.py"
)
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)
R = os.environ.get("FSC_TEST_RSCRIPT") or shutil.which("Rscript")

try:
    from openpyxl import Workbook
except ImportError:
    Workbook = None


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


@unittest.skipUnless(Workbook, "openpyxl required")
class WorkbookIO(unittest.TestCase):
    def test_read_literal_cells_and_hash_exact_workbook(self):
        with tempfile.TemporaryDirectory() as temp:
            temp = Path(temp)
            work, result, digest = temp / "a 'quoted'.xlsx", temp / "out.csv", temp / "sha"
            wb = Workbook()
            wb.active.title = "shocks"
            wb.active.append(["crop", "year", "cap"])
            wb.active.append(["wheat", 2020, False])
            wb.save(work)
            module.workbook_to_csv(work, result, digest)
            self.assertEqual(digest.read_text(), sha(work))
            self.assertIn("wheat,2020,False", result.read_text())
            wb.active["B2"] = "=2019+1"
            wb.save(work)
            with self.assertRaisesRegex(ValueError, "literal"):
                module.workbook_to_csv(work, result, digest)


@unittest.skipUnless(R and Workbook, "Rscript and openpyxl required")
class AnnualRunner(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.net = self.root / "annual_networks_2002_2024"
        self.net.mkdir()
        self.work = self.root / "annual 'shock'.xlsx"
        self.out = self.root / "new run"
        self.production = self.write_table("production", "iso3,year,production_mt\nUSA,2020,1000\nCAN,2020,600\n")
        self.stocks = self.write_table("reserves", "iso3,year,beginning_stocks_mt\nUSA,2020,50\nCAN,2020,\n")
        self.trade = self.write_table("bilateral_trade", "exporter_iso3,importer_iso3,year,trade_mt_net\nUSA,CAN,2020,100\n")
        self.manifest = self.root / "inputs_manifest.json"
        self.make_manifest()
        self.row = ["wheat", "USA", 2020, 90, 10, 100, 1000, False, "metric_tons", "wheat_grain"]
        self.write_book(self.row)
        self.env = {
            **os.environ, "FSC_INPUT_MODE": "verified", "FSC_RUN_BY": "synthetic-test",
            "FSC_FLOOD_TABLE": str(self.work), "FSC_OUTPUT_DIR": str(self.out),
            "FSC_NETWORK_DIR": str(self.net), "FSC_MISSING_STOCKS": "zero",
        }

    def write_table(self, kind, data):
        path = self.net / f"wheat_{kind}_2002_2024_mt.csv"
        path.write_text(data, encoding="utf-8")
        return path

    def make_manifest(self):
        source_names = [
            "faostat_production", "faostat_bilateral_trade", "usda_psd", "country_crosswalk",
            "fsc_country_panel", "mass_factor_table", "exporter", "contract_code", "conversion_review",
        ]
        sources = {
            key: {"basename": f"{key}.csv", "sha256": hashlib.sha256(key.encode()).hexdigest()}
            for key in source_names
        }
        self.manifest.write_text(
            json.dumps({
                "schema_version": 1, "status": "verified", "units": "metric_tonnes",
                "source_inputs": sources,
                "scope": {"year_start": 2002, "year_end": 2024, "net_reexports": True},
                "conversion_review_sha256": sources["conversion_review"]["sha256"],
                "conversion_review": {"15": {"cropid": 15, "status": "vetted"}},
                "files": {f"{self.net.name}/{path.name}": sha(path) for path in self.net.glob("*.csv")},
            }),
            encoding="utf-8",
        )

    def write_book(self, *rows, legacy=False):
        wb = Workbook()
        wb.active.title = "shocks"
        header = ["crop", "iso3", "year", "shock_y0_t", "shock_y1_t", "shock_total_t",
                  "production_mt", "capped_at_production", "unit", "product_form"]
        wb.active.append(header[:-2] if legacy else header)
        for row in rows:
            wb.active.append(row[:-2] if legacy else row)
        wb.save(self.work)

    def attempt(self, **env):
        return subprocess.run(
            [R, str(RUNNER)], env={**self.env, **env}, cwd=ROOT,
            text=True, capture_output=True, timeout=60,
        )

    def expect_error(self, match, **env):
        result = self.attempt(**env)
        self.assertNotEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn(match, result.stderr)
        self.assertFalse(self.out.exists())

    def test_verified_end_to_end_and_no_overwrite(self):
        result = self.attempt()
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        p = self.out / "run_manifest.json"
        manifest = json.loads(p.read_text())
        self.assertEqual(manifest["operator"], "synthetic-test")
        self.assertEqual(manifest["inputs"]["workbook"]["name"], self.work.name)
        self.assertEqual(manifest["inputs"]["workbook"]["sha256"], sha(self.work))
        self.assertTrue(manifest["inputs"]["networks"]["manifest_matched"])
        lineage = manifest["inputs"]["networks"]["package_lineage"]
        self.assertEqual(lineage["conversion_status_counts"]["vetted"], 1)
        self.assertEqual(lineage["source_inputs"]["conversion_review"]["sha256"],
                         lineage["conversion_review_sha256"])
        self.assertTrue(manifest["primary_verified_checks_passed"])
        self.assertEqual(manifest["network_policy"]["missing_beginning_stocks"],
                         {"policy": "zero", "imputation": False, "crop_year_counts": [
                           {"crop": "wheat", "year": 2020, "countries_missing_stocks": 1}
                         ]})
        self.assertEqual(manifest["convergence"]["runs"], 4)
        self.assertEqual(manifest["scenario"]["crop_year_country_keys"], [
            {"crop": "wheat", "year": 2020, "iso3": "USA"}
        ])
        for name, digest in manifest["outputs"].items():
            self.assertEqual(sha(self.out / name), digest)
        with (self.out / "flood_shock_summary.csv").open() as handle:
            rows = list(csv.DictReader(handle))
        self.assertEqual({r["shock_source"] for r in rows}, {self.work.name})
        digest = sha(p)
        self.assertIn("already exists", self.attempt().stderr)
        self.assertEqual(sha(p), digest)

    def test_legacy_workbook_unit_matches_preferred_unit(self):
        preferred = self.attempt()
        self.assertEqual(preferred.returncode, 0, preferred.stdout + preferred.stderr)
        expected = (self.out / "flood_shock_summary.csv").read_bytes()
        row = list(self.row)
        row[8] = "metric_tonnes"
        self.write_book(row)
        legacy_out = self.root / "legacy unit"
        legacy = self.attempt(FSC_OUTPUT_DIR=str(legacy_out))
        self.assertEqual(legacy.returncode, 0, legacy.stdout + legacy.stderr)
        self.assertEqual((legacy_out / "flood_shock_summary.csv").read_bytes(), expected)
        receipt = json.loads((legacy_out / "run_manifest.json").read_text())
        self.assertEqual(receipt["units"]["shock"], "metric_tonnes")

    def test_tampered_network_fails_verified(self):
        with self.production.open("a") as fh:
            fh.write("MEX,2020,500\n")
        self.expect_error("SHA-256 mismatch")

    def test_verified_range_can_be_narrowed(self):
        for path in sorted(self.net.glob("*.csv")):
            path.rename(path.with_name(path.name.replace("2002_2024", "2020_2020")))
        self.make_manifest()
        manifest = json.loads(self.manifest.read_text())
        manifest["scope"].update(year_start=2020, year_end=2020)
        self.manifest.write_text(json.dumps(manifest))
        row = list(self.row)
        row[2] = 2019
        self.write_book(row)
        self.expect_error("Shock year is outside")
        self.write_book(self.row)
        result = self.attempt()
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        receipt = json.loads((self.out / "run_manifest.json").read_text())
        self.assertEqual(receipt["inputs"]["networks"]["year_start"], 2020)
        self.assertEqual(receipt["inputs"]["networks"]["year_end"], 2020)

    def test_bad_verified_lineage_fails(self):
        manifest = json.loads(self.manifest.read_text())
        manifest["conversion_review_sha256"] = "0" * 64
        self.manifest.write_text(json.dumps(manifest))
        self.expect_error("review digest disagrees")

    def test_explicit_missing_stock_acceptance_and_operator(self):
        self.expect_error("missing beginning stocks", FSC_MISSING_STOCKS="error")
        self.expect_error("self-reported operator", FSC_RUN_BY="")

    def test_workbook_error_cases(self):
        self.write_book(self.row, self.row)
        self.expect_error("duplicate keys")
        for i, bad, err in [
            (8, "kcal", "unit must"),
            (9, "bread", "product_form must match"),
            (3, -10, "nonnegative"),
            (6, 950, "does not match annual network"),
            (7, True, "A capped loss must equal"),
        ]:
            row = list(self.row)
            row[i] = bad
            self.write_book(row)
            self.expect_error(err)

    def test_legacy_is_explicit_and_never_claims_verified(self):
        self.manifest.unlink()
        self.write_book(self.row, legacy=True)
        self.expect_error("missing columns")
        result = self.attempt(FSC_INPUT_MODE="legacy", FSC_RUN_BY="")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        manifest = json.loads((self.out / "run_manifest.json").read_text())
        self.assertFalse(manifest["inputs"]["networks"]["manifest_matched"])
        self.assertFalse(manifest["primary_verified_checks_passed"])
        self.assertEqual(manifest["operator"], "unknown")


if __name__ == "__main__":
    unittest.main()
