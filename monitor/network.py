"""Match annual source coverage and create the latest stocks overlay."""
from prepare import base, f, lookup, names, codes, areas, crops, log, pd, np, json

prod = pd.read_csv(base/'production.csv')
edges = pd.read_csv(base/'trade.csv')
psd = f.read_psd(base/'stocks.zip',2002,2100,names,codes,log,strict=True)
stocks = psd[psd.attribute=='Beginning Stocks']
assert not stocks.dropna(subset=['iso3']).duplicated(['crop','year','iso3']).any()
def common(frame):
    return set.intersection(*(set(frame.loc[frame.crop==c,'year']) for c in crops))
latest = max(common(stocks))
end = max(common(prod) & common(edges) & common(stocks))
assert end >= 2024 and latest >= 2026
years = list(range(2002,end+1))
assert set(years) <= common(prod) & common(edges) & common(stocks)
shares = f.shares_by_crop(prod,log)
prod = f.split_all_production(prod,shares)
prod['iso3'] = prod.fao.map(areas)
p = prod.groupby(['crop','iso3','year'],as_index=False).mt.sum()
trade = f.net_reexports(f.map_edges(f.split_all_edges(edges,shares),areas,log),True,log)
production = f.balanced_production(p,lookup,{c:years for c in f.PRIMARY_ITEM},2002,end,f.PRIMARY_FACTOR_BY_ITEM)
# Use the network's production weights for EU stocks, including the overlay.
if latest>end:
    p = pd.concat([p[p.year<=end],p[p.year==end].assign(year=latest)])
eu = [names[x] for x in f.EU_MEMBER_NAMES if x!='United Kingdom']+['MLT']
periods = sorted(set(years+[latest]))
uk = set(stocks[stocks.iso3=='GBR'].year)
res = pd.concat([f.build_reserves(psd,p,lookup,members,period,log)
                 for members,period in [(eu,[y for y in periods if y in uk]),
                                        (eu+['GBR'],[y for y in periods if y not in uk])] if period])
for crop in crops:
    for kind,table in [('production',production),('bilateral_trade',trade),('reserves',res)]:
        part = table[table.crop==crop]
        part.to_csv(base/f'{crop}_{kind}.csv',index=False)
    for y in periods:
        t = trade[(trade.crop==crop)&(trade.year==min(y,end))]
        s = res[(res.crop==crop)&(res.year==y)]
        a = production[(production.crop==crop)&(production.year==min(y,end))]
        assert len(a)==len(s)==195 and s.iso3.is_unique
        assert s.beginning_stocks_mt.count()>=90 and s.beginning_stocks_mt.sum()>50e6,(crop,y)
        assert t.trade_mt_net.sum()>10e6 and len(t)>500 and a.production_mt.sum()>250e6
        for vals in [t.trade_mt_net,a.production_mt,s.beginning_stocks_mt.dropna()]:
            assert np.isfinite(vals).all() and vals.min()>=0
        if y in (end,latest):
            print(crop,y,len(t),s.psd_status.value_counts().to_dict(),s.beginning_stocks_mt.sum())
print(log[-6:])
(base/'years.txt').write_text(f'{end} {latest}\n')
