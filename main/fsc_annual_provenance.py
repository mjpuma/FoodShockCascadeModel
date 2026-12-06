#!/usr/bin/env python3
"""Input/output fingerprinting for the annual FSC runner; no SciPy/JSON R deps."""
import argparse
import hashlib
import importlib.metadata
import json
import os
from pathlib import Path
from tempfile import NamedTemporaryFile
import platform
import re
import subprocess
import sys
from datetime import datetime, timezone

CROPS = {"rice_milled", "wheat", "maize"}
FILE_KINDS = ("production", "reserves", "bilateral_trade")
ANNUAL_KEY = "annual_networks_2002_2024"
SHEET = "shocks"
OUTFILES = (
    "flood_shock_summary.csv",
    "flood_shock_countries.csv",
    "flood_shock_edges.csv",
    "shock_table_used.csv",
    "FLOOD_SHOCK_RUNS.md",
)
CODE_FILES = (
    "main/run_flood_shocks.R",
    "main/fsc_annual_provenance.py",
    "main/FSC_component_funcs.R",
    "main/FSC_sim_funcs.R",
)
HEX = re.compile(r"[0-9a-f]{64}\Z")


def file_hash(path):
    path = Path(path)
    if not path.is_file():
        raise ValueError(f"Missing file: {path.name}")
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def read_unique_json(path):
    # Reject duplicate keys instead of silently accepting whichever came last.
    def pairs_hook(pairs):
        result = {}
        for key, value in pairs:
            if key in result:
                raise ValueError(f"Duplicate key in {Path(path).name}: {key}")
            result[key] = value
        return result

    return json.loads(Path(path).read_text(encoding="utf-8"), object_pairs_hook=pairs_hook)


def git_snapshot():
    def command(*args):
        try:
            return subprocess.run(
                ("git", *args), capture_output=True, text=True, check=True
            ).stdout.strip()
        except (OSError, subprocess.CalledProcessError):
            return None

    sha = command("rev-parse", "--verify", "HEAD")
    dirty = command("status", "--porcelain", "--untracked-files=all", "--", *CODE_FILES)
    return {
        "git_commit": sha,
        "runner_code_differs_from_commit": bool(dirty) if dirty is not None else None,
        "files": {path: file_hash(path) for path in CODE_FILES},
    }



def checked_lineage(manifest):
    # This is schema and receipt validation, not a signature, attestation, or
    # independent assessment of the scientific claims in the source registry.
    required_sources = {
        "faostat_production", "faostat_bilateral_trade", "usda_psd", "country_crosswalk",
        "fsc_country_panel", "mass_factor_table", "exporter", "contract_code",
        "conversion_review",
    }
    sources = manifest.get("source_inputs")
    if not isinstance(sources, dict) or not required_sources <= set(sources):
        raise ValueError("Verified network manifest is missing required source_inputs records")
    records = {}
    supplemental_sources = {"baseline_audit_code", "canonical_inventory"} & sources.keys()
    for key in sorted(required_sources | supplemental_sources):
        record = sources[key]
        if not isinstance(record, dict):
            raise ValueError(f"Verified network manifest has invalid source record: {key}")
        name, digest = record.get("basename"), record.get("sha256")
        if (
            not isinstance(name, str) or not name or name in {".", ".."}
            or "/" in name or "\\" in name
            or not isinstance(digest, str) or not HEX.fullmatch(digest)
        ):
            raise ValueError(f"Verified network manifest requires a basename and SHA-256 for {key}")
        records[key] = {"basename": name, "sha256": digest}
    registry_digest = manifest.get("conversion_review_sha256")
    if registry_digest != records["conversion_review"]["sha256"]:
        raise ValueError("Verified network manifest review digest disagrees with source_inputs")
    review = manifest.get("conversion_review")
    if not isinstance(review, dict) or not review:
        raise ValueError("Verified network manifest must record its conversion review")
    # Persist digest and counts, not any potentially private free-text reviewer notes.
    counts = {"vetted": 0, "blocked": 0, "excluded": 0}
    for item, record in review.items():
        if (
            not item.isascii() or not item.isdecimal() or int(item) <= 0
            or not isinstance(record, dict) or type(record.get("cropid")) is not int
            or record["cropid"] != int(item) or record.get("status") not in counts
        ):
            raise ValueError(f"Verified network manifest has invalid conversion review entry: {item}")
        counts[record["status"]] += 1
    if counts["vetted"] == 0:
        raise ValueError("Verified network manifest must list at least one vetted conversion")
    return {"source_inputs": records, "conversion_review_sha256": registry_digest,
            "conversion_status_counts": counts}

def inspect_inputs(mode, workbook, netdir, crops):
    cropped = crops.split(",")
    if len(cropped) != len(set(cropped)) or not set(cropped) <= CROPS:
        raise ValueError("Expected unique supported crop codes")
    netdir = Path(netdir)
    manifest_path = netdir.parent / "inputs_manifest.json"
    declared = None
    lineage = None
    first, last = 2002, 2024
    manifest_hash = file_hash(manifest_path) if manifest_path.is_file() else None
    if mode == "verified":
        if manifest_hash is None:
            raise ValueError(
                "Verified mode requires inputs_manifest.json beside the annual network directory. "
                "Rebuild from vetted conversions, or explicitly select legacy mode for historical reproduction."
            )
        manifest = read_unique_json(manifest_path)
        if (
            not isinstance(manifest, dict)
            or type(manifest.get("schema_version")) is not int
            or manifest["schema_version"] != 1
            or manifest.get("status") != "verified"
            or manifest.get("units") != "metric_tonnes"
            or not isinstance(manifest.get("files"), dict)
        ):
            raise ValueError("Verified mode requires a verified schema-v1 metric-tonne network manifest")
        scope = manifest.get("scope")
        if not isinstance(scope, dict):
            raise ValueError("Verified network manifest does not declare a source year range")
        first, last = scope.get("year_start"), scope.get("year_end")
        if type(first) is not int or type(last) is not int or not 2002 <= first <= last <= 2024:
            raise ValueError("Verified network manifest year range must fall inside 2002-2024")
        lineage = checked_lineage(manifest)
        if type(scope.get("net_reexports")) is not bool:
            raise ValueError("Verified network manifest must declare its re-export choice")
        lineage["net_reexports"] = scope["net_reexports"]
        declared = manifest["files"]

    consumed = {}
    for crop in sorted(cropped):
        for kind in FILE_KINDS:
            filename = f"{crop}_{kind}_{first}_{last}_mt.csv"
            key = f"{ANNUAL_KEY}/{filename}"
            observed = file_hash(netdir / filename)
            if declared is not None:
                expect = declared.get(key)
                if not isinstance(expect, str) or not HEX.fullmatch(expect):
                    raise ValueError(f"No valid SHA-256 in the verified network manifest: {key}")
                if expect != observed:
                    raise ValueError(f"SHA-256 mismatch in the verified network manifest: {key}")
            consumed[key] = observed
    if declared is not None and file_hash(manifest_path) != manifest_hash:
        raise ValueError("Network manifest changed during verification")
    workbook = Path(workbook)
    return {
        "workbook": {"name": workbook.name, "sheet": SHEET, "sha256": file_hash(workbook)},
        "networks": {
            "files": consumed,
            "package_manifest_sha256": manifest_hash,
            "manifest_matched": declared is not None,
            "package_lineage": lineage,
            "year_start": first,
            "year_end": last,
        },
        "code": git_snapshot(),
    }


def workbook_to_csv(workbook, csv_path, sha_path):
    # Read literal cells. Reject formulas in the input sheet: an Excel cache can
    # lag the displayed result and cannot be independently verified here.
    from csv import writer
    from openpyxl import load_workbook

    before = file_hash(workbook)
    book = load_workbook(workbook, read_only=True, data_only=False)
    try:
        if SHEET not in book.sheetnames:
            raise ValueError(f"Shock workbook must contain a '{SHEET}' sheet")
        rows = iter(book[SHEET].iter_rows())
        first = next(rows, None)
        if not first:
            raise ValueError("Shock workbook has no header")
        columns = [cell.value for cell in first]
        while columns and columns[-1] is None:
            columns.pop()
        if not columns or any(not isinstance(c, str) or not c.strip() for c in columns):
            raise ValueError("Every shock workbook column must have a nonblank text header")
        if any(cell.data_type == "f" for cell in first):
            raise ValueError("Shock workbook header cannot contain formulas")
        if len(columns) != len(set(columns)):
            raise ValueError("Shock workbook contains duplicate headers")
        with open(csv_path, "w", encoding="utf-8", newline="") as handle:
            csv = writer(handle)
            csv.writerow(columns)
            for row in rows:
                if any(cell.data_type in {"f", "e"} for cell in row):
                    raise ValueError("Shock workbook must contain literal, error-free values")
                values = [cell.value for cell in row]
                if any(value is not None for value in values[len(columns):]):
                    raise ValueError("Shock workbook contains data beyond its header")
                if any(value is not None for value in values[:len(columns)]):
                    csv.writerow(values[:len(columns)])
    finally:
        book.close()
    if before != file_hash(workbook):
        raise ValueError("Shock workbook changed during extraction")
    Path(sha_path).write_text(before, encoding="utf-8")


def package_version(name):
    try:
        return importlib.metadata.version(name)
    except importlib.metadata.PackageNotFoundError:
        return None


def finalize(args):
    baseline = read_unique_json(args.preflight)
    if baseline != inspect_inputs(args.mode, args.workbook, args.netdir, args.crops):
        raise ValueError("Workbook, network, manifest or code changed during the annual run")
    # Stages, units and numerical settings are explicit even when a run
    # preserves legacy unit names for compatibility with prior output readers.
    output = Path(args.outdir)
    payload = {
        "schema_version": 1,
        "workflow": "annual_flood_shocks",
        "mode": args.mode,
        "completed_utc": datetime.now(timezone.utc).isoformat(),
        "operator": os.environ.get("FSC_RUN_BY", "").strip() or "unknown",
        "units": {"state": "metric_tonnes", "shock": "metric_tonnes", "energy_conversion": "none"},
        "commodity_basis": {
            "rice_milled": "milled_rice", "wheat": "wheat_grain", "maize": "maize_grain"
        },
        "network_policy": {
            "baseline": "each scenario's own year",
            "trade_column": "trade_mt_net",
            "missing_beginning_stocks": {
                "policy": args.missing_stocks, "imputation": False,
                "crop_year_counts": stock_counts(output / "flood_shock_summary.csv"),
            },
            "reserve_fraction_scenarios": [0, 1],
            "price_step": False,
            "export_ban": False,
        },
        "allocation": {
            "stock_then_split": {"use": "primary", "tolerance_t": 1, "iteration_cap": 5000},
            "modified_pta": {
                "use": "sensitivity", "iteration_cap": 50,
                "freeze_empty_reserves": False, "cfrac": 0.01,
            },
        },
        "software": {
            "R": args.r_version, "dplyr": args.dplyr_version, "Python": platform.python_version(),
            "openpyxl": package_version("openpyxl"),
            "python_executable": Path(sys.executable).name,
        },
        "scenario": {"crop_year_country_keys": scenario_keys(output / "shock_table_used.csv")},
        "convergence": summaries(output / "flood_shock_summary.csv"),
        "primary_verified_checks_passed": args.mode == "verified",
        "inputs": baseline,
        "outputs": {name: file_hash(output / name) for name in OUTFILES},
    }
    # Write last, and never replace a previous manifest. Its presence is the
    # completion marker, not a declaration that all sensitivities converged.
    target = output / "run_manifest.json"
    # Build complete JSON first. Link atomically without replacing a result.
    with NamedTemporaryFile(dir=output, delete=False, mode="w", encoding="utf-8") as handle:
        temp = Path(handle.name)
        try:
            handle.write(json.dumps(payload, indent=2, sort_keys=True, allow_nan=False) + "\n")
            handle.flush()
            handle.close()
            os.link(temp, target)
        finally:
            temp.unlink(missing_ok=True)


def scenario_keys(path):
    from csv import DictReader

    with path.open(encoding="utf-8", newline="") as handle:
        return sorted(
            [
                {"crop": row["crop"], "year": int(row["year"]), "iso3": row["iso3"]}
                for row in DictReader(handle)
            ],
            key=lambda row: (row["crop"], row["year"], row["iso3"]),
        )


def stock_counts(path):
    from csv import DictReader

    with path.open(encoding="utf-8", newline="") as handle:
        rows = {
            (row["crop"], int(row["year"])): int(row["missing_beginning_stock_countries"])
            for row in DictReader(handle)
        }
    return [
        {"crop": crop, "year": year, "countries_missing_stocks": n}
        for (crop, year), n in sorted(rows.items())
    ]


def summaries(path):
    from csv import DictReader

    with path.open(encoding="utf-8", newline="") as handle:
        rows = list(DictReader(handle))
    not_converged = [
        {
            "crop": row["crop"], "year": int(row["year"]), "rule": row["allocation_rule"],
            "reserve_fraction": float(row["alpha"]), "iterations": int(row["iterations"]),
        }
        for row in rows
        if row["converged"] != "TRUE"
    ]
    return {"runs": len(rows), "nonconverged": not_converged}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="action", required=True)
    csv = sub.add_parser("workbook-csv")
    csv.add_argument("workbook")
    csv.add_argument("csv_path")
    csv.add_argument("sha_path")
    for action in ("preflight", "finalize"):
        subparser = sub.add_parser(action)
        subparser.add_argument("mode", choices=("verified", "legacy"))
        subparser.add_argument("workbook")
        subparser.add_argument("netdir")
        subparser.add_argument("crops")
        subparser.add_argument("preflight")
        if action == "preflight":
            subparser.add_argument("--workbook-sha-file")
            subparser.add_argument("--window-file")
        if action == "finalize":
            subparser.add_argument("outdir")
            subparser.add_argument("r_version")
            subparser.add_argument("dplyr_version")
            subparser.add_argument("missing_stocks", choices=("error", "zero"))
    args = parser.parse_args()
    if args.action == "workbook-csv":
        workbook_to_csv(args.workbook, args.csv_path, args.sha_path)
    elif args.action == "preflight":
        data = inspect_inputs(args.mode, args.workbook, args.netdir, args.crops)
        if args.workbook_sha_file:
            expected = Path(args.workbook_sha_file).read_text(encoding="utf-8").strip()
            if expected != data["workbook"]["sha256"]:
                raise ValueError("Shock workbook changed after it was parsed")
        Path(args.preflight).write_text(json.dumps(data), encoding="utf-8")
        if args.window_file:
            year = data["networks"]
            Path(args.window_file).write_text(
                f"{year['year_start']}\n{year['year_end']}\n", encoding="utf-8"
            )
    else:
        finalize(args)


if __name__ == "__main__":
    try:
        main()
    except (ValueError, OSError, RuntimeError, ImportError, KeyError) as error:
        print(f"FSC input/provenance error: {error}", file=sys.stderr)
        sys.exit(2)
