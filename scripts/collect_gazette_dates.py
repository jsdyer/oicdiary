"""Reproduce the fixed 2024–2026 P.C. date comparison independently of the live feed.

Use --cache DIR --download to populate a new cache with Gazette documents.
Use --cache DIR alone to rerun offline. Part II extraction uses Poppler's pdftotext.
"""
import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime
import gzip
import hashlib
import json
from pathlib import Path
import re
import subprocess
import time
from urllib.parse import urldefrag, urljoin, urlsplit

from gazette import PC, ROOT, document, read, text
from gazette_issues import DIRECTORY, _issue, _table, _years
from gazette_study import FROZEN, check

CHECKED = '2026-12-23'
YEARS = ('2024', '2025', '2026')
OUTPUT = ROOT / 'data/gazette-dates.json'
FR_MONTHS = 'janvier février mars avril mai juin juillet août septembre octobre novembre décembre'.split()
# These lines appear on an instrument's first page, above its body and explanatory notes.
REGISTRATION = re.compile(
    r'^\s*Registration\s+Enregistrement\s*\n\s*(SOR|SI)/(\d{4})-(\d+)\s+'
    r'[A-Za-z]+\s+\d+\s*,\s+\d{4}\s+(DORS|TR)/(\d{4})[-—](\d+)\b', re.M)
HEADER = re.compile(
    r'^[ \t]*P\.\s*C\.\s*(\d{4})[-‑–](\d+)\s+([A-Za-z]+)\s+(\d{1,2})\s*,\s*(\d{4})'
    r'\s+C\.\s*P\.\s*(\d{4})[-‑–](\d+)\s+(.+)$', re.I | re.M)


class Cache:
    def __init__(self, folder, download):
        self.folder = folder
        self.download = download

    def path(self, url):
        link = urlsplit(url)
        if (link.scheme != 'https' or link.netloc not in ('gazette.gc.ca', 'www.gazette.gc.ca')
                or not link.path.startswith('/rp-pr/') or '..' in link.path or link.query or link.fragment):
            raise ValueError('Unexpected source ' + url)
        dest = self.folder / link.path[1:]
        if not dest.exists():
            if not self.download:
                raise FileNotFoundError(f'Missing cached source {dest}. Run with --download to fetch it.')
            for attempt in range(3):
                try:
                    raw = read(url)
                    break
                except OSError:
                    if attempt == 2:
                        raise
                    time.sleep(2)
            if not raw or (dest.suffix == '.pdf' and b'%PDF' not in raw[:512]):
                raise ValueError('Invalid response for ' + url)
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(raw)
        return dest

    def html(self, url):
        return document(self.path(url).read_bytes())

    def pages(self, url):
        pdf = self.path(url)
        output = pdf.with_suffix('.txt')
        if not output.exists():
            raw = subprocess.check_output(['pdftotext', '-q', '-layout', '-enc', 'UTF-8', str(pdf), '-'])
            output.write_bytes(raw)
        content = output.read_text(encoding='utf-8')
        if 'Gazette' not in content or 'Canada' not in content:
            raise ValueError('Unrecognized PDF text for ' + url)
        return content.split('\f')


def editions(cache):
    directory = cache.path(DIRECTORY).read_bytes()
    for part in (1, 2):
        years = _years(part, directory)
        for y in YEARS:
            source = years[int(y)]
            table, columns = _table(cache.html(source), part, source)
            for row in table.xpath('.//tr[td]'):
                cells = dict(zip(columns, row.findall('td'), strict=True))
                # Five Part I extras in 2024 put "Extra" before the volume number.
                if part == 1 and y == '2024' and text(cells['type']) == 'Extra':
                    for link in cells['html'].xpath('.//a'):
                        link.text = re.sub(r'^Part I(?:, Extra| Extra,) volume 158, number (\d+)$',
                                           r'Part I, volume 158, extra number \1', text(link))
                issue = _issue(part, int(y), source, cells, date(int(y), 12, 31))
                if issue['date'] <= CHECKED:
                    yield issue


def part_one(cache, issue):
    """Use linked Orders sections and direct extras, skipping body and footnote references."""
    urls = [issue['url'], *issue.get('additional_urls', [])]
    for url in urls:
        doc = cache.html(url)
        main = doc.xpath('//main')
        if not main or 'Canada Gazette, Part I,' not in text(main[0]):
            raise ValueError('Unrecognized Part I document ' + url)
        if url.endswith('/index-eng.html'):
            directory = url.rsplit('/', 1)[0]
            sections = set()
            for href in main[0].xpath('.//a/@href'):
                target = urldefrag(urljoin(url, href))[0]
                parent, name = target.rsplit('/', 1)
                if parent == directory and re.fullmatch(r'order-decret\d*-eng\.html', name):
                    sections.add(target)
            if not sections and re.search(r'Orders? in Council', text(main[0]), re.I):
                raise ValueError('Missing Orders section on ' + url)
            urls.extend(sorted(sections))
            continue
        # Both p and h4 occur in the July 5, 2025 issue. Restrict to the outer
        # content block because a footnote on August 1, 2026 repeats a full P.C. line.
        for node in main[0].xpath('.//*[@id="content"]/*'):
            match = PC.fullmatch(text(node)) if node.tag in ('p', 'h4') else None
            if not match:
                continue
            year, number, day = match.groups()
            published = datetime.strptime(text(main[0].xpath('.//p')[0]), '%B %d, %Y').date()
            if (published.isoformat() != issue['date']
                    or doc.xpath('//meta[@name="dcterms.issued"]/@content') != [issue['date']]):
                raise ValueError('Ambiguous Part I issue date on ' + url)
            yield dict(pc=f'{year}-{int(number):04d}', printed=datetime.strptime(day, '%B %d, %Y').date().isoformat(),
                       issue=issue['date'], url=url, part=1)


def part_two(cache, issue):
    """Count PDF pages from 1, including covers. Do not use the Gazette's printed pagination."""
    url = issue['pdf']
    # The July 29 file is missing searchable text on several pages. Transcribed
    # from the four bilingual headers (SI/2026-39 to -42), checked against p. 8.
    # Stop for review if the source has been replaced, even at the same URL.
    if url.endswith('/2026-07-29/pdf/g2-16015.pdf'):
        digest = hashlib.sha256(cache.path(url).read_bytes()).hexdigest()
        if digest != '24c4f85bbdad35dd058ea438ef073ea73fb4ceaaa232fc3b4e40550a654f84e4':
            raise ValueError('Review July 29, 2026 headers against the changed PDF')
        for page_no, number, day in ((2,695,7), (5,696,7), (6,702,9), (7,703,9)):
            yield dict(pc=f'2026-{number:04d}', printed=f'2026-07-{day:02d}', part=2,
                       issue=issue['date'], url=f'{url}#page={page_no}')
        return
    for page_no, page in enumerate(cache.pages(url), 1):
        if 'P.' not in page:
            continue
        for match in HEADER.finditer(page):
            reg = REGISTRATION.search(page, 0, match.start())
            if (not reg or 'Erratum' in page or (reg[2], reg[3]) != (reg[5], reg[6])
                    or {'SOR': 'DORS', 'SI': 'TR'}[reg[1]] != reg[4]):
                continue
            day = date.fromisoformat(issue['date'])
            if not page.startswith(issue['date']):
                extra_date = f'{day:%B} {day.day}, {day.year}'
                if not page.startswith('EXTRA') or extra_date not in page[:reg.start()]:
                    raise ValueError(f'Unexpected Part II issue date on {url} page {page_no}')
            year, number, month, d, y, fr_year, fr_number, fr_day = match.groups()
            printed = datetime.strptime(f'{month} {d}, {y}', '%B %d, %Y').date()
            expected = f'{printed.day} {FR_MONTHS[printed.month - 1]} {printed.year}'
            french = ' '.join(fr_day.lower().split()).removeprefix('le ').replace('1er', '1')
            row = dict(pc=f'{year}-{int(number):04d}', printed=printed.isoformat(),
                       issue=issue['date'], url=f'{url}#page={page_no}', part=2)
            if year != fr_year or int(number) != int(fr_number) or french != expected:
                row['reason'] = 'bilingual'
            yield row


def register():
    with gzip.open(ROOT / FROZEN, 'rt', encoding='utf-8') as frozen:
        records = json.loads((ROOT / 'data/calendar.json').read_text())['records'] + json.load(frozen)['records']
    by_pc = {r['id']: r for r in records}
    if len(by_pc) != len(records):
        raise ValueError('Repeated PCO identifier')
    return by_pc


def compare(headers, records):
    counts = Counter(row['pc'] for row in headers if 'reason' not in row)
    rows, excluded = [], []
    for row in sorted(headers, key=lambda r: (r['issue'], r['part'], r['pc'])):
        pc = row['pc']
        if 'reason' in row:
            excluded.append(row)
        elif pc[:4] not in YEARS:
            excluded.append(dict(row, reason='outside'))
        elif counts[pc] > 1:
            excluded.append(dict(row, reason='duplicate'))
        elif pc not in records:
            excluded.append(dict(row, reason='missing'))
        else:
            record = records[pc]
            rows.append(dict(row, pco=record['date'], source=record['source_url']))
    return rows, excluded


def collect(cache):
    issues = list(editions(cache))
    counts = {str(p): dict(Counter(i['date'][:4] for i in issues if i['part'] == p)) for p in (1, 2)}
    if len({i['url'] for i in issues}) != len(issues):
        raise ValueError('Repeated issue in the annual tables')

    def extract(issue):
        parser = part_one if issue['part'] == 1 else part_two
        return list(parser(cache, issue))

    with ThreadPoolExecutor(max_workers=4) as pool:
        headers = [row for batch in pool.map(extract, issues) for row in batch]
    rows, excluded = compare(headers, register())
    # Do not overwrite the audited snapshot if a PDF or layout changed.
    if Counter(row['part'] for row in headers) != {1: 24, 2: 763}:
        raise ValueError('Review changed header coverage before replacing the audit')
    result = dict(checked=CHECKED, issues=counts, rows=rows, excluded=excluded)
    check(result, ROOT)
    return result


if __name__ == '__main__':
    args = argparse.ArgumentParser(description=__doc__)
    args.add_argument('--cache', required=True, type=Path)
    args.add_argument('--download', action='store_true', help='Fetch missing official Gazette documents')
    options = args.parse_args()
    audit = collect(Cache(options.cache, options.download))
    tmp = OUTPUT.with_suffix('.tmp')
    tmp.write_text(json.dumps(audit, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    tmp.replace(OUTPUT)
    print(f"{len(audit['rows'])} included, {len(audit['excluded'])} excluded.")
