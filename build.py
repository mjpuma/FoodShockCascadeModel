# python3 site/build.py after Rscript site/run.R
import csv,json
from pathlib import Path
root=Path(__file__).parent
data={}
with (root/'results.csv').open() as file:
    for r in csv.DictReader(file):
        key=f"{r['crop']}-{r['year']}-{int(float(r['alpha'])*100)}"
        d=data.setdefault(key,dict(bans=[],countries=[]))
        assert r['converged']=='TRUE' and float(r['gap'])<=1
        if r['ban']=='TRUE': d['bans'].append(r['country'])
        for k in ['blocked','exports','correction','loss','final_exports','direct']:
            d[k]=d.get(k,0)+float(r[k])/1e6
        d['countries'].append([r['country'],round(float(r['loss'])),round(float(r['direct'])),round(float(r['use']))])
assert len(data)==138
for key,d in data.items():
    assert len(d['countries'])==195 and abs(d['blocked']-d['direct'])<1e-6
    d['countries'].sort(key=lambda x:-x[1])
    if '2024' in key: print(key,d['blocked'],d['exports'],d['loss'],d['countries'][:2])
(root/'data.js').write_text('const data='+json.dumps(data,separators=(',',':'))+';')
