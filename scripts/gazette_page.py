"""Render bounded, source-linked matches from the same offline capture as the diary."""
from collections import defaultdict
from html import escape
import json
from urllib.parse import urlencode

from gazette_matches import captures_for_issues, match_orders


def anchor(url, label):
    return f'<a href="{escape(url)}">{escape(label)}</a>'


def entry(item, links):
    text = escape(item['kind'])
    if item.get('registration'):
        text += ' · ' + escape(item['registration'])
    text += ' · ' + anchor(item['url'], item['title'])
    if item.get('comment_deadline'):
        text += f' · Comment deadline <time>{escape(item["comment_deadline"])}</time>'
    for pc, day in item.get('printed_orders', {}).items():
        if pc not in links:
            text += f'<small>Printed P.C. {escape(pc)} · {escape(day)}</small>'
    for pc, match in links.items():
        url = '../#' + urlencode({'at': match['at'], 'order': pc})
        label = anchor(url, 'P.C. ' + pc)
        if match['days'] is None:
            text += (f'<small class="match different">{label} · dates differ · PCO {match["pco"]}'
                     f' · Gazette P.C. line {match["printed"]}</small>')
        else:
            span = 'day' if match['days'] == 1 else 'days'
            text += (f'<small class="match">{label} · approved {match["pco"]}'
                     f' · {match["days"]} {span} to issue</small>')
    return f'<li>{text}</li>'


def render_gazette(stage, current, history):
    data = json.loads((stage/'data/gazette.json').read_text())
    issues = data['issues']
    matches = match_orders(issues, captures_for_issues(stage, current, history, issues))
    different = sum(m['days'] is None for m in matches.values())
    grouped = defaultdict(dict)
    for pc, match in matches.items():
        grouped[match['url']][pc] = match
    index = stage/'index.html'
    payload = json.dumps(matches, separators=(',', ':')).replace('<', r'\u003c')
    index.write_text(index.read_text().replace('@@GAZETTE_LINKS@@', payload))

    entries = []
    for issue in sorted(issues, key=lambda i:i['date'], reverse=True):
        contents = issue.get('contents', [])
        count = sum(len(grouped[item['url']]) for item in contents)
        badge = f'<span>{count} linked order{"s" if count != 1 else ""}</span>' if count else ''
        items = ''.join(entry(item, grouped[item['url']]) for item in contents)
        listing = f'<ul>{items}</ul>' if items else '<p>Follow the official links for details.</p>'
        urls = [issue['url'], *issue.get('additional_urls', [])]
        index_url = next((url for url in urls if url.endswith('/index-eng.html')), None)
        links = ([anchor(index_url, 'Official issue')] if index_url else
                 [anchor(url, 'Official document' if len(urls)==1 else f'Official document {n}')
                  for n, url in enumerate(urls, 1)])
        if issue.get('pdf'):
            links.append(anchor(issue['pdf'], 'PDF'))
        links.append(anchor(issue['source'], 'Annual index'))
        entries.append(f'''<details data-part="{issue['part']}" data-matches="{count}" data-extra="{int(issue['extra'])}">
        <summary>{escape(issue['title'])} {badge}</summary><p>{" · ".join(links)}</p>{listing}</details>''')
    content = f'''<p class="stamp">Indexes checked {data["checked"]} UTC · {len(issues)} issues · {len(matches)} linked orders · <a href="./#different" id="differences">{different} with different dates</a></p>
    <p><a href="./dates/"><strong>Compare dates across 2024–2026</strong></a> · Explore 776 matched orders in a separate historical study. The counts above cover only the rolling issue finder.</p>
    <p>Search the latest 12 issues of each part, including extras. Titles and document numbers cover the four most recent regular issues per part and selected extra editions. <a href="#method">How do we match orders?</a> · <a href="#corrections">Trace a correction</a></p>
    <div class="controls" hidden id="filters">
    <label>Gazette part<select id="part"><option value="">Both parts</option><option value="1">Part I</option><option value="2">Part II</option></select></label>
    <label>Show<select id="scope"><option value="">All issues</option><option value="orders">With linked orders</option><option value="different">Where dates differ</option><option value="extras">Extra editions</option></select></label>
    <label>Title, date or number<input type="search" id="query" placeholder="e.g. SOR/ or 2026-1162"></label></div>
    <p role="status" id="count"></p><section><h2>Gazette issues</h2>{"".join(entries)}</section>
    <section id="method"><h2>How do we match orders?</h2>
    <p>Part I carries notices and proposals. Part II publishes regulations and other statutory instruments. The Diary checks printed P.C. numbers and approval dates against Privy Council Office records. For regular Part II instruments, we check the printed P.C. number against the order record and verify the SOR or SI registration and issue date when listed. If PCO lists no registration, we require the same P.C. number and either the same date or the same full document title.</p>
    <p>Follow a P.C. link to the capture used for that match. We skip ambiguous matches. An order can appear outside this selection. We count calendar days from approval to the issue date only when the dates beside the P.C. number agree. The date a page first appeared online and the date a measure took effect can both differ from the issue date.</p></section>
    <h3>Why show two dates?</h3>
    <p>For P.C. 2026-1169 the <a href="https://orders-in-council.canada.ca/attachment.php?attach=49380&amp;lang=en&amp;pc-number=2026-1169">Privy Council Office (PCO) record</a> gives November 27. The <a href="https://gazette.gc.ca/rp-pr/p2/2026/2026-12-02/html/si-tr76-eng.html">Canada Gazette, Part II, vol. 160, no. 24</a> prints November 30 beside the P.C. number. The Gazette lists December 2, 2026 for both registration (SI/2026-76) and publication. The records do not explain the difference. We show both dates and leave the time from approval to publication blank.</p>
    <section id="corrections"><h2>How to trace a correction</h2>
    <p>For P.C. 2017-1131, follow the registration number <strong>SOR/2017-182</strong> across two issues of the Canada Gazette.</p>
    <ol><li><a href="https://gazette.gc.ca/rp-pr/p2/2017/2017-09-07-x1/html/sor-dors182-eng.html">Part II, vol. 151, extra no. 1 · September 7, 2017</a><br>The order was approved August 31 and the regulations were registered September 1.</li>
    <li><a href="https://gazette.gc.ca/rp-pr/p2/2018/2018-01-10/html/erratum-errata-eng.html">Part II, vol. 152, no. 1 · January 10, 2018</a><br>The erratum identifies the original issue and page 151. It corrects the title of the Act cited in section 2.</li></ol>
    <p>Look for a separate erratum naming the instrument and original issue. A page’s modification date alone cannot establish a correction. We checked this example by hand. The finder does not pair errata automatically.</p></section>
    <section><h2>Reading a consultation deadline</h2><p>For the proposed Non-Financial Activities (Foreign Banks) Regulations, the <a href="https://gazette.gc.ca/rp-pr/p1/2026/2026-10-17/html/reg4-eng.html">October 17, 2026 Part I notice</a> gave a comment deadline of November 16, 2026 at 11:59 p.m. EST. We show a date when the official form supplies one. Open the proposal for the time, amendments and submission instructions.</p></section>
    <p>{anchor(data["directory"], "Canada Gazette publications")} · <a href="/consultationwatch/">Find federal consultations</a> · <a href="/lawdelta/">Compare federal law editions</a></p><script type="module" src="./filter.mjs?v=orders"></script>'''
    path = stage/'gazette/index.html'
    path.write_text(path.read_text().replace('@@CONTENT@@', content))
