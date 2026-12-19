const el=id=>document.getElementById(id)
const years=Array.from({length:meta.end-2001},(_,i)=>2002+i)
const fmt=x=>x.toLocaleString('en-US')
const year=el('year')
for(const y of years) year.add(new Option(y,y))
if(meta.latest>meta.end) year.add(new Option('Latest stocks · '+meta.latest,meta.latest),0)
year.value=meta.latest
el('end').textContent=meta.end
const stale=Date.now()-Date.parse(meta.checked)>10*86400000
el('feed').innerHTML='<small>'+(stale?'Refresh overdue · ':'')+'Last successful check '+meta.checked+' UTC · Weekly</small><p><b>FAOSTAT trade & production '+meta.end+' &nbsp; / &nbsp; USDA FAS stocks '+meta.latest+'</b></p><span>Latest test uses estimated opening stocks on the last available trade network. Annual stress tests are conditional scenarios, not forecasts.</span>'
el('sources').innerHTML='Source files last modified: '+['trade','production','stocks'].map(k=>'<a href="'+meta[k].url+'">'+k+' '+meta[k].modified+' (ZIP)</a>').join(' · ')

function render(){
  const crop=el('crop').value
  const get=y=>data[crop+'-'+y+'-'+parseInt(el('alpha').value)]
  const d=get(year.value)
  const network=Math.min(+year.value,meta.end)
  const overlay=network!=year.value
  const ref=get(overlay?meta.end:network-1)
  const delta=ref?d.loss-ref.loss:0
  el('compare').textContent=network+' trade · '+year.value+' stocks. '+(ref?'Domestic use lost is '+(Math.abs(delta)<0.0005?'unchanged':Math.abs(delta).toFixed(3)+' Mt '+(delta>0?'higher':'lower'))+' than '+(overlay?'with '+meta.end+' stocks on the same network.':'in the previous year.'):'First year of coverage.')
  el('coverage').textContent=d.stock_mt.toFixed(1)+' Mt opening stocks across the panel · '+(195-d.missing-d.allocated)+' country records · '+d.allocated+' EU allocations · '+d.missing+' missing'
  el('results').innerHTML='<div class="stats"><div>Exports blocked<strong>'+d.blocked.toFixed(2)+' Mt</strong></div><div>Share of panel trade blocked<strong>'+(100*d.blocked/d.exports).toFixed(1)+'%</strong></div><div class="loss">Domestic use lost<strong>'+d.loss.toFixed(2)+' Mt</strong></div></div>'
  el('event').textContent=(crop==='wheat'?'1816 · Year Without a Summer':'1876–78 · Great Drought')+' · '+d.bans.length+' countries banning exports'
  el('list').textContent=d.bans.join(', ')
  el('adjust').textContent='In '+network+', baseline corrections removed '+fmt(Math.round(d.correction*1e6))+' tonnes from trade. Adjusted exports totaled '+d.exports.toFixed(2)+' million tonnes.'
  const max=Math.ceil(Math.max(...years.map(y=>Math.max(get(y).blocked,get(y).loss)))/4)*4
  el('scale').textContent=max+' Mt'
  el('bars').innerHTML=years.map(y=>{
    const v=get(y)
    const title=y+' · '+v.blocked.toFixed(2)+' Mt blocked, '+v.loss.toFixed(2)+' Mt use lost'
    return '<button title="'+title+'" aria-label="'+title+'" aria-pressed="'+(y==year.value)+'" data-year="'+y+'"><i style="height:'+100*v.blocked/max+'%"></i><i style="height:'+100*v.loss/max+'%"></i></button>'
  }).join('')
  el('ranking').textContent='Country losses · '+year.value+' stocks'
  const matches=d.countries.filter(r=>r[0].toLowerCase().includes(el('filter').value.trim().toLowerCase()))
  el('rows').innerHTML=matches.slice(0,10).map(([name,lost,direct,use,stock,status])=>'<tr><td>'+name+'</td><td>'+(status==='missing_psd_row'?'Missing':fmt(stock)+(status==='eu_apportioned'?'*':''))+'</td><td>'+fmt(direct)+'</td><td class=loss>'+fmt(lost)+'</td><td>'+(use?(100*lost/use).toFixed(1):'—')+'</td></tr>').join('')
  el('count').textContent='Showing '+Math.min(10,matches.length)+' of '+matches.length+' countries ranked by tonnes of domestic use lost.'
}
el('bars').onclick=e=>{
  year.value=e.target.closest('button').dataset.year
  render()
  el('bars').querySelector('[aria-pressed=true]').focus({preventScroll:true})
}
document.querySelectorAll('select').forEach(s=>s.onchange=render)
el('filter').oninput=render
render()
