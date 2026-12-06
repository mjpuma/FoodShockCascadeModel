"""Validation and provenance for FSC's physical commodity conversions.

A review row certifies an explicit source form and target mass basis, not a
nutritional conversion. It must describe the exact factor the exporter will
use. Blocked items stop a build when positive amounts would enter it.
"""
from __future__ import annotations

import csv
from dataclasses import asdict, dataclass
from datetime import date
from decimal import Decimal, InvalidOperation
import hashlib
import json
import math
import os
from pathlib import Path

REVIEW_COLUMNS = {
    "crop", "cropid", "status", "tonne_factor", "product_form",
    "target_basis", "source", "reason", "operation", "source_rate",
    "reviewed_by", "reviewed_on",
}
TARGET_BASIS = {"rice_milled": "milled_rice", "wheat": "wheat_grain_equivalent",
                "maize": "maize_grain_equivalent", "soybean": "soybean_equivalent"}
CROP_LABELS = {"rice": "rice_milled", "rice_milled": "rice_milled",
               "wheat": "wheat", "maize": "maize", "soybean": "soybean"}


class ContractError(ValueError):
    """A conversion is contradictory, unreviewed, or unusable."""


@dataclass(frozen=True)
class Conversion:
    crop: str
    cropid: int
    status: str
    # Strings preserve the exact decimal the reviewer entered in the registry.
    tonne_factor: str
    product_form: str
    target_basis: str
    source: str
    reason: str
    operation: str
    source_rate: str
    reviewed_by: str
    reviewed_on: str


def digest_file(path):
    with Path(path).open("rb") as stream:
        digest = hashlib.sha256()
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
        return digest.hexdigest()


def _read_rows(path, required):
    with Path(path).open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream)
        if (not reader.fieldnames or len(reader.fieldnames) != len(set(reader.fieldnames))
                or not required.issubset(reader.fieldnames)):
            raise ContractError(f"{Path(path).name} must contain unique columns: {', '.join(sorted(required))}")
        for line, row in enumerate(reader, start=2):
            if None in row or any(row[key] is None for key in required):
                raise ContractError(f"{Path(path).name} line {line} has malformed fields")
            yield {key: value.strip() for key, value in row.items()}


def _item(text, where):
    if not text.isascii() or not text.isdecimal() or int(text) <= 0:
        raise ContractError(f"{where}: invalid FAOSTAT item code {text!r}")
    return int(text)


def _decimal(text, where):
    try:
        out = Decimal(text)
    except InvalidOperation as exc:
        raise ContractError(f"{where}: invalid factor {text!r}") from exc
    if not out.is_finite() or out < 0:
        raise ContractError(f"{where}: factor must be finite and nonnegative")
    return out


def load_factor_inventory(factors_path):
    """Read source multipliers exactly; reject factors not representable at runtime."""
    inventory = {}
    requires = {"crop", "cropid", "tonne_factor"}
    for row in _read_rows(factors_path, requires):
        item = _item(row["cropid"], "mass factor table")
        crop = CROP_LABELS.get(row["crop"])
        if crop is None or item in inventory:
            raise ContractError(f"Duplicate item or unknown crop in mass factor table: item {item}")
        value = _decimal(row["tonne_factor"], f"mass factor table item {item}")
        if not math.isfinite(float(value)) or (value > 0 and float(value) == 0):
            raise ContractError(f"Mass factor cannot be represented at runtime: item {item}")
        inventory[item] = (crop, value)
    return inventory


def validate_review(factors_path, review_path, trade_factors, trade_crops, primary_factors, primary_crops):
    """Check the declared review against all coefficients the export will use."""
    inventory = load_factor_inventory(factors_path)
    for item in set(trade_factors) | set(primary_factors):
        if item not in inventory:
            raise ContractError(f"Effective item {item} has no mass-factor inventory row")
        for coefficients, crops in ((trade_factors, trade_crops), (primary_factors, primary_crops)):
            if item in coefficients:
                effective = _decimal(str(coefficients[item]), f"effective item {item}")
                if inventory[item] != (crops[item], effective):
                    raise ContractError(
                        f"Mass factor table disagrees with actual exporter for item {item}: "
                        f"configured {inventory[item][1]} vs effective {effective}"
                    )

    review = {}
    for row in _read_rows(review_path, REVIEW_COLUMNS):
        item = _item(row["cropid"], "conversion review")
        where = f"conversion review item {item}"
        crop = CROP_LABELS.get(row["crop"])
        if item in review or item not in inventory or crop != inventory[item][0]:
            raise ContractError(f"{where}: duplicate, unexpected item, or wrong crop")
        if row["status"] not in {"vetted", "blocked", "excluded"}:
            raise ContractError(f"{where}: status must be vetted, blocked, or excluded")
        if not all(row[key] for key in ("product_form", "target_basis", "source", "reason")):
            raise ContractError(f"{where}: provide product form, target basis, source and reason")
        factor = _decimal(row["tonne_factor"], where) if row["tonne_factor"] else None
        rate = _decimal(row["source_rate"], f"{where} source rate") if row["source_rate"] else None
        op = row["operation"]
        if op not in {"", "identity", "multiply", "divide", "exclude"}:
            raise ContractError(f"{where}: unknown conversion operation {op!r}")
        if row["status"] in {"vetted", "excluded"}:
            if not row["reviewed_by"] or not row["reviewed_on"]:
                raise ContractError(f"{where}: reviewer and review date are required")
        if row["reviewed_on"]:
            try:
                if date.fromisoformat(row["reviewed_on"]).isoformat() != row["reviewed_on"]:
                    raise ValueError("non-canonical date")
            except ValueError as exc:
                raise ContractError(f"{where}: review date must be YYYY-MM-DD") from exc
        if row["status"] == "vetted":
            if factor is None or not factor or factor != inventory[item][1]:
                raise ContractError(f"{where}: vetted factor must equal configured effective factor {inventory[item][1]}")
            if op == "identity" and rate == Decimal(1):
                if factor != Decimal(1):
                    raise ContractError(f"{where}: identity must use factor 1 exactly")
                implied = Decimal(1)
            elif op == "multiply" and rate is not None and rate > 0:
                implied = rate
            elif op == "divide" and rate is not None and rate > 0:
                implied = Decimal(1) / rate
            else:
                raise ContractError(f"{where}: declare identity with rate 1, multiply, or divide with a positive rate")
            # Existing preprocessor coefficients can be rounded to 6 decimal
            # places; allow only half a unit in the last stored decimal.
            if abs(factor - implied) > Decimal("0.000000500001"):
                raise ContractError(
                    f"{where}: factor {factor} disagrees with operation {op} and source rate {rate} "
                    f"(implies {implied})"
                )
            if row["target_basis"] != TARGET_BASIS[crop]:
                raise ContractError(f"{where}: target basis must be {TARGET_BASIS[crop]}")
            if item == 31 and (row["product_form"] != "milled_rice" or op != "identity"):
                raise ContractError(f"{where}: already-milled rice must use identity")
            if item in primary_factors:
                if crop == "rice_milled":
                    if row["product_form"] != "paddy_rice" or not 0 < factor < 1:
                        raise ContractError(f"{where}: paddy-to-milled recovery must reduce paddy mass")
                elif op != "identity":
                    raise ContractError(f"{where}: primary grain or bean mass uses identity")
            if item not in trade_factors and item not in primary_factors:
                raise ContractError(f"{where}: no implemented conversion can use the vetted factor")
        elif row["status"] == "excluded" and (factor not in (None, Decimal(0)) or op != "exclude" or rate is not None):
            raise ContractError(f"{where}: excluded item requires operation exclude, no rate, and zero or blank factor")
        elif row["status"] == "blocked" and factor not in (None, inventory[item][1]):
            raise ContractError(f"{where}: blocked factor may only record the existing unapproved factor or be blank")
        if item in primary_factors and row["status"] == "excluded":
            raise ContractError(f"{where}: a required primary production item cannot be excluded")
        review[item] = Conversion(crop, item, row["status"], row["tonne_factor"], row["product_form"],
                                  row["target_basis"], row["source"], row["reason"], op, row["source_rate"],
                                  row["reviewed_by"], row["reviewed_on"])
    if missing := sorted(set(inventory).difference(review)):
        raise ContractError(f"Conversion review is missing factor-table items: {missing}")
    return review


def reject_blocked(items, review, stream):
    blocked = sorted({int(item) for item in items if review[int(item)].status == "blocked"})
    if blocked:
        detail = "; ".join(f"{item} ({review[item].product_form}: {review[item].reason})" for item in blocked)
        raise ContractError(f"Unvetted conversion in positive {stream} input: {detail}")


def source_digests(sources):
    """Hash source files before use; never serialize their absolute paths."""
    records, stats = {}, {}
    for label, path in sources.items():
        path = Path(path)
        before = _fingerprint(path)
        records[label] = {"basename": path.name, "sha256": digest_file(path)}
        after = _fingerprint(path)
        if before != after:
            raise ContractError(f"Source {label} changed while its digest was calculated")
        stats[label] = before
    return records, stats


def _fingerprint(path):
    stamp = path.stat()
    return (stamp.st_dev, stamp.st_ino, stamp.st_size, stamp.st_mtime_ns, stamp.st_ctime_ns)


def check_source_stability(sources, stats):
    for label, path in sources.items():
        if _fingerprint(Path(path)) != stats[label]:
            raise ContractError(f"Source {label} changed during package build")


def write_manifest(out, annual_files, source_records, scope, effective, review=None, observed=None):
    """Write only after all annual files have been successfully generated."""
    out = Path(out)
    payload = {
        "schema_version": 1,
        "status": "verified" if review is not None else "legacy",
        "units": "metric_tonnes",
        "scope": scope,
        "source_inputs": source_records,
        "effective_conversions": effective,
        "conversion_review": ({str(item): asdict(record) for item, record in sorted(review.items())}
                              if review is not None else None),
        "conversion_review_sha256": source_records.get("conversion_review", {}).get("sha256"),
        "observed_item_rows": observed,
        "files": {p.relative_to(out).as_posix(): digest_file(p) for p in sorted(annual_files)},
    }
    tmp = out / ".inputs_manifest.json.tmp"
    tmp.write_text(json.dumps(payload, sort_keys=True, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    os.replace(tmp, out / "inputs_manifest.json")
