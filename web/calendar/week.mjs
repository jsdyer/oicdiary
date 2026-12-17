import {calendar,slice} from './model.mjs';
const $=id=>document.getElementById(id);
const el=(tag,text)=>Object.assign(document.createElement(tag),{textContent:text});
const link=(text,href)=>Object.assign(el('a',text),{href});
const params=new URLSearchParams(location.search);
const two=n=>String(n).padStart(2,'0');
const today=()=>{const d=new Date();return two(d.getMonth()+1)+'-'+two(d.getDate())};
const short=d=>new Date(d+'T00:00:00Z').toLocaleDateString('en-CA',{month:'short',day:'numeric',timeZone:'UTC'});
const load=async key=>{const r=await fetch('../data/'+key+'.json');if(!r.ok)throw Error(key);return r.json()};
function choices(id,values,first){
  $(id).add(new Option(first,''));
  [...new Set(values.filter(Boolean))].sort().forEach(v=>$(id).add(new Option(v,v)));
  $(id).value=params.get(id)||'';
  if($(id).selectedIndex===-1)$(id).value='';
}
function setDay(mmdd){
  const [month,day]=mmdd.split('-');
  $('month').value=month;
  if(!$('month').value)$('month').value='01';
  const max=new Date(Date.UTC(2024,Number($('month').value),0)).getUTCDate();
  $('day').replaceChildren();
  for(let i=1;i<=max;i++)$('day').add(new Option(i,two(i)));
  $('day').value=two(Math.max(1,Math.min(max,Number(day)||1)));
  if(!$('day').value)$('day').value='01';
}
function article(r,current){
  const a=el('article','');
  a.append(el('small',r.date+' · P.C. '+r.id+' · '+(r.department||'Department unavailable')));
  a.append(el('h3',r.title||r.summary));
  if(r.title&&r.summary&&r.title!==r.summary)a.append(el('p',r.summary));
  a.append(el('p',r.statute||'Authority absent from index'));
  if(/^https:\/\/orders-in-council\.canada\.ca\//.test(r.source_url))a.append(link('Official order ↗',r.source_url));
  if(current)a.append(' · ',link('Read in the diary','../#order='+encodeURIComponent(r.id)));
  return a;
}
async function main(){
  const [back,latest]=await Promise.all([load('calendar'),load('current')]);
  const sets=calendar(back,latest),all=sets.flatMap(s=>s.rows);
  let active=params.get('year');
  $('coverage').textContent='Full calendar years '+Object.keys(back.quarters).join(' and ')+' checked '+back.checked+'. Latest collection covers January 1 through '+sets[0].end+'.';
  for(let i=1;i<=12;i++)$('month').add(new Option(short('2024-'+two(i)+'-01').replace(/[\d\s]/g,''),two(i)));
  setDay(params.get('start')||today());
  choices('dept',all.flatMap(r=>r.department.split(/,\s*/)),'All departments');
  choices('act',all.map(r=>r.statute),'All legal authorities');
  $('query').value=params.get('q')||'';
  function render(){
    const start=$('month').value+'-'+$('day').value;
    const dept=$('dept').value,act=$('act').value,q=$('query').value;
    const views=sets.map(s=>({...s,...slice(s,start,dept,act,q)}));
    const selected=views.find(s=>s.year===active&&s.rows)||views.find(s=>s.rows?.length)||views.find(s=>s.rows);
    active=selected?.year;
    const max=Math.max(1,...views.map(s=>s.rows?.length||0));
    $('years').replaceChildren();
    $('status').textContent='Approvals starting '+short('2024-'+start)+' · '+views.filter(s=>s.rows?.length).length+' years with matches';
    for(const s of views){
      const b=el('button','');b.disabled=!s.rows;
      b.setAttribute('aria-pressed',String(active===s.year));
      b.append(el('strong',s.year),s.rows?s.rows.length+' matching · '+short(s.period[0])+' – '+short(s.partial?s.end:s.period[1])+(s.partial?' (partial)':''):s.period?'Outside coverage':'No February 29');
      const line=el('span','');line.style.width=(s.rows?.length||0)*100/max+'%';b.append(line);
      b.onclick=()=>{active=s.year;render();$('results').querySelector('h2').focus({preventScroll:true});$('results').scrollIntoView({block:'nearest'})};
      $('years').append(b);
    }
    const root=$('results');root.replaceChildren();
    if(selected){
      const h=el('h2',active+' decisions');h.tabIndex=-1;root.append(h);
      if(!selected.rows.length)root.append(el('p','No matching public decisions here. Try a different year or clear the filters.'));
      for(const r of selected.rows)root.append(article(r,selected.current));
    }
    const next=new URLSearchParams({start});
    for(const [key,v] of Object.entries({year:active,dept,act,q}))if(v)next.set(key,v);
    history.replaceState(null,'','?'+next);
  }
  $('filters').hidden=false;
  $('filters').oninput=e=>{
    if(e.target.id==='month')setDay($('month').value+'-'+$('day').value);
    if(e.target.id!=='query'||!$('query').value)active=null;
    render();
  };
  $('query').oninput=()=>{active=null};
  $('filters').onsubmit=e=>e.preventDefault();
  $('today').onclick=()=>{setDay(today());active=null;render()};
  $('filters').onreset=e=>{e.preventDefault();for(const id of ['dept','act','query'])$(id).value='';active=null;render()};
  render();
}
main().catch(()=>{$('status').textContent='The calendar could not be verified. Reload the page or open the original index below.'});
