"""Validate all runs before making a deployable Pages bundle."""
import csv, json, shutil
from pathlib import Path
base = Path('inputs/monitor')
root = Path('site')
info = json.loads((base/'sources.json').read_text())
end,latest = map(int,(base/'years.txt').read_text().split())
info.update(end=end,latest=latest)
data = {}
with (root/'results.csv').open() as file:
    for r in csv.DictReader(file):
        key = f"{r['crop']}-{r['vintage']}-{int(float(r['alpha'])*100)}"
        d = data.setdefault(key,dict(bans=[],countries=[],missing=0,allocated=0))
        assert r['converged']=='TRUE' and float(r['gap'])<=1
        if r['ban']=='TRUE':
            assert float(r['final_exports'])==0
            d['bans'].append(r['country'])
        for k in ['blocked','exports','correction','loss','final_exports','direct','stock_mt']:
            d[k] = d.get(k,0)+float(r[k])/1e6
        status = r['stock_status']
        d['missing'] += status=='missing_psd_row'
        d['allocated'] += status=='eu_apportioned'
        d['countries'].append([r['country'],round(float(r['loss'])),round(float(r['direct'])),
                               round(float(r['use'])),round(float(r['stock_mt'])),status,r['iso'],
                               100*float(r['loss'])/float(r['use']) if float(r['use'])>=1 else None])
for crop,n in [('wheat',17),('rice_milled',14)]:
    for year in sorted(set(range(2002,end+1))|{latest}):
        for a in (0,50,100):
            d = data[f'{crop}-{year}-{a}']
            assert len(d['bans'])==n and len(set(x[0] for x in d['countries']))==195
            assert abs(d['blocked']-d['direct'])<1e-6 and 0<d['blocked']<d['exports']
            assert 0<=d['loss']<=d['blocked']+.001
            if a==0: assert abs(d['loss']-d['blocked'])<.001
            d['countries'].sort(key=lambda x:-x[1])
            if year in (latest,end) and a==50: print(crop,year,d['loss'],d['blocked'],d['exports'])
(root/'sources.json').write_text(json.dumps(info,indent=2))
(root/'data.js').write_text('const meta='+json.dumps(info)+';const data='+json.dumps(data,separators=(',',':'),allow_nan=False)+';')
import re
shapes = Path('monitor/world.svg').read_text()
ids = set(re.findall(r'data-id="([A-Z]+)"', shapes))
for d in data.values():
    assert {r[6] for r in d['countries']} - ids == {'ANT'}
html = Path('monitor/index.html').read_text().replace('<!-- boundaries -->', shapes)
(root/'index.html').write_text(html)
for name in ('style.css','app.js'):
    shutil.copy(Path('monitor')/name,root/name)
(root/'.nojekyll').touch()
