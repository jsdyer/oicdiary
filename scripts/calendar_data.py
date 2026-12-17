"""A reference backfill, separate from the weekly change ledger."""
from datetime import date,timedelta
from pathlib import Path
from hashlib import sha256
import json, re, sys
ROOT=Path(__file__).resolve().parents[1]
KEYS=('id','date','title','summary','department','statute','source_url')
QUARTERS={'2024':[266,581,207,352],'2025':[461,104,132,300]}

def validate(doc):
    date.fromisoformat(doc['checked'])
    rows=doc['records']
    counts={year:[0]*4 for year in QUARTERS}
    seen=set()
    for r in rows:
        d=date.fromisoformat(r['date'])
        pc=r['id']
        if (not re.fullmatch(str(d.year)+r'-[0-9]{4}',pc) or pc in seen or str(d.year) not in counts or
            not (r['title'] or r['summary']) or not all(isinstance(r[k],str) for k in KEYS) or
            not re.fullmatch(r'https://orders-in-council\.canada\.ca/attachment\.php\?attach=\d+&lang=en&pc-number='+pc,r['source_url'])):
            raise ValueError('Order identity, link or approval mismatch '+pc)
        counts[str(d.year)][(d.month-1)//3]+=1
        seen.add(pc)
    if counts!=QUARTERS or counts!=doc['quarters'] or len(rows)!=doc['count'] or doc['digest']!=digest(rows):
        raise ValueError('Order calendar failed reconciliation')
    return doc

def digest(rows):
    return sha256(json.dumps(rows,ensure_ascii=False,separators=(',',':'),sort_keys=True).encode()).hexdigest()

def collect(cache=None):
    rows=[]
    for year,expected in QUARTERS.items():
        for index,count in enumerate(expected):
            start=date(int(year),1+index*3,1)
            last=date(int(year)+(index==3),(start.month+2)%12+1,1)-timedelta(days=1)
            if cache:
                q=json.loads((Path(cache)/(start.isoformat()+'.json')).read_text())
            else:
                from collect import period
                q=period(start.isoformat(),last.isoformat())
            if count<1 or len(q)!=count or any(not start.isoformat()<=r['date']<=last.isoformat() for r in q):
                raise ValueError(f'Review {start} through {last}, returned {len(q)}')
            rows.extend({k:r[k] for k in KEYS} for r in q)
    rows.sort(key=lambda r:(r['date'],r['id']))
    return validate(dict(checked=date.today().isoformat(),quarters=QUARTERS,count=len(rows),digest=digest(rows),records=rows))

if __name__=='__main__':
    obj=collect(*sys.argv[1:])
    (ROOT/'data/calendar.json').write_text(json.dumps(obj,ensure_ascii=False,separators=(',',':'))+'\n')
