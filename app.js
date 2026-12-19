const el=id=>document.getElementById(id)
const years=Array.from({length:23},(_,i)=>2002+i)
const fmt=x=>x.toLocaleString('en-US')
const year=el('year')
for(const y of years) year.add(new Option(y,y))
year.value=2024
function render(){
  const crop=el('crop').value
  const get=y=>data[crop+'-'+y+'-'+parseInt(el('alpha').value)]
  const d=get(year.value)
  el('results').innerHTML='<div class="stats"><div>Exports blocked<strong>'+d.blocked.toFixed(2)+' Mt</strong></div><div>Share of world trade blocked<strong>'+(100*d.blocked/d.exports).toFixed(1)+'%</strong></div><div class="loss">Domestic use lost<strong>'+d.loss.toFixed(2)+' Mt</strong></div></div>'
  el('event').textContent=(crop==='wheat'?'1816 · Year Without a Summer':'1876–78 · Great Drought')+' · '+d.bans.length+' countries banning exports'
  el('list').textContent=d.bans.join(', ')
  el('adjust').textContent='In '+year.value+', baseline corrections removed '+fmt(Math.round(d.correction*1e6))+' tonnes from trade. Adjusted exports totaled '+d.exports.toFixed(2)+' million tonnes.'
  const max=Math.ceil(Math.max(...years.map(y=>Math.max(get(y).blocked,get(y).loss)))/4)*4
  el('scale').textContent=max+' Mt'
  el('bars').innerHTML=years.map(y=>{
    const v=get(y)
    const title=y+' · '+v.blocked.toFixed(2)+' Mt blocked, '+v.loss.toFixed(2)+' Mt use lost'
    return '<button title="'+title+'" aria-label="'+title+'" aria-pressed="'+(y==year.value)+'" data-year="'+y+'"><i style="height:'+100*v.blocked/max+'%"></i><i style="height:'+100*v.loss/max+'%"></i></button>'
  }).join('')
  el('ranking').textContent='Country losses in '+year.value
  const matches=d.countries.filter(r=>r[0].toLowerCase().includes(el('filter').value.trim().toLowerCase()))
  el('rows').innerHTML=matches.slice(0,10).map(([name,lost,direct,use])=>'<tr><td>'+name+'</td><td>'+fmt(direct)+'</td><td class=loss>'+fmt(lost)+'</td><td>'+(use?(100*lost/use).toFixed(1):'—')+'</td></tr>').join('')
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
