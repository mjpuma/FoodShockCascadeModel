"""Build annual networks directly from downloaded FAO and FAS archives."""
from pathlib import Path
import sys, zipfile, json
import pandas as pd
import numpy as np
sys.path.insert(0, 'main')
import export_inputs as f

base = Path('inputs/monitor')
lookup = pd.read_csv('outputs/export_for_partners/country_lookup_ISO3_FAO.csv')
names = dict(zip(lookup.country_name,lookup.iso3))
codes = dict(zip(lookup.psd_code,lookup.iso3))
areas = dict(zip(lookup.fao_code,lookup.iso3))
log = []
crops = ['wheat','rice_milled']
factors, mapping = f.load_trade_factors('ancillary/mass_equivalent_factors.csv')
if __name__ == "__main__":
    for kind, reader in [('trade',f.read_trade),('production',f.read_production)]:
        with zipfile.ZipFile(base/(kind+'.zip')) as z:
            member, = [s for s in z.namelist() if s.endswith('(Normalized).csv')]
            with z.open(member) as stream:
                frame, years = reader(stream,factors,mapping,2002,2100,log)
                frame.to_csv(base/(kind+'.csv'),index=False)
        print(kind, years, flush=True)
