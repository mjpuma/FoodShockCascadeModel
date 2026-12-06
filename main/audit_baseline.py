#!/usr/bin/env python3
"""Trace FSC baseline deficits before simulation, without changing any inputs."""
import argparse
from pathlib import Path

import numpy as np
import pandas as pd

TOLERANCE_MT = 1.0  # Match the annual R runner's allowance for input rounding.
KEY = ["crop", "year", "iso3"]
QUANTITIES = ["production_mt", "imports_reported_mt", "exports_reported_mt",
              "imports_net_mt", "exports_net_mt"]


def baseline_deficits(production, trade):
    """Return country-years that fail on the exact trade basis used by FSC.

    Reported (before hub netting) quantities are diagnostic only. A positive
    reported residual does not override a negative modeled residual.
    """
    if production.duplicated(KEY).any():
        raise ValueError("Duplicate crop/year/country baseline production")
    if trade.duplicated(["crop", "year", "exporter_iso3", "importer_iso3"]).any():
        raise ValueError("Duplicate crop/year/bilateral trade")
    if (trade["exporter_iso3"] == trade["importer_iso3"]).any():
        raise ValueError("Self-trade is not valid in the baseline")
    for frame, fields in ((production, ["production_mt"]), (trade, ["trade_mt_reported", "trade_mt_net"])):
        values = frame[fields].to_numpy(dtype=float)
        if not np.isfinite(values).all() or (values < 0).any():
            raise ValueError("Baseline production and trade must be finite and nonnegative")
    for side, direction in (("importer", "imports"), ("exporter", "exports")):
        country = f"{side}_iso3"
        sums = (trade.groupby(["crop", "year", country], as_index=False)
                [["trade_mt_reported", "trade_mt_net"]].sum()
                .rename(columns={country: "iso3", "trade_mt_reported": f"{direction}_reported_mt",
                                 "trade_mt_net": f"{direction}_net_mt"}))
        production = production.merge(sums, on=KEY, how="outer", validate="one_to_one")
    if production["production_mt"].isna().any():
        missing = production.loc[production["production_mt"].isna(), KEY]
        raise ValueError(f"{len(missing)} trade crop/year/country keys lack production rows: "
                         f"{list(missing.head(5).itertuples(index=False, name=None))}")
    balance = production[KEY + QUANTITIES].copy()
    balance[QUANTITIES] = balance[QUANTITIES].fillna(0)
    for basis in ("reported", "net"):
        balance[f"implied_use_{basis}_mt"] = (balance["production_mt"] + balance[f"imports_{basis}_mt"]
                                              - balance[f"exports_{basis}_mt"])
    if not np.isfinite(balance.select_dtypes("number")).all().all():
        raise ValueError("Non-finite quantities after baseline aggregation")
    deficits = balance.loc[balance["implied_use_net_mt"] < -TOLERANCE_MT].copy()
    deficits["below_threshold_before_netting"] = deficits["implied_use_reported_mt"] < -TOLERANCE_MT
    return deficits.sort_values(["implied_use_net_mt", *KEY])


def write_audit(deficits, target):
    # Exclusive create: do not overwrite a prior diagnostic or an input.
    with target.open("x", encoding="utf-8", newline="") as handle:
        deficits.to_csv(handle, index=False)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("network_dir", type=Path)
    parser.add_argument("output_csv", type=Path)
    parser.add_argument("--year-start", type=int, default=2002)
    parser.add_argument("--year-end", type=int, default=2024)
    parser.add_argument("--crops", nargs="+", choices=("wheat", "maize", "rice_milled", "soybean"),
                        default=["wheat", "maize", "rice_milled"])
    args = parser.parse_args()
    if args.year_start > args.year_end:
        parser.error("year-start must not follow year-end")
    frames = []
    for kind in ("production", "bilateral_trade"):
        parts = []
        for crop in args.crops:
            name = f"{crop}_{kind}_{args.year_start}_{args.year_end}_mt.csv"
            frame = pd.read_csv(args.network_dir / name, keep_default_na=False)
            frame["crop"] = crop
            parts.append(frame)
        frames.append(pd.concat(parts, ignore_index=True))
    deficits = baseline_deficits(*frames)
    write_audit(deficits, args.output_csv)
    print(f"{len(deficits)} country/crop/years below -{TOLERANCE_MT:g} metric tons "
          f"across {len(deficits[['crop', 'year']].drop_duplicates())} crop-years; {args.output_csv}")
    return 1 if len(deficits) else 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (ValueError, OSError) as exc:
        raise SystemExit(f"Baseline audit error: {exc}") from exc
