"""Discover dated issues in the Gazette's linked annual tables."""
from datetime import date, datetime, timedelta
from urllib.parse import urljoin, urlsplit
import re

from lxml import html

DIRECTORY = 'https://gazette.gc.ca/rp-pr/publications-eng.html'
PARTS = {1: 'I', 2: 'II'}
LABEL = re.compile(
    r'Part\s+(II?),\s*volume\s+(\d+),\s*(extra number|number|supplement)\s+(\d+)\b',
    re.I)
TYPES = {'regular edition': 'number', 'extra': 'extra number', 'supplement': 'supplement'}


def _document(markup, url):
    if isinstance(markup, bytes):
        markup = markup.decode('utf-8-sig', errors='replace')
    if not markup.strip():
        raise ValueError('Empty Gazette page: ' + url)
    return html.fromstring(markup)


def _text(node):
    return ' '.join(' '.join(node.itertext()).split())


def _official(base, href, pattern):
    parsed = urlsplit(urljoin(base, href.strip()))
    if (parsed.scheme != 'https' or parsed.netloc not in ('gazette.gc.ca', 'www.gazette.gc.ca')
            or parsed.query or parsed.fragment or not re.fullmatch(pattern, parsed.path)):
        raise ValueError('Unexpected Gazette link on ' + base)
    return parsed.geturl()


def _years(part, directory_markup):
    doc = _document(directory_markup, DIRECTORY)
    pattern = rf'/rp-pr/p{part}/([0-9]{{4}})/index-eng\.html'
    years = {}
    for href in doc.xpath('//a/@href'):
        match = re.fullmatch(pattern, urlsplit(urljoin(DIRECTORY, href)).path)
        if match:
            years[int(match[1])] = _official(DIRECTORY, href, pattern)
    return years


def _table(doc, part, source):
    # The quarterly and consolidated index tables are not issues.
    candidates = []
    for table in doc.xpath('//table'):
        headers = [_text(cell).lower() for cell in table.xpath('.//tr[th][1]/th')]
        if {'date', 'type', 'html'} <= set(headers):
            candidates.append((table, headers))
    if len(candidates) != 1:
        raise ValueError('Expected one Gazette issue table on ' + source)
    table, headers = candidates[0]
    caption = table.find('caption')
    if caption is not None and not re.match(rf'Part {PARTS[part]}\b', _text(caption), re.I):
        raise ValueError('Unexpected Gazette issue table on ' + source)
    return table, headers


def _issue(part, year, source, cells, latest):
    # The data-order stamp and link path must agree. Display text alone can
    # contain typos, as in Part I, extra 14 of 2025.
    stamp = cells['date'].get('data-order') or _text(cells['date'])
    day = (date.fromisoformat(stamp) if re.fullmatch(r'\d{4}-\d\d-\d\d', stamp)
           else datetime.strptime(stamp, '%B %d, %Y').date())
    if day.year != year or day > latest:
        raise ValueError(f'Unexpected Gazette issue date {day} on {source}')

    label = LABEL.match(_text(cells['html']))
    kind = TYPES.get(_text(cells['type']).lower())
    if not label or label[1].upper() != PARTS[part] or label[3].lower() != kind:
        raise ValueError(f'Unknown issue label for {day} on {source}')
    extra = kind == 'extra number'
    suffix = '-x' + label[4] if extra else ''
    directory = f'/rp-pr/p{part}/{year}/{day}{suffix}/'
    links = list(dict.fromkeys(
        _official(source, href, directory + r'html/[a-z0-9_-]+-eng\.html')
        for href in cells['html'].xpath('.//a/@href')))
    if not links:
        raise ValueError(f'Missing HTML issue for {day} on {source}')
    title = f'Canada Gazette, Part {PARTS[part]}, volume {label[2]}, {kind} {label[4]} · {day}'
    result = dict(part=part, date=day.isoformat(), title=title, url=links[0],
                  source=source, extra=extra)
    # Some extras link directly to several instruments without a contents page.
    if len(links) > 1:
        result['additional_urls'] = links[1:]
    if 'pdf' in cells:
        pdfs = cells['pdf'].xpath('.//a/@href')
        if pdfs:
            result['pdf'] = _official(source, pdfs[0], directory + r'pdf/[a-zA-Z0-9_-]+\.pdf')
    return result


def discover(part, directory_markup, read, today, limit=12):
    """Return recent issues, using only years listed by the publications directory.

    Part I issues can appear before their nominal Saturday dates, particularly
    around holidays. Include a linked January table at the December boundary.
    """
    if part not in PARTS or type(limit) is not int or limit < 1:
        raise ValueError('Expected Gazette part 1 or 2 and a positive issue limit')
    if isinstance(today, str):
        today = date.fromisoformat(today)
    if isinstance(today, datetime):
        today = today.date()
    latest = today + timedelta(days=7 if part == 1 else 0)
    years = _years(part, directory_markup)
    found = {}
    identifiers = {}
    for year in range(latest.year, today.year - 2, -1):
        if year not in years:
            continue
        source = years[year]
        doc = _document(read(source), source)
        table, headers = _table(doc, part, source)
        for row in table.xpath('.//tr[td]'):
            values = row.findall('td')
            if len(values) != len(headers):
                raise ValueError('Unexpected Gazette issue columns on ' + source)
            issue = _issue(part, year, source, dict(zip(headers, values)), latest)
            # Repeated rows refer to one edition. A reused edition
            # number with a different date or set of documents needs review.
            identifier = issue['title'].split(' · ')[0]
            path = urlsplit(issue['url']).path
            if identifiers.setdefault(identifier, path) != path:
                raise ValueError('Conflicting Gazette issue numbers on ' + source)
            if found.setdefault(path, issue) != issue:
                raise ValueError('Conflicting Gazette entries on ' + source)
        # A new volume can be empty or short. Continue into the previous year,
        # but never request speculative issue paths or crawl the full archive.
        if len(found) >= limit:
            break
    if not found:
        raise ValueError(f'No linked Gazette issues for Part {PARTS[part]}')
    return sorted(found.values(), key=lambda i: (i['date'], i['url']), reverse=True)[:limit]
