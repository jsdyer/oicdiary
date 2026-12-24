import config from './config.mjs';
import {csv} from './shared.mjs';
import {analyse, enrich, fields, selectRows, topics, approvalMonths} from './model.mjs?v=diary';

const $ = id => document.getElementById(id);
function el(tag,text,cls) {
  const node = document.createElement(tag);
  if (text != null) node.textContent = text;
  if (cls) node.className = cls;
  return node;
}
function link(label,href,cls) {
  const a = el('a',label,cls);
  a.href = href;
  return a;
}
const gazette = JSON.parse($('gazette-links')?.textContent || '{}');
const number = n => n.toLocaleString('en-CA');
const labels = {department:'Department code',statute:'Legal authority',month:'Approval month',date:'Approval date'};
const size = 25;
let latest, captures, data, records, visible=[], params, revision=0, active='';
const hash = p => '#' + new URLSearchParams(p).toString();
const capture = () => ({at: data.captured_at});
function change(patch,base=params) {
  const p = new URLSearchParams(base);
  p.delete('order');
  p.delete('page');
  for (const [key,value] of Object.entries(patch)) value ? p.set(key,value) : p.delete(key);
  return hash(p);
}
function move(id) {
  $(id).focus({preventScroll:true});
  $(id).scrollIntoView({block:'start'});
}
function orderLink(r,base=params) {
  const p = new URLSearchParams(base);
  p.set('at',data.captured_at);
  p.set('order',r.order);
  return hash(p);
}
async function read(path) {
  const response = await fetch(path);
  if (!response.ok) throw Error('Capture unavailable');
  if (!path.endsWith('.gz')) return response.json();
  const stream = response.body.pipeThrough(new DecompressionStream('gzip'));
  return new Response(stream).json();
}
function diary() {
  $('archive-count').textContent = number(latest.records.length)+' orders';
  $('archive-date').textContent = 'Collected '+latest.captured_at.slice(0,10)+' · approvals in '+latest.records[0].year;
  for (const h of [...captures].reverse()) {
    $('snapshot').append(new Option(h.captured_at.slice(0,16).replace('T',' ')+' UTC · '+number(h.count),h.captured_at));
    const li = el('li');
    li.append(link(h.captured_at.slice(0,10)+' · Browse orders',hash({at:h.captured_at,browse:'1'})),
      el('span',h.initial?'First capture':h.added+' added · '+h.changed+' changed · '+h.removed+' absent'),
      el('small',number(h.count)+' orders'),link('Download capture','./'+h.file));
    $('history').append(li);
  }
  for (const r of config.related) $('related').append(link(r.label,r.url));
  for (const text of config.method) $('explanation').append(el('p',text));
  for (const key of fields) {
    const label=el('label',labels[key]), select=el('select');
    select.id='filter-'+key;
    select.onchange=()=>{
      const patch = {[key]:select.value};
      if (select.value && key === 'month' && !params.get('date')?.startsWith(select.value)) patch.date='';
      if (select.value && key === 'date' && params.has('month')) patch.month=select.value.slice(0,7);
      location.hash = change(patch);
    };
    label.append(select);
    $('facets').append(label);
  }
}
function setup() {
  records=enrich(data.records);
  $('coverage').textContent=number(records.length)+' public orders · '+data.coverage;
  $('status').textContent='Source checked '+(data.checked_at||data.captured_at).slice(0,16).replace('T',' ')+' UTC';
  $('notices').replaceChildren(...(data.warnings||[]).map(w=>el('p',w)));
  $('sources').replaceChildren(...data.sources.map(s=>{
    const li=el('li'); li.append(link(s.label,s.url)); return li;
  }));
  for (const key of fields) {
    const values=[...new Set(records.map(r=>r[key]).filter(Boolean))].sort();
    if (['month','date'].includes(key)) values.reverse();
    $('filter-'+key).replaceChildren(new Option('All',''),...values.map(v=>new Option(v,v)));
  }
  $('topics').replaceChildren();
  for (const [id,title,words] of topics) {
    const n=selectRows(records,new URLSearchParams({topic:id})).length;
    if (!n) continue;
    const a=link(title+' · '+number(n),change({topic:id},capture()));
    a.title='Matches '+words+' in the selected capture';
    $('topics').append(a);
  }
  const c=data.changes;
  $('changes').replaceChildren();
  if (c && !c.initial && c.examples?.length) {
    $('changes').append(el('h3','Examples from the selected capture comparison'));
    const list=el('ul',null,'changes-list');
    for (const e of c.examples) {
      const r=e.after||e.before, li=el('li',e.kind+' · ');
      li.append(e.after ? link(r.title,orderLink(r,capture())) : link(r.title,r.source_url));
      list.append(li);
    }
    $('changes').append(list);
  }
}
function chart({title,key,items}) {
  const panel=el('section',null,'panel');
  panel.append(el('h3',title+(items.length>12?' · top 12':'')));
  const max=Math.max(1,...items.map(i=>i.value));
  for (const {label,value} of items.slice(0,12)) {
    const a=link('',change({[key]:label}),'bar');
    const track=el('span',null,'bar-track'), fill=el('span',null,'bar-fill');
    fill.style.width=(100*value/max)+'%';
    track.append(fill);
    a.append(el('span',label,'bar-label'),track,el('span',number(value),'bar-value'));
    panel.append(a);
  }
  return panel;
}
const monthNames = ['January','February','March','April','May','June','July','August','September','October','November','December'];
function leaves() {
  const book = approvalMonths(records, params, data.coverage);
  $('months').hidden = !book;
  if (!book) return;
  $('period').textContent = book.year + ' approvals by month';
  $('cutoff').textContent = 'Through ' + book.end;
  const selected = params.get('month');
  $('leaves').replaceChildren(...book.months.map(({key,count},i) => {
    const isActive = key === selected;
    const patch = {month: isActive ? '' : key, date:'', browse:'1', ...capture()};
    const tab = count || isActive ? link('',change(patch)) : el('span');
    const note = count === null ? 'Outside coverage' : number(count) + (count === 1 ? ' order' : ' orders');
    const label = monthNames[i] + ' · ' + note + (isActive ? ' · Clear date filters' : '');
    tab.title = label;
    tab.setAttribute('aria-label', label);
    tab.dataset.month = key;
    if (isActive) tab.setAttribute('aria-current','true');
    tab.append(el('span',monthNames[i].slice(0,3)),el('strong',count === null ? '—' : number(count)));
    return tab;
  }));
}
function detail(r) {
  const out=$('detail');
  out.replaceChildren();
  out.hidden=!params.has('order');
  if (out.hidden) return;
  const back=new URLSearchParams(params);
  back.delete('order');
  back.set('browse','1');
  const index = visible.indexOf(r);
  if (index >= 0) back.set('page',String(1 + Math.floor(index / size)));
  const toolbar = el('div',null,'reader');
  toolbar.append(link('← Return to results',hash(back)));
  if (index >= 0) {
    const step = (label,target,id) => {
      const item = visible[target];
      const p = new URLSearchParams(params);
      p.set('page',String(1 + Math.floor(target / size)));
      const button = item ? link(label,orderLink(item,p)) : el('span',label);
      button.id = id;
      if (item) button.title = item.title;
      return button;
    };
    toolbar.append(step('← Previous',index-1,'prior-order'),
      el('strong',number(index+1)+' of '+number(visible.length)),step('Next →',index+1,'next-order'));
  }
  out.append(toolbar);
  if (!r) {
    out.append(el('p','That order is unavailable in this selection. Clear filters or choose another capture.'));
    return;
  }
  const candidate = gazette[r.order];
  const issue = candidate?.pco === r.date && candidate.at === data.captured_at ? candidate : null;
  const dateLabel = issue && issue.days === null ? 'PCO date' : 'Approved';
  out.append(el('p','P.C. '+r.order+' · '+dateLabel+' '+r.date,'eyebrow'),el('h2',r.title),el('p',r.summary));
  const docs=[...new Set([r.source_url,...(r.attachments||[])].filter(Boolean))];
  const links=el('div',null,'links');
  docs.forEach((url,i)=>links.append(link(i?'Attachment '+(i+1):'Read the official record ↗',url)));
  links.append(link('Link to this order',orderLink(r,capture())));
  out.append(links);
  if (issue) {
    const note = el('p',null,'gazette');
    const timing = issue.days === null
      ? 'Dates differ. PCO lists ' + issue.pco + '. The Gazette prints ' + issue.printed + ' beside the P.C. number.'
      : issue.days + (issue.days===1?' day':' days') + ' from approval to issue.';
    note.append(link(issue.title,issue.url),el('br'),timing + ' Matched by ' + issue.basis + '. ',
      link('Check for corrections','./gazette/#corrections'));
    out.append(note);
  }
  const dl=el('dl');
  for (const [key,label] of Object.entries({...labels,registration:'Registration',bill:'Bill',chapter:'Chapter',chapter_year:'Chapter year'})) {
    if (!r[key] || r[key]==='N/A' || ['month','date'].includes(key)) continue;
    dl.append(el('dt',label),el('dd',r[key]));
  }
  out.append(dl,el('h3','Explore the same capture'),el('p','These links start a fresh selection. A shared date or department alone does not establish a connection.'));
  const related=el('div',null,'links');
  for (const key of ['date','department','statute']) {
    if (!r[key]) continue;
    const n=records.filter(x=>x[key]===r[key]).length;
    related.append(link('Same '+labels[key].toLowerCase()+' · '+n,change({[key]:r[key]},capture())));
  }
  const week = new URLSearchParams({start:r.date.slice(5),year:r.date.slice(0,4)});
  related.append(link('Compare the week starting ' + r.date + ' across years','./calendar/?'+week,'week-link'));
  out.append(related);
}
function render() {
  $('snapshot').value=params.get('at')||'';
  if ($('query').value!==(params.get('q')||'')) $('query').value=params.get('q')||'';
  for (const key of fields) $('filter-'+key).value=params.get(key)||'';
  visible=selectRows(records,params);
  leaves();
  $('query').disabled = false;
  $('show-orders').disabled = false;
  $('show-orders').textContent = 'View ' + number(visible.length) + (visible.length === 1 ? ' order ↓' : ' orders ↓');
  const total=Math.max(1,Math.ceil(visible.length/size));
  const page=Math.max(1,Math.min(total,parseInt(params.get('page'),10)||1));
  const first=(page-1)*size;
  const topic=topics.find(([id])=>id===params.get('topic'));
  const filters=[topic?'Contains “'+topic[2]+'”':'',params.get('q'),...fields.map(k=>params.get(k))].filter(Boolean);
  $('results').textContent=number(visible.length)+' of '+number(records.length)+' orders · '+data.captured_at.slice(0,10)+' capture'+(filters.length?' · '+filters.join(' · '):' · All subjects');
  $('clear').href=change({browse:'1'},new URLSearchParams(params.has('at')?capture():{}));
  const {panels}=analyse(visible);
  $('breakdown').querySelector('summary').textContent='Compare '+panels[0].items.length+' departments, '+panels[1].items.length+' approval months and '+panels[2].items.length+' authority labels';
  $('analysis').replaceChildren(...panels.map(chart));
  $('breakdown').hidden=!visible.length;
  $('rows').replaceChildren();
  for (const r of visible.slice(first,first+size)) {
    const row=el('tr'),cell=el('td');
    cell.append(link(r.title,orderLink(r),'order-link'),el('small',r.summary,'preview'));
    row.append(cell);
    for (const key of ['order','date','department','statute']) {
      const td=el('td'); td.dataset.label=labels[key]||'Order';
      td.append(fields.includes(key)&&r[key]?link(r[key],change({[key]:r[key]})):r[key]||'—');
      row.append(td);
    }
    $('rows').append(row);
  }
  $('empty').hidden=!!visible.length;
  $('previous').disabled=page===1;
  $('next').disabled=page===total;
  $('previous').onclick=()=>location.hash=change({page:String(page-1)});
  $('next').onclick=()=>location.hash=change({page:String(page+1)});
  $('page').textContent='Page '+page+' of '+total;
  $('export').disabled=!visible.length;
  detail(visible.find(r=>r.order===params.get('order')));
}
async function route(scroll=true) {
  const version=++revision;
  const next=new URLSearchParams(location.hash.slice(1));
  const at=next.get('at');
  const entry=captures.find(h=>h.captured_at===at);
  try {
    if (at && !entry) throw Error('Unknown capture');
    const key=at||latest.captured_at;
    if (active!==key) {
      $('status').textContent='Loading saved orders…';
      $('export').disabled=true;
      const raw=key===latest.captured_at?latest:await read('./'+entry.file);
      if (version!==revision) return;
      data=raw;
      setup();
      active=key;
    } else $('status').textContent='Source checked '+(data.checked_at||data.captured_at).slice(0,16).replace('T',' ')+' UTC';
    $('error').hidden=true;
    $('explorer').hidden=false;
    params=next;
    render();
    if (scroll && location.hash.includes('=')) move(params.has('order')?'detail':'selection');
  } catch (e) {
    if (version!==revision) return;
    $('explorer').hidden=true;
    $('error').hidden=false;
    $('status').textContent='This selection could not load.';
    move('error');
    console.error(e);
  }
}
// In-page jumps should keep the shareable selection in the address.
for (const a of document.querySelectorAll('a[href="#explorer"], a[href="#method"], a[href="#history-title"], a[href="#start"]')) {
  a.onclick=e=>{
    if (e.metaKey || e.ctrlKey || e.shiftKey || e.altKey) return;
    e.preventDefault();
    const id=a.hash.slice(1);
    $(id).tabIndex=-1;
    move(id);
  };
}
$('snapshot').onchange=()=>location.hash=hash({at:$('snapshot').value,browse:'1'});
$('show-orders').onclick = () => move('selection');
$('query').onkeydown = e => {
  if (e.key === 'Enter' && !e.isComposing) {
    e.preventDefault();
    move('selection');
  }
};
$('query').oninput=()=>{
  if (!params) return;
  history.replaceState(null,'',change({q:$('query').value}));
  route(false);
};
$('export').onclick=()=>{
  const url=URL.createObjectURL(new Blob([csv(visible,[...config.columns,{key:'summary',label:'Summary'},{key:'source_url',label:'Official record'}])],{type:'text/csv;charset=utf-8'}));
  const a=link('CSV',url);
  a.download='oicdiary-filtered.csv';
  a.click();
  setTimeout(()=>URL.revokeObjectURL(url),1000);
};
try {
  [latest,captures]=await Promise.all([read('./data/current.json'),read('./data/history.json')]);
  diary();
  window.addEventListener('hashchange',()=>{ if (!location.hash || location.hash.includes('=')) route(); });
  await route();
} catch (e) {
  $('status').textContent='The saved index could not load. Reload or open the official database.';
  console.error(e);
}
