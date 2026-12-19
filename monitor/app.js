const $=id=>document.getElementById(id)
const years=Array.from({length:meta.end-2001},(_,i)=>2002+i)
const query=new URLSearchParams(location.search)
let crop=query.get('crop')==='wheat'?'wheat':'rice_milled'
let change=query.get('map')==='change'
const get=y=>data[crop+'-'+y+'-'+$('alpha').value]
const annual=y=>get(y).countries.find(r=>r[6]===$('country').value)?.[7]
const shapes=[...document.querySelectorAll('#land g')]
const missing='#c1ced2'
const levelColors=['#fff8dd','#ffe2a2','#fdb458','#f57637','#cd3528','#801435']
const changeColors=['#176070','#469d9c','#a6dad2','#fff9eb','#ffb38b','#ea603b','#982739']
const fmt=n=>n.toLocaleString('en-US')
const pct=x=>x==null?'No data':x>0&&x<.05?'<0.1%':x.toFixed(1)+'%'
const delta=x=>x==null?'No data':(x>0?'+':'')+x.toFixed(1)+' pp'
const mt=x=>x.toFixed(2)+' Mt'
const text=(id,t)=>$(id).textContent=t
function select(id,value){
  if([...$(id).options].some(o=>o.value===String(value))) $(id).value=value
}
for(const y of years){
  $('year').add(new Option(y,y))
  $('ref').add(new Option(y,y))
}
if(meta.latest>meta.end)$('year').add(new Option('Latest stocks · '+meta.latest,meta.latest),0)
select('year',meta.latest)
for(const id of ['alpha','year','ref'])select(id,query.get(id))
for(const row of [...get(meta.end).countries].sort((a,b)=>a[0].localeCompare(b[0])))
  $('country').add(new Option(row[0],row[6]))
select('country',crop==='wheat'?'UKR':'PAK')
select('country',query.get('country'))
$('slider').max=meta.end
text('end',meta.end)
text('date',(Date.now()-Date.parse(meta.checked)>864000000?'Refresh overdue · ':'Checked ')+meta.checked)
$('ticks').innerHTML=Array.from({length:5},(_,i)=>'<span>'+years[Math.round(i*(years.length-1)/4)]+'</span>').join('')
$('sources').innerHTML=['trade','production','stocks'].map(k=>'<a href="'+meta[k].url+'">'+k+' '+meta[k].modified+' (ZIP)</a>').join(' · ')
$('learn').onclick=()=>$('methods').open=true
let values
function render(){
  const year=+$('year').value, net=Math.min(year,meta.end), overlay=year>net
  const d=get(year), wheat=crop==='wheat', ref=+$('ref').value
  const previous=new Map(get(ref).countries.map(r=>[r[6],r[7]]))
  const score=r=>change?(previous.get(r[6])==null||r[7]==null?null:r[7]-previous.get(r[6])):r[7]
  const display=change?delta:pct
  const colors=change?changeColors:levelColors
  const color=x=>{
    if(x==null)return missing
    if(change)return colors[x<=-10?0:x<=-1?1:x<-.05?2:x<.05?3:x<1?4:x<10?5:6]
    return colors[x<.05?0:x<1?1:x<5?2:x<10?3:x<25?4:5]
  }
  for(const [id,on] of [['wheat',wheat],['rice',!wheat],['change',change],['level',!change]])
    $(id).setAttribute('aria-pressed',on)
  $('refLabel').hidden=!change
  $('slider').value=net
  text('period',overlay?'':'· '+net)
  text('latest',overlay?'Latest stocks ✓':'Latest stocks ↗')
  text('headline',wheat?'What if 17 European countries banned wheat exports?':'What if 14 Asian countries banned rice exports?')
  text('basis','One-year ban · '+net+' trade & production · '+year+' opening stocks')
  text('loss',mt(d.loss))
  text('blocked',pct(100*d.blocked/d.exports))
  text('count',d.countries.filter(r=>r[7]>=10).length)
  text('denom','of '+d.countries.filter(r=>r[7]!=null).length+' countries')
  const other=data[(wheat?'rice_milled':'wheat')+'-'+year+'-'+$('alpha').value]
  text('insight','With the same stock assumption, the '+(wheat?'rice':'wheat')+' ban cuts domestic use by at least 10% in '+other.countries.filter(r=>r[7]>=10).length+' countries.')
  text('measure',change?`Change in vulnerability: ${year} vs. ${ref} (pp)`:'Domestic use lost')
  text('note',(change?'Orange means greater loss. Teal means less. pp = percentage points. ':'')+
       'Loss is measured against each country’s usual '+(wheat?'wheat':'rice')+' use, including nonfood uses. Mt = million tonnes. Modeled stress test · FAOSTAT and USDA FAS.')
  text('bans','Export bans apply to '+d.bans.join(', ')+'.')
  text('coverage',d.missing+' of 195 stock records are missing and '+d.allocated+' are EU allocations. Baseline export reductions total '+fmt(Math.round(d.correction*1e6))+' tonnes. The latest test pairs '+meta.latest+' stock estimates with '+meta.end+' trade. Historical points match market and calendar years by number.')
  values=new Map(d.countries.map(r=>[r[6],{row:r,x:score(r)}]))
  let active
  for(const g of shapes){
    const id=g.dataset.id
    g.style.fill=color(values.get(id)?.x)
    g.classList.toggle('active',id===$('country').value)
    if(id===$('country').value)active=g
  }
  if(active)$('land').append(active)
  const labels=change?['≤−10','−10 to −1','−1 to −0.05','≈0','+0.05 to 1','+1 to 10','≥+10']:['<0.05%','0.05–1%','1–5%','5–10%','10–25%','≥25%']
  $('legend').innerHTML=[...labels,'No data'].map((l,i)=>'<span><i style="background:'+(colors[i]||missing)+'"></i>'+l+'</span>').join('')
  const {row:r,x}=values.get($('country').value)
  text('score',display(x))
  text('detail',change?pct(previous.get(r[6]))+' → '+pct(r[7])+' lost':fmt(r[1])+' of '+fmt(r[3])+' tonnes lost')
  text('stock',r[5]==='missing_psd_row'?'Stocks missing · assumed zero':fmt(r[4])+' t opening stocks'+(r[5]==='eu_apportioned'?' · EU allocation':''))
  const series=years.map(annual), top=Math.max(1,...series)
  const peak=Math.max(...series.filter(v=>v!=null))
  text('peak',peak>0?'Peak loss '+pct(peak)+' · '+years[series.indexOf(peak)]:(peak===0?'No loss':'No data'))
  $('trend').innerHTML=series.map((v,i)=>{
    const h=55*v/top,w=300/series.length
    return '<rect x="'+(i*w+1)+'" y="'+(64-h)+'" width="'+(w-2)+'" height="'+(v==null?0:Math.max(h,1))+'" fill="'+(years[i]===year?'#d65528':'#43887b')+'"><title>'+years[i]+' · '+pct(v)+'</title></rect>'
  }).join('')
  $('trend').setAttribute('aria-label',r[0]+' annual loss. '+series.map((v,i)=>years[i]+' '+pct(v)).join(', '))
  const ranked=[...values.values()].filter(v=>v.x!=null&&(!change||v.x>=.05)).sort((a,b)=>b.x-a.x).slice(0,7)
  text('rankTitle',change?'Largest increases since '+ref:'Largest share lost')
  $('ranking').replaceChildren()
  for(const {row,x} of ranked){
    const button=document.createElement('button')
    button.title=row[0]
    button.className=row===r?'chosen':''
    button.innerHTML='<span></span><i style="width:'+100*x/(ranked[0].x||1)+'%;background:'+color(x)+'"></i><b>'+display(x)+'</b>'
    button.firstChild.textContent=row[0]
    button.onclick=()=>choose(row[6])
    $('ranking').append(button)
  }
  if(!ranked.length)text('ranking','No increases of 0.05 pp or more. Choose another reference year.')
  const params=new URLSearchParams({crop,map:change?'change':'level'})
  for(const id of ['country','alpha','year','ref'])params.set(id,$(id).value)
  history.replaceState(null,'','?'+params)
}
function choose(id){
  select('country',id)
  render()
}
for(const id of ['year','country','alpha','ref'])$(id).onchange=render
$('slider').onclick=$('slider').oninput=()=>{select('year',$('slider').value);render()}
$('latest').onclick=()=>{select('year',meta.latest);render()}
$('rice').onclick=()=>{crop='rice_milled';render()}
$('wheat').onclick=()=>{crop='wheat';render()}
$('change').onclick=()=>{change=true;render()}
$('level').onclick=()=>{change=false;render()}
$('share').onclick=async()=>{
  try{await navigator.clipboard.writeText(location.href);text('share','Copied ✓');setTimeout(()=>text('share','Copy link ↗'),1800)}
  catch{prompt('Copy this view',location.href)}
}
const map=$('map'),tip=$('tip')
let zoom=1,tx=0,ty=0,drag
function move(z,x,y){
  zoom=Math.min(12,Math.max(1,z))
  tx=Math.min(0,Math.max(1000*(1-zoom),x))
  ty=Math.min(0,Math.max(462*(1-zoom),y))
  $('land').setAttribute('transform','translate('+tx+' '+ty+') scale('+zoom+')')
  map.style.touchAction=zoom>1?'none':'pan-y'
  tip.hidden=true
}
function scale(f){move(zoom*f,500+(tx-500)*f,231+(ty-231)*f)}
$('plus').onclick=()=>scale(1.6)
$('minus').onclick=()=>scale(1/1.6)
$('reset').onclick=()=>move(1,0,0)
map.onpointerdown=e=>{
  drag={x:e.clientX,y:e.clientY,tx,ty,id:e.target.closest('g[data-id]')?.dataset.id}
  map.setPointerCapture(e.pointerId)
}
map.onpointermove=e=>{
  if(drag){
    const k=map.getScreenCTM().a
    move(zoom,drag.tx+(e.clientX-drag.x)/k,drag.ty+(e.clientY-drag.y)/k)
    return
  }
  const v=values.get(e.target.closest('g[data-id]')?.dataset.id)
  tip.hidden=!v
  if(!v)return
  tip.textContent=v.row[0]+' · '+pct(v.row[7])+' lost\n'+(change?delta(v.x)+' since '+$('ref').value:fmt(v.row[1])+' tonnes')
  tip.style.left=Math.max(4,Math.min(innerWidth-tip.offsetWidth-8,e.clientX+14))+'px'
  tip.style.top=Math.max(4,e.clientY-tip.offsetHeight-10)+'px'
}
map.onpointerup=e=>{
  if(drag&&values.has(drag.id)&&Math.hypot(e.clientX-drag.x,e.clientY-drag.y)<6){
    choose(drag.id)
    if(innerWidth<=820)$('country').scrollIntoView({block:'center',behavior:'smooth'})
  }
  drag=null
}
map.onpointercancel=()=>{drag=null}
map.onpointerleave=()=>{tip.hidden=true}
render()
