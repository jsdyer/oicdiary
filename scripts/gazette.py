"""Build a bounded issue index from the Canada Gazette's two official RSS feeds."""
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timezone
from email.utils import parsedate_to_datetime
import gzip
import json
from pathlib import Path
import re
from urllib.parse import urljoin, urlsplit
from urllib.request import Request, urlopen
from xml.etree import ElementTree as ET
from lxml import html

ROOT = Path(__file__).resolve().parents[1]
FEED = 'https://gazette.gc.ca/rss/p{}-eng.xml'
ISSUE_LIMIT = 12
INDEX_LIMIT = 4

def read(url):
    with urlopen(Request(url, headers={'User-Agent':'Mozilla/5.0 (compatible; CoolCode Gazette reader)'}), timeout=35) as response:
        body = response.read()
        return gzip.decompress(body) if body.startswith(b"\x1f\x8b") else body

def issues(part, xml):
    result = {}
    for item in ET.fromstring(xml).findall('./channel/item'):
        url = item.findtext('link', '').strip()
        dest = urlsplit(url)
        if dest.scheme != 'https' or dest.hostname not in {'gazette.gc.ca','www.gazette.gc.ca'} or not dest.path.startswith(f'/rp-pr/p{part}/'):
            continue
        date = parsedate_to_datetime(item.findtext('pubDate')).date().isoformat()
        result[url] = dict(part=part, date=date, title=' '.join(item.findtext('title').split()), url=url)
    if not result:
        raise ValueError(f'Part {part} feed contained no recognized issues')
    return sorted(result.values(), key=lambda i:(i['date'],i['url']), reverse=True)[:ISSUE_LIMIT]

def contents(issue, markup):
    rows = []
    doc = html.fromstring(markup)
    for link in doc.xpath('//main//a[@href]'):
        url = urljoin(issue['url'],link.get('href'))
        parent, filename = url.rsplit('/',1)
        if parent != issue['url'].rsplit('/',1)[0] or not re.fullmatch(r'(?:reg\d+|notice-avis|commis|order-decret|parliament-parlement|misc-divers|sup\d+|(?:sor-dors|si-tr)\d+)-eng\.html', filename):
            continue
        title = ' '.join(link.text_content().split())
        if issue['part'] == 2:
            kind = 'Published instrument'
        else:
            kind = 'Proposed regulation' if re.fullmatch(r'reg\d+-eng\.html',filename) else 'Notice or issue section'
        if title and url not in {r['url'] for r in rows}:
            rows.append(dict(title=title, url=url, kind=kind))
    if not rows:
        raise ValueError('No recognizable contents in '+issue['url'])
    return rows

def comment_deadline(markup):
    """Use the calendar date set by the official consultation form when present."""
    doc = html.fromstring(markup)
    dates = set(doc.xpath('//input[@id="commentclosedateOrcs" or @name="commentclosedateOrcs"]/@value'))
    dates.discard('')
    if not dates:
        return None
    if len(dates) != 1:
        raise ValueError('Conflicting consultation dates')
    value = dates.pop()
    return date.fromisoformat(value).isoformat()


def collect():
    rows = []
    for part in (1,2):
        selected = issues(part,read(FEED.format(part)))
        detailed = [i for i in selected if i['url'].endswith('/index-eng.html')][:INDEX_LIMIT]
        with ThreadPoolExecutor(max_workers=2) as pool:
            for issue, body in zip(detailed,pool.map(read,[i['url'] for i in detailed])):
                issue['contents'] = contents(issue,body)
        proposals = [r for i in detailed for r in i['contents'] if r['kind']=='Proposed regulation']
        with ThreadPoolExecutor(max_workers=2) as pool:
            for item, body in zip(proposals,pool.map(read,[i['url'] for i in proposals])):
                deadline = comment_deadline(body)
                if deadline:
                    item['comment_deadline'] = deadline
        rows.extend(selected)
    snapshot = dict(checked=datetime.now(timezone.utc).date().isoformat(),issues=rows)
    path = ROOT/'data/gazette.json'
    tmp = path.with_suffix('.tmp')
    tmp.write_text(json.dumps(snapshot,ensure_ascii=False,indent=2)+'\n')
    tmp.replace(path)

if __name__ == '__main__':
    collect()
