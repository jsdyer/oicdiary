import {counts, filterRows} from './shared.mjs';

export const topics = [
  ['appointments', 'Who got appointed?', 'appointment'],
  ['disasters', 'Disaster assistance', 'disaster'],
  ['ports', 'Port authorities', 'port authority'],
  ['housing', 'Housing', 'housing'],
  ['rail', 'Railways', 'railway'],
  ['tariffs', 'Tariffs', 'tariff'],
  ['judges', 'Judges', 'judge'],
  ['halifax', 'Halifax', 'Halifax'],
  ['yukon', 'Yukon', 'Yukon'],
  ['regulations', 'Regulations', 'regulations'],
];
export const fields = ['department','statute','month','date'];
export const enrich = rows => rows.map(r => ({...r, month:r.date.slice(0,7)}));

export function selectRows(rows, params) {
  const facets = Object.fromEntries(fields.map(key => [key,params.get(key)]));
  const topic = topics.find(([id]) => id === params.get('topic'));
  const q = [topic?.[2],params.get('q')].filter(Boolean).join(' ');
  return filterRows(rows,{q,facets}).sort((a,b)=>b.date.localeCompare(a.date)||b.order.localeCompare(a.order));
}

export function analyse(rows) {
  return {panels:[
    {title:'Departments',key:'department',items:counts(rows,'department')},
    {title:'Approval months',key:'month',items:counts(enrich(rows),'month').sort((a,b)=>b.label.localeCompare(a.label))},
    {title:'Legal authorities',key:'statute',items:counts(rows.filter(r=>r.statute),'statute')},
  ]};
}
