"""Build the reviewed historical comparison offline, independently of live editions."""
from collections import Counter
from datetime import date
import csv
import gzip
import json
import re
from urllib.parse import urlsplit

FROZEN = 'archive/2026-12/20261221T182023Z-eec83994fdd7.json.gz'
CLUSTER = '2026-11-27'
REASONS = {'duplicate':'Number used twice', 'outside':'Earlier order year',
           'missing':'Absent from PCO capture', 'bilingual':'English and French numbers differ'}


def shift(row):
    return (date.fromisoformat(row['printed']) - date.fromisoformat(row['pco'])).days


def expected_counts(rows):
    return Counter((r['pco'][:4], bool(shift(r))) for r in rows)


def check(data, stage):
    rows = data['rows']
    if data['checked'] != '2026-12-23' or data['issues'] != {
        '1':{'2024':62, '2025':67, '2026':61}, '2':{'2024':29, '2025':32, '2026':27}
    }:
        raise ValueError('Review Gazette issue coverage')
    if Counter(r['reason'] for r in data['excluded']) != {'outside':7, 'duplicate':2, 'missing':1, 'bilingual':1}:
        raise ValueError('Review exclusions')
    with gzip.open(stage/FROZEN, 'rt') as f:
        capture = json.load(f)['records']
    older = json.loads((stage/'data/calendar.json').read_text())['records']
    pco = {r['id']:r for r in older + capture}
    for r in [*rows, *data['excluded']]:
        url = urlsplit(r['url'])
        day = date.fromisoformat(r['issue'])
        if not (date(2024,1,1) <= day <= date.fromisoformat(data['checked'])
                and url.scheme == 'https' and url.netloc in ('gazette.gc.ca','www.gazette.gc.ca')
                and url.path.startswith(f'/rp-pr/p{r["part"]}/{day.year}/{day}')
                and re.fullmatch(r'\d{4}-\d{4}', r['pc']) and r['part'] in (1,2)
                and date.fromisoformat(r['printed']) <= day):
            raise ValueError('Check Gazette source for '+r['pc'])
        if r['part']==2 and not re.fullmatch(r'page=[1-9]\d*',url.fragment):
            raise ValueError('Expected a PDF page')
    seen = {r['pc'] for r in data['excluded']}
    for r in rows:
        k = r['pc']
        if (k in seen or k not in pco or r['pco'] != pco[k]['date'] or r['source'] != pco[k]['source_url']
                or not r['source'].startswith('https://orders-in-council.canada.ca/attachment.php?')
                or r['pco'] > r['issue']):
            raise ValueError('Review PCO identity or date for '+k)
        seen.add(k)
    different = [r for r in rows if shift(r)]
    batch = [r for r in rows if r['pco'] == CLUSTER]
    if (expected_counts(rows) != {('2024',False):253,('2024',True):1,('2025',False):285,
                                  ('2025',True):4,('2026',False):219,('2026',True):14}
            or Counter(shift(r) for r in different) != {-28:1,-7:1,1:3,3:14}
            or {r['pc'] for r in batch} != {f'2026-{i}' for i in range(1165,1179)}
            or not all(shift(r)==3 for r in batch)
            or Counter(r['issue'] for r in batch) != {'2026-12-02':2, '2026-12-16':12}
            or len({r['pco'] for r in rows})!=167
            or len({r['pco'] for r in different})!=6
            or sum(date.fromisoformat(r['pco']).weekday()==4 for r in rows)!=362
            or any(shift(r) and date.fromisoformat(r['pco']).weekday()==4 for r in rows if r not in batch)
            or Counter(r['part'] for r in rows)!={1:23,2:753}):
        raise ValueError('Historical study totals changed. Review sources and narrative together.')


def render_study(stage):
    data = json.loads((stage/'data/gazette-dates.json').read_text())
    check(data, stage)
    dest = stage/'gazette/dates'
    rows = sorted(data['rows'], key=lambda r:r['pc'], reverse=True)
    with (dest/'orders.csv').open('w',encoding='utf-8-sig',newline='') as stream:
        writer = csv.writer(stream)
        writer.writerow(['pc_number','pco_date_made','gazette_pc_date','gazette_minus_pco_days',
                         'gazette_part','issue_date','pco_url','gazette_url'])
        for r in rows:
            writer.writerow([r['pc'],r['pco'],r['printed'],shift(r),r['part'],r['issue'],r['source'],r['url']])
    with (dest/'excluded.csv').open('w',encoding='utf-8-sig',newline='') as stream:
        writer = csv.writer(stream)
        writer.writerow(['pc_number','gazette_pc_date','gazette_part','issue_date','reason','gazette_url'])
        for r in data['excluded']:
            writer.writerow([r['pc'],r['printed'],r['part'],r['issue'],REASONS[r['reason']],r['url']])
    page = dest/'index.html'
    groups = []
    for d in sorted({r['pco'] for r in rows if shift(r)},reverse=True):
        same_day = [r for r in rows if r['pco']==d]
        diff = [r for r in same_day if shift(r)]
        spans = {shift(r) for r in diff}
        if len(spans)!=1:
            raise ValueError('Review date group')
        delta = spans.pop()
        direction = 'later' if delta>0 else 'earlier'
        caption = f'{abs(delta)} day{"s" if abs(delta)>1 else ""} {direction}'
        label = date.fromisoformat(d).strftime('%b %d, %Y').replace(' 0',' ')
        marks = ''.join('<i></i>' if i < len(diff) else '<b></b>' for i in range(len(same_day)))
        groups.append(f'<a href="#day={d}" data-day="{d}"><strong>{label}</strong>'
                      f'<span class="cells" aria-hidden="true">{marks}</span>'
                      f'<span>{len(diff)} of {len(same_day)} differ</span><span>{caption}</span></a>')
    items = [{**r,'shift':shift(r)} for r in rows]
    contents = page.read_text().replace('@@GROUPS@@',''.join(groups))
    page.write_text(contents.replace('@@ROWS@@',json.dumps(items,separators=(',',':')).replace('<',r'\u003c')))
