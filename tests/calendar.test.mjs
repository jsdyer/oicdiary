import test from 'node:test';
import assert from 'node:assert/strict';
import {windowFor,calendar,slice} from '../web/calendar/model.mjs';
import fs from 'node:fs';
const read=k=>JSON.parse(fs.readFileSync(new URL('../data/'+k+'.json',import.meta.url)));
test('leap dates, partial weeks, unobserved and genuinely empty periods stay distinct',()=>{
 assert.equal(windowFor(2025,'02-29'),null);
 assert.deepEqual(windowFor(2024,'02-29'),['2024-02-29','2024-03-06']);
 assert.deepEqual(windowFor(2024,'12-28'),['2024-12-28','2024-12-31']);
 const set={year:'2026',end:'2026-12-14',rows:[]};
 assert.equal(slice(set,'12-15','','','').rows,null);
 assert.equal(slice(set,'12-13','','','').partial,true);
 assert.deepEqual(slice(set,'12-01','','','').rows,[]);
});
test('one Jasper decision matches two departments independently',()=>{
 const sets=calendar(read('calendar'),read('current'));
 const school=sets.find(s=>s.year==='2024');
 for(const dept of ['ECCC','TB'])assert.deepEqual(slice(school,'09-24',dept,'Financial Administration Act','Jasper').rows.map(r=>r.id),['2024-1068']);
 assert.equal(slice(school,'09-24','EC','','Jasper').rows.length,0);
});
