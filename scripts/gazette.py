"""Collect the Gazette's annual HTML listings independently of the PCO feed."""
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timezone
from functools import partial
import gzip
import json
from pathlib import Path
import re
from http.client import HTTPException
from lxml.etree import ParserError
from urllib.parse import urljoin, urlsplit
from urllib.request import Request, urlopen

from lxml import html
from gazette_issues import DIRECTORY, discover
from gazette_matches import candidates, captures_for_issues, instrument

ROOT = Path(__file__).resolve().parents[1]
ISSUE_LIMIT = 12
INDEX_LIMIT = 4
DOCUMENT = re.compile(r'(?:reg\d+|notice-avis|commis|order-decret|parliament-parlement|misc-divers|sup\d+|(?:sor-dors|si-tr)\d+|errat(?:um|a)(?:-errat(?:a|um))?\d*)-eng\.html')
PC = re.compile(r'P\.\s*C\.\s*(\d{4})-(\d{1,5})\s+([A-Za-z]+ \d{1,2}, \d{4})')


def read(url):
    with urlopen(Request(url, headers={'User-Agent':'Mozilla/5.0 (compatible; CoolCode Gazette reader)'}), timeout=35) as response:
        final = urlsplit(response.url)
        if final.scheme != 'https' or final.netloc not in {'gazette.gc.ca','www.gazette.gc.ca'}:
            raise ValueError('Unexpected Gazette redirect')
        body = response.read()
        return gzip.decompress(body) if body.startswith(b"\x1f\x8b") else body


def document(markup):
    if isinstance(markup, bytes):
        markup = markup.decode('utf-8-sig', errors='replace')
    if not markup.strip():
        raise ValueError('Empty Gazette document')
    return html.fromstring(markup)


def text(node):
    return ' '.join(' '.join(node.itertext()).split())


def notice_kind(part, filename):
    if filename.startswith('errat'):
        return 'Erratum'
    if part == 2:
        return 'Published instrument'
    return 'Proposed regulation' if re.fullmatch(r'reg[0-9]+-eng\.html', filename) else 'Notice or issue section'


def contents(issue, markup):
    """Use printed identifiers in each entry, never guess a document URL."""
    rows, seen = [], set()
    for link in document(markup).xpath('//main//a[@href]'):
        url = urljoin(issue['url'], link.get('href'))
        parent, filename = url.rsplit('/',1)
        if (parent != issue['url'].rsplit('/',1)[0] or not DOCUMENT.fullmatch(filename)
                or url in seen):
            continue
        # A hard break separates the instrument title from the enabling act.
        for br in link.xpath('.//br'):
            if br.tail and br.tail.strip():
                br.tail = ' · ' + br.tail
        title = text(link)
        if not title:
            continue
        item = dict(title=title, url=url, kind=notice_kind(issue['part'], filename))
        entries = link.xpath('ancestor::li[1]')
        if entries and issue['part'] == 2:
            registration = instrument(text(entries[0]))
            if registration:
                item['registration'] = registration
        seen.add(url)
        rows.append(item)
    if not rows:
        raise ValueError('No recognizable contents in '+issue['url'])
    return rows


def regular_contents(issue, fetch):
    """Use the actual links in the annual table, including individual notices."""
    # discover() already checked the official host, edition and date of each link.
    urls = [issue['url'], *issue.get('additional_urls', [])]
    index = next((url for url in urls if url.endswith('/index-eng.html')), None)
    rows = contents(dict(issue, url=index), fetch(index)) if index else []
    seen = {row['url'] for row in rows}
    for url in urls:
        if url == index or url in seen:
            continue
        filename = url.rsplit('/', 1)[1]
        if not DOCUMENT.fullmatch(filename):
            raise ValueError('Unrecognized Gazette notice ' + url)
        # No issue title or registration is inferred for a direct link.
        # enrich() reads the document heading and its printed identifiers once.
        rows.append(dict(url=url, kind=notice_kind(issue['part'], filename)))
        seen.add(url)
    return rows


def comment_deadline(markup):
    """Use the calendar date set by the official consultation form when present."""
    doc = document(markup)
    dates = set(doc.xpath('//input[@id="commentclosedateOrcs" or @name="commentclosedateOrcs"]/@value'))
    dates.discard('')
    if not dates:
        return None
    if len(dates) != 1:
        raise ValueError('Conflicting consultation dates')
    return date.fromisoformat(dates.pop()).isoformat()


def printed_orders(doc):
    # Citations embedded in paragraphs can refer to older orders.
    orders = {}
    for p in doc.xpath('//main//*[self::p or self::h2 or self::h3 or self::h4 or self::h5 or self::h6]'):
        if p.xpath('ancestor::aside | ancestor::dd | ancestor::*[@role="note"]'):
            continue
        match = PC.fullmatch(text(p))
        if match:
            year, number, day = match.groups()
            key = f'{year}-{int(number):04d}'
            approved = datetime.strptime(day, '%B %d, %Y').date().isoformat()
            if orders.setdefault(key, approved) != approved:
                raise ValueError('Conflicting approval dates for '+key)
    return orders


def enrich(item, fetch):
    kind = item['kind']
    direct = 'title' not in item or kind == 'Extra edition'
    check_order = item['url'].endswith('/order-decret-eng.html') or kind in {'Extra edition', 'Published instrument'}
    if not direct and not check_order and kind != 'Proposed regulation':
        return
    markup = fetch(item['url'])
    if direct or check_order:
        doc = document(markup)
        headings = doc.xpath('//main//h1')
        heading = text(headings[0]) if headings else ''
        if not heading or 'not found' in heading.lower():
            raise ValueError('Missing Gazette document '+item['url'])
        if direct:
            item['title'] = heading
            registration = instrument(heading)
            if registration and kind in {'Published instrument', 'Extra edition'}:
                item['registration'] = registration
    if kind == 'Proposed regulation':
        deadline = comment_deadline(markup)
        if deadline:
            item['comment_deadline'] = deadline
    elif check_order:
        orders = printed_orders(doc)
        if orders:
            item['printed_orders'] = orders
            if kind == 'Published instrument':
                name, _, suffix = heading.rpartition(':')
                if name and item.get('registration') and instrument(suffix) == item['registration']:
                    item['document_title'] = name.strip()


def snapshot(fetch, today):
    directory = fetch(DIRECTORY)
    rows = []
    for part in (1,2):
        selected = discover(part, directory, fetch, today, ISSUE_LIMIT)
        if len(selected) < ISSUE_LIMIT:
            raise ValueError('Incomplete annual Gazette listings')
        regular = [i for i in selected if not i['extra'] and ', number ' in i['title']][:INDEX_LIMIT]
        if len(regular) < INDEX_LIMIT:
            raise ValueError('Not enough regular issues to index')
        # A retired index can keep returning HTTP 200 with old issues.
        age = (today - date.fromisoformat(regular[0]['date'])).days
        if age > {1: 21, 2: 35}[part]:
            raise ValueError(f'Gazette Part {part} regular index is {age} days old')
        with ThreadPoolExecutor(max_workers=2) as pool:
            for issue, rows_for_issue in zip(regular, pool.map(partial(regular_contents, fetch=fetch), regular)):
                issue['contents'] = rows_for_issue
            for issue in selected:
                if issue['extra'] and not issue['url'].endswith('/index-eng.html'):
                    issue['contents'] = [dict(title=issue['title'],url=url,kind='Extra edition')
                                         for url in [issue['url'], *issue.get('additional_urls', [])]]
            # Some orders have no registration number in PCO. Check each
            # listed instrument once for the printed P.C. line and title.
            items = [item for issue in selected for item in issue.get('contents', [])]
            list(pool.map(partial(enrich,fetch=fetch),items))
        rows.extend(selected)
    return dict(checked=today.isoformat(), directory=DIRECTORY, issues=rows)


def check_instruments(data, root):
    current = json.loads((root/'data/current.json').read_text())
    history = json.loads((root/'data/history.json').read_text())
    captures = captures_for_issues(root, current, history, data['issues'])
    for item, pc in candidates(data['issues'], captures):
        if pc not in item.get('printed_orders', {}):
            raise ValueError('Missing expected P.C. number in ' + item['url'])


def collect(path=ROOT/'data/gazette.json', fetch=read, today=None):
    data = snapshot(fetch,today or datetime.now(timezone.utc).date())
    if path.exists():
        previous = json.loads(path.read_text())
        for part in (1,2):
            def newest(edition):
                return max(i['date'] for i in edition['issues'] if i['part']==part)
            if newest(data) < newest(previous):
                raise ValueError(f'Gazette Part {part} issue dates regressed')
    check_instruments(data, path.parent.parent)
    tmp = path.with_suffix('.tmp')
    tmp.write_text(json.dumps(data,ensure_ascii=False,indent=2)+'\n')
    tmp.replace(path)


if __name__ == '__main__':
    try:
        collect()
    except (ValueError, OSError, HTTPException, ParserError) as exc:
        # One failed directory must not interrupt the independent weekly PCO capture.
        prior = json.loads((ROOT/'data/gazette.json').read_text())
        if not prior.get('directory') or not prior.get('checked') or not prior.get('issues'):
            raise
        print(f"::warning::Keeping Gazette index checked {prior['checked']}. {exc}")
