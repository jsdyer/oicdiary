"""Offline examples of Part I and II annual indexes, including non-regular rows."""
from datetime import date
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from gazette_issues import discover

HOST = 'https://gazette.gc.ca'
P1 = HOST + '/rp-pr/p1/2026/index-eng.html'
P2 = HOST + '/rp-pr/p2/2026/index-eng.html'
NEXT = HOST + '/rp-pr/p1/2027/index-eng.html'


def directory(*urls):
    return ''.join(f'<a href="{url}">Volume</a>' for url in urls).encode()


def part_one(*rows):
    return ('''<table><caption>Part I: Regular and extra editions</caption>
        <tr><th>Date</th><th>HTML</th><th>Type</th><th>PDF</th></tr>'''
        + ''.join(rows) + '''</table>
        <table><tr><td><a href="indexq3-eng.html">Quarterly index</a></td></tr></table>''').encode()


REGULAR = '''<tr><td data-order="2026-12-19">December 19, 2026</td>
    <td><a href="2026-12-19/html/index-eng.html">Part&nbsp;I, volume 160, number 51</a></td>
    <td>Regular edition</td><td><a href="2026-12-19/pdf/g1-16051.pdf">PDF</a></td></tr>'''
EXTRA = '''<tr><td>December&nbsp;21,&nbsp;2026</td>
    <td><a href="/rp-pr/p1/2026/2026-12-21-x10/html/extra10-eng.html">Part I, volume 160, Extra number 10</a></td>
    <td>Extra</td><td>n/a</td></tr>'''


class GazetteIssuesTest(unittest.TestCase):
    def test_sort_before_limit_and_ignore_other_indexes(self):
        calls = []

        def read(url):
            calls.append(url)
            return part_one(REGULAR, EXTRA, EXTRA)

        root = directory(P2, '/rp-pr/p1/2025/index-eng.html', '/rp-pr/p1/2026/index-eng.html')
        issues = discover(1, root, read, date(2026, 12, 23), limit=2)
        self.assertEqual(calls, [P1])
        self.assertEqual([i['date'] for i in issues], ['2026-12-21', '2026-12-19'])
        self.assertEqual(issues[0]['title'], 'Canada Gazette, Part I, volume 160, extra number 10 · 2026-12-21')
        self.assertTrue(issues[0]['extra'])
        self.assertTrue(issues[0]['url'].endswith('/2026-12-21-x10/html/extra10-eng.html'))
        self.assertNotIn('pdf', issues[0])
        self.assertFalse(issues[1]['extra'])
        self.assertEqual(issues[1]['source'], P1)
        self.assertTrue(issues[1]['pdf'].endswith('/2026-12-19/pdf/g1-16051.pdf'))
        self.assertEqual(discover(1, root, read, '2026-12-23', 1), issues[:1])

    def test_part_two_multiple_instruments_and_supplement_on_regular_date(self):
        source = P2.replace('2026', '2025')
        markup = b'''<table><caption>Part II: Regular and extra editions</caption>
        <tr><th>Date</th><th>Type</th><th>SOR</th><th>SI</th><th>HTML</th></tr>
        <tr><td>March 24, 2025</td><td>Extra</td><td></td><td></td>
        <td>Part II, volume 159, Extra number 3
        <a href="2025-03-24-x3/html/si-tr57-eng.html">SI/2025-57</a>
        <a href="2025-03-24-x3/html/si-tr58-eng.html">SI/2025-58</a></td></tr>
        <tr><td>December 17, 2025</td><td>Regular edition</td><td></td><td></td>
        <td><a href="2025-12-17/html/index-eng.html">Part II, volume 159, number 26</a></td></tr>
        <tr><td>December 17, 2025</td><td>Supplement</td><td></td><td></td>
        <td>Part II, volume 159, supplement 1<br><a href="2025-12-17/html/sor-dors248-eng.html">SOR/2025-248</a></td>
        </tr></table>'''
        rows = discover(2, directory(source), {source: markup}.__getitem__, '2025-12-20')
        self.assertEqual(len(rows), 3)
        self.assertEqual(rows[0]['date'], rows[1]['date'])
        self.assertTrue(rows[2]['url'].endswith('si-tr57-eng.html'))
        self.assertTrue(rows[2]['additional_urls'][0].endswith('si-tr58-eng.html'))

    def test_annual_rollover_uses_only_confirmed_years(self):
        new = (REGULAR.replace('2026-12-19', '2027-01-02').replace('160, number 51', '161, number 1')
               .replace('December 19, 2026', 'January 2, 2027').replace('g1-16051', 'g1-16101'))
        for urls, table, count in [
                ([P1], None, 1), ([NEXT, P1], part_one(), 1), ([NEXT, P1], part_one(new), 2)]:
            pages = {NEXT: table, P1: part_one(REGULAR)}
            with self.subTest(years=urls, count=count):
                rows = discover(1, directory(*urls), pages.__getitem__, '2027-01-01')
                self.assertEqual(len(rows), count)
                self.assertEqual(rows[-1]['source'], P1)
        # A Saturday issue may be listed before the nominal date.
        rows = discover(1, directory(NEXT), lambda _: part_one(new), '2026-12-31')
        self.assertEqual(rows[0]['date'], '2027-01-02')

    def test_fail_visible_on_bad_sources_even_if_previous_volume_exists(self):
        for body in [b'', b'<title>Error 404</title>', b'<table><tr><td>Unknown</td></tr></table>',
                     part_one('<tr><td>unrecognized row</td></tr>')]:
            pages = {NEXT: body, P1: part_one(REGULAR)}
            with self.subTest(body=body), self.assertRaises(ValueError):
                discover(1, directory(P1, NEXT), pages.__getitem__, '2027-01-01')
        with self.assertRaises(ValueError):
            discover(1, directory(P1), lambda _: part_one(), '2026-12-23')
        with self.assertRaises(ValueError):
            discover(1, directory(P2), self.fail, '2026-12-23')

    def test_only_official_links_with_consistent_issue_dates_and_types(self):
        for host in ['http://gazette.gc.ca', 'https://gazette.gc.ca.example', 'https://other@gazette.gc.ca']:
            with self.subTest(host=host), self.assertRaises(ValueError):
                discover(1, directory(P1.replace(HOST, host)), self.fail, '2026-12-23')
        for old, new in [('href="2026', 'href="https://example.org/2026'),
                         ('href="2026-12-19/pdf', 'href="//example.org/2026-12-19/pdf'),
                         ('data-order="2026-12-19"', 'data-order="2026-12-18"'),
                         ('2026-12-19', '2026-02-31'), ('2026-12-19', '2027-01-01'),
                         ('Part&nbsp;I,', 'Part II,'), ('Regular edition', 'Extra'),
                         ('number 51', 'number 52')]:
            body = part_one(REGULAR, REGULAR.replace(old, new))
            with self.subTest(new=new), self.assertRaises(ValueError):
                discover(1, directory(P1), lambda _: body, '2026-12-23')
        with self.assertRaises(ValueError):
            discover(1, directory(P1), lambda _: part_one(REGULAR), '2026-10-01')
