from common import ROOT,save
import source,json,argparse,datetime,concurrent.futures,time,requests
from urllib.parse import urlencode, urlsplit, parse_qs, urljoin

def read_page(url, *, opener, data=None):
 # Avoid one TCP/TLS handshake per results page. A full year has hundreds.
 for attempt in range(3):
  try:
   with opener.request('GET' if data is None else 'POST',url,data=data,
                       headers={'Content-Type':'application/x-www-form-urlencoded'} if data else {},
                       timeout=(12,50),stream=True,allow_redirects=False) as response:
    if data and response.status_code in (302,303):
     target=urljoin(url,response.headers.get('Location',''))
     if not target.startswith(source.PCO+'results.php?'):raise ValueError('Unexpected PCO search redirect')
     response.close()
     break
    response.raise_for_status()
    if response.status_code!=200:raise ValueError('Unexpected PCO response')
    result=bytearray()
    for chunk in response.iter_content(65536):
     if len(result)+len(chunk)>12_000_000:raise ValueError('Oversize PCO page')
     result.extend(chunk)
    return bytes(result)
  except (requests.Timeout,requests.ConnectionError,requests.exceptions.ChunkedEncodingError):
   if attempt==2:raise
   time.sleep(2**attempt)
 return read_page(target,opener=opener)

def period(start,end):
 with requests.Session() as session:
  session.headers.update({'User-Agent':source.UA})
  return quarter_pages(start,end,session)

def quarter_pages(start,end,opener):
 # Start the ordinary search session before submitting the filters. A cold
 # POST can hang, and paging without this session can lose the date filter.
 form=source.PCO+'index.php?lang=en'
 doc=source.tree(read_page(form,opener=opener))
 if not doc.xpath('//form[.//input[@name="fromDate"] and .//input[@name="toDate"] and .//input[@name="searchList"]]'):
  raise ValueError('PCO search form unavailable')
 payload=urlencode({'pcNumber':'','fromDate':start,'toDate':end,'keywords':'','department':'','act':'','chapterNumber':'','chapterYear':'','billNumber':'','foa':'na','leaveBlank':'','searchList':'Search / List'}).encode()
 raw=read_page(form,opener=opener,data=payload)
 rows,nexturl=source.parse_pco(raw)
 seen=set()
 if not rows:raise ValueError('No PCO records returned for '+start+' through '+end)
 while nexturl:
  link=urlsplit(nexturl)
  if (not nexturl.startswith(source.PCO+'results.php?') or link.fragment or
      parse_qs(link.query).get('pageNum') != [str(len(seen)+2)] or nexturl in seen or len(seen)>500):
   raise ValueError('Invalid source pagination')
  seen.add(nexturl);time.sleep(.3);part,nexturl=source.parse_pco(read_page(nexturl,opener=opener))
  if not part:raise ValueError('Unexpected empty results page')
  rows+=part
 if any(not start<=r['date']<=end for r in rows):raise ValueError('Source ignored date range')
 print(f'Checked {start} through {end}, {len(seen)+1} pages and {len(rows)} orders',flush=True)
 return rows

def verify_coverage(previous, rows, start, end):
 # Re-query prior quarters for retroactive publications. Reject a truncated
 # search even if the other three quarters alone look large enough.
 for quarter in range(4):
  def size(records):
   return sum(1 for r in records if start<=r['date']<=end and (int(r['date'][5:7])-1)//3==quarter)
  old,new=size(previous),size(rows)
  if old and (not new or (old>=10 and 5*new<=4*old)):
   raise ValueError(f'PCO quarter {quarter+1} fell from {old} to {new}. Review before replacing the archive.')


def main():
 p=argparse.ArgumentParser();p.add_argument('--seed',action='store_true');a=p.parse_args();today=datetime.date.today();start=f'{today.year}-01-01';end=today.isoformat()
 if a.seed:
  d=json.loads((source.ROOT/'oicdiary.json').read_text());rows=d['rows'];start=d['from'];end=d['through']
 else:
  periods=[]
  for month in [1,4,7,10]:
   begin=datetime.date(today.year,month,1)
   if begin>today:continue
   finish=min(today,datetime.date(today.year+1,1,1)-datetime.timedelta(days=1) if month==10 else datetime.date(today.year,month+3,1)-datetime.timedelta(days=1));periods.append((begin.isoformat(),finish.isoformat()))
  with concurrent.futures.ThreadPoolExecutor(2) as pool:rows=[r for group in pool.map(lambda p:period(*p),periods) for r in group]
  current=ROOT/'data/current.json'
  if current.exists():verify_coverage(json.loads(current.read_text())['records'],rows,start,end)
 if len({r['id'] for r in rows})!=len(rows):raise ValueError('Duplicate order IDs')
 for r in rows:r['order']=r['id'];r['year']=r['date'][:4]
 rows.sort(key=lambda r:(r['date'],r['id']),reverse=True)
 save(rows,sources=[{'label':'Privy Council Office public search','url':source.PCO},{'label':'About Orders in Council','url':'https://www.canada.ca/en/privy-council/services/orders-in-council.html'}],coverage=f'All returned orders approved {start} through {end} · official database also covers earlier years',warnings=['A newly observed order may have an earlier approval date. Some orders are withheld under statutory restrictions.','Collector version 2 follows numbered tail pages even where the source omits its Next link. Additions versus version 1 can reflect expanded extraction coverage.'],extra={'collector_version':2})
if __name__=='__main__':main()
