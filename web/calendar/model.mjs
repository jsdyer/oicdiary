const fmt=d=>d.toISOString().slice(0,10);
export function windowFor(year,mmdd){
  if(!/^\d{2}-\d{2}$/.test(mmdd))return null;
  const start=year+'-'+mmdd,day=new Date(start+'T00:00:00Z');
  if(!Number.isFinite(day.valueOf())||fmt(day)!==start)return null;
  day.setUTCDate(day.getUTCDate()+6);
  return [start,day.getUTCFullYear()===Number(year)?fmt(day):year+'-12-31'];
}
export function calendar(history,current){
  const sets=Object.keys(history.quarters).map(year=>({year,end:year+'-12-31',rows:history.records.filter(r=>r.date.startsWith(year+'-'))}));
  const cut=current.coverage.match(/approved (\d{4})-01-01 through (\d{4}-\d\d-\d\d)/);
  if(!cut||!cut[2].startsWith(cut[1])||sets.some(s=>s.year===cut[1]))throw Error('Invalid coverage');
  sets.push({year:cut[1],end:cut[2],rows:current.records,current:true});
  return sets.reverse();
}
export function slice(set,mmdd,dept,act,q){
  const period=windowFor(set.year,mmdd);
  if(!period||period[0]>set.end)return {period,rows:null};
  const [start,end]=period,term=q.trim().toLowerCase();
  return {period,partial:end>set.end,rows:set.rows.filter(r=>
    r.date>=start&&r.date<=end&&r.date<=set.end&&
    (!dept||r.department.split(/,\s*/).includes(dept))&&(!act||r.statute===act)&&
    [r.id,r.title,r.summary].some(v=>v.toLowerCase().includes(term))
  ).sort((a,b)=>a.date.localeCompare(b.date)||a.id.localeCompare(b.id))};
}
