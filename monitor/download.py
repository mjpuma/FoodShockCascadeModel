"""Stream fresh snapshots. Never reuse a previous release on download failure."""
import hashlib, json, subprocess, datetime, zipfile
from pathlib import Path
from email.parser import Parser
from email.utils import parsedate_to_datetime
base = Path('inputs/monitor')
base.mkdir(exist_ok=True,parents=True)
Path('site').mkdir(exist_ok=True)
urls = {
    'trade':'https://bulks-faostat.fao.org/production/Trade_DetailedTradeMatrix_E_All_Data_(Normalized).zip',
    'production':'https://bulks-faostat.fao.org/production/Production_Crops_Livestock_E_All_Data_(Normalized).zip',
    'stocks':'https://apps.fas.usda.gov/psdonline/downloads/psd_grains_pulses_csv.zip',
}
info = {'checked':datetime.datetime.now(datetime.timezone.utc).date().isoformat()}
for name,url in urls.items():
    dest = base/(name+'.zip')
    tmp = base/(name+'.partial')
    headers = base/'headers'
    subprocess.run(['curl','-fsSL','--retry','3','--max-time','900','-D',str(headers),url,'-o',str(tmp)],check=True)
    h = Parser().parsestr(headers.read_text().strip().split('\n\n')[-1].partition('\n')[2])
    digest = hashlib.sha256()
    with tmp.open('rb') as stream:
        for chunk in iter(lambda:stream.read(1048576),b''):
            digest.update(chunk)
    assert zipfile.is_zipfile(tmp)
    tmp.replace(dest)
    info[name] = dict(url=url,modified=parsedate_to_datetime(h['last-modified']).date().isoformat(),sha256=digest.hexdigest())
(base/'sources.json').write_text(json.dumps(info,indent=2))
