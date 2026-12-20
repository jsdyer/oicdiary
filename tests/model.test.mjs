import test from 'node:test';import assert from 'node:assert/strict';
import {analyse} from '../web/model.mjs';
test('approval grouping uses the order date, not capture time',()=>{const a=analyse([{department:'X',statute:'Act',date:'2026-01-01',captured_at:'2026-03-01'}]);assert.equal(a.panels[1].items[0].label,'2026-01');});
import {enrich,selectRows} from '../web/model.mjs';
const records=enrich([
  {order:'1',date:'2026-01-01',department:'A',statute:'Act',summary:'Yukon disaster'},
  {order:'2',date:'2026-02-02',department:'B',statute:'Act',summary:'Flood disaster'},
  {order:'3',date:'2026-02-02',department:'A',statute:'Other',summary:'Appointment'},
]);
const ids=s=>selectRows(records,new URLSearchParams(s)).map(r=>r.order);
test('topics combine with words, authority, date and department',()=>{
  assert.deepEqual(ids('topic=disasters&statute=Act'),['2','1']);
  assert.deepEqual(ids('topic=disasters&q=YUKON'),['1']);
  assert.deepEqual(ids('date=2026-02-02&department=A'),['3']);
  assert.deepEqual(ids('month=2026-02&topic=disasters'),['2']);
  assert.deepEqual(ids('topic=appointments&department=B'),[]);
});
import {readFileSync} from 'node:fs';
import {gunzipSync} from 'node:zlib';
test('all worked examples resolve in their pinned archive with matching official links',()=>{
  const read=path=>readFileSync(new URL('../'+path,import.meta.url));
  const index=JSON.parse(read('data/history.json'));
  const guide=read('web/examples/index.html').toString();
  const links=[...guide.matchAll(/href="\.\.\/#([^"]+)">[^<]+<\/a> · <a href="([^"]+)"/g)];
  assert.equal(links.length,6);
  for (const [,fragment,official] of links) {
    const p=new URLSearchParams(fragment.replaceAll('&amp;','&'));
    const entry=index.find(h=>h.captured_at===p.get('at'));
    const rows=JSON.parse(gunzipSync(read(entry.file))).records;
    assert.equal(rows.find(r=>r.order===p.get('order')).source_url,official.replaceAll('&amp;','&'));
  }
});

import {approvalMonths} from '../web/model.mjs';
test('diary tabs retain non-date filters and distinguish uncovered months from zero hits',()=>{
  const scope = 'All returned orders approved 2026-01-01 through 2026-03-04';
  const q = new URLSearchParams('department=A&date=2026-01-01&month=2026-01&topic=disasters');
  const book = approvalMonths(records,q,scope);
  assert.equal(book.end,'2026-03-04');
  assert.equal(book.months.length,12);
  assert.deepEqual(book.months.slice(0,4).map(m => m.count),[1,0,0,null]);
  assert.equal(q.get('date'),'2026-01-01');
  q.delete('topic');
  assert.deepEqual(approvalMonths(records,q,scope).months.slice(0,4).map(m => m.count),[1,1,0,null]);
  assert.equal(approvalMonths(records,q,'unknown dates'),null);
});
