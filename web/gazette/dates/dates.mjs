const $ = id => document.getElementById(id);
const rows = JSON.parse($('dataset').textContent);
const headers = [...document.querySelectorAll('#results th')].map(th => th.textContent);
const batch = '2026-11-27';
const size = 40;
function cell(tr, value, url) {
  const td = document.createElement('td');
  td.dataset.label = headers[tr.cells.length];
  if (url) {
    const a = document.createElement('a');
    a.href = url;
    a.textContent = value;
    td.append(a);
  } else td.textContent = value;
  tr.append(td);
  return td;
}
function display(r) {
  const tr = document.createElement('tr');
  cell(tr, r.pc, r.source);
  cell(tr, r.pco);
  cell(tr, r.printed, r.url);
  const n = Math.abs(r.shift);
  const delta = n ? n + (n === 1 ? ' day ' : ' days ') + (r.shift > 0 ? 'later' : 'earlier') : 'Same date';
  if (n) cell(tr,delta).className = 'delta';
  else cell(tr,delta);
  cell(tr, (r.part === 1 ? 'I' : 'II') + ' · ' + r.issue);
  return tr;
}
const modes = {
  all: () => true,
  diff: r => r.shift !== 0,
  equal: r => r.shift === 0,
  fridays: r => new Date(r.pco).getUTCDay() === 5,
  other: r => r.shift !== 0 && r.pco !== batch
};
let selected = [], day = '';
function more() {
  const start = $('orders').childElementCount;
  $('orders').append(...selected.slice(start,start+size).map(display));
  const rendered = $('orders').childElementCount;
  $('more').hidden = rendered >= selected.length;
  const changes = selected.filter(r=>r.shift).length;
  const scope = day ? 'PCO date ' + day + ' · ' : '';
  $('summary').textContent = selected.length ?
    scope + changes + ' differing · ' + rendered + ' of ' + selected.length + ' records shown' :
    'No matching records. Try All matched orders or clear the year.';
}
function filter() {
  const test = modes[$('set').value];
  const q = $('find').value.trim().replace(/^P\.?\s*C\.?\s*/i,'').toLowerCase();
  const year = $('year').value;
  selected = rows.filter(r=>test(r) && (!day || r.pco === day) && r.pco.startsWith(year)
    && [r.pc,r.pco,r.printed,r.issue].some(x=>x.includes(q)));
  $('orders').replaceChildren();
  $('results').hidden = !selected.length;
  more();
}
function restore() {
  const p = new URLSearchParams(location.hash.slice(1));
  const match = p.get('day');
  day = rows.some(r=>r.pco===match) ? match : '';
  $('year').value = ['2024','2025','2026'].includes(p.get('year')) ? p.get('year') : '';
  $('set').value = day ? 'all' : Object.hasOwn(modes,p.get('set')) ? p.get('set') : 'diff';
  $('find').value = p.get('q') || '';
  filter();
  if (day || p.has('year') || p.has('set') || p.has('q')) $('records').focus();
}
function change(event) {
  if (event.target.id !== 'find') day = '';
  const p = new URLSearchParams();
  if (day) p.set('day',day);
  if ($('set').value !== 'diff') p.set('set',$('set').value);
  if ($('year').value) p.set('year',$('year').value);
  if ($('find').value) p.set('q',$('find').value);
  history.replaceState(null,'',p.size ? '#'+p : location.pathname);
  filter();
}
$('more').addEventListener('click',more);
$('find').addEventListener('input',change);
for (const id of ['set','year']) $(id).addEventListener('change',change);
$('search').addEventListener('submit', e=>e.preventDefault());
$('search').addEventListener('reset',e=>{
  e.preventDefault();
  history.replaceState(null,'',location.pathname);
  restore();
});
window.addEventListener('hashchange',restore);
$('search').hidden = false;
restore();
