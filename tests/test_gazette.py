import sys
from pathlib import Path
import unittest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
from gazette import contents, comment_deadline

class GazetteTest(unittest.TestCase):
    def test_section_labels_and_external_links(self):
        issue=dict(part=1,url='https://gazette.gc.ca/rp-pr/p1/2026/example/html/index-eng.html')
        markup='<main><a href="./reg1-eng.html">A proposal</a><a href="notice-avis-eng.html">Notices</a><a href="https://example.org/reg1-eng.html">Elsewhere</a></main>'
        rows=contents(issue,markup)
        self.assertEqual([r['kind'] for r in rows],['Proposed regulation','Notice or issue section'])

    def test_only_explicit_consultation_date_counts(self):
        self.assertIsNone(comment_deadline('<p>In force on 2026-12-02.</p>'))
        self.assertEqual(comment_deadline('<input name="commentclosedateOrcs" value="2027-01-15">'),'2027-01-15')

    def test_printed_order_is_not_an_incidental_citation(self):
        from gazette import printed_orders, document
        markup = """<main><p>P.C. 2026-27&nbsp; November 25, 2026</p>
        <p>Under P.C. 2020-1101 January 1, 2020</p>
        <p>P.C. 2021-1001 November 12, 2021 was replaced</p></main>"""
        self.assertEqual(printed_orders(document(markup)),{'2026-0027':'2026-11-25'})

    def test_read_registration_and_label_errata(self):
        url='https://gazette.gc.ca/rp-pr/p2/2026/2026-12-16/html/index-eng.html'
        markup="""<main><ul><li><a href="si-tr83-eng.html">Order<br>Example Act</a> SI/2026-083</li>
        <li><a href="erratum-errata-eng.html">Correction</a> SOR/2017-182</li></ul></main>"""
        first, second=contents(dict(part=2,url=url),markup)
        self.assertEqual(first['registration'],'SI/2026-83')
        self.assertEqual(first['title'],'Order · Example Act')
        self.assertEqual(second['kind'],'Erratum')


class LinkTest(unittest.TestCase):
    def setUp(self):
        self.row=dict(order='2026-1162',date='2026-11-25',registration='Registration: SOR/2026-0027 Publication Date: 2026-12-12')
        self.capture=dict(captured_at='2026-12-21T10:00:00Z',records=[self.row])
        self.item=dict(kind='Published instrument',printed_orders={'2026-1162':'2026-11-25'},registration='SOR/2026-27',url='https://gazette.gc.ca/example')
        self.issue=dict(part=2,date='2026-12-12',contents=[self.item],title='Part II')

    def matches(self):
        from gazette_page import match_orders
        return match_orders([self.issue],[self.capture])

    def test_part_two_requires_unique_number_and_date(self):
        self.assertEqual(self.matches()['2026-1162']['days'],17)
        self.assertIn('SOR/2026-27',self.matches()['2026-1162']['basis'])
        self.issue['date']='2026-12-11'
        self.assertFalse(self.matches())
        self.issue['date']='2026-12-12'
        self.capture['records'].append(dict(self.row,order='2026-1163'))
        self.assertFalse(self.matches())

    def test_disagreement_preserves_source_dates_without_computing_a_lag(self):
        self.item['printed_orders']={'2026-1162':'2026-11-28'}
        match=self.matches()['2026-1162']
        self.assertEqual((match['pco'],match['printed'],match['days']),('2026-11-25','2026-11-28',None))
        self.item['printed_orders']={'2026-1163':'2026-11-25'}
        self.assertFalse(self.matches())
        del self.item['printed_orders']
        self.assertFalse(self.matches())

    def test_no_matching_on_corrections_or_missing_date(self):
        self.item['kind']='Erratum'
        self.assertFalse(self.matches())
        self.item['kind']='Published instrument'
        self.row['registration']='Registration: SOR/2026-0027'
        self.assertFalse(self.matches())

    def test_printed_approval_date_and_ambiguity(self):
        self.issue['part']=1
        self.item.update(kind='Notice or issue section',printed_orders={'2026-1162':'2026-11-24'})
        self.assertFalse(self.matches())
        self.item['printed_orders']['2026-1162']='2026-11-25'
        self.assertEqual(self.matches()['2026-1162']['at'],self.capture['captured_at'])
        self.issue['contents'].append(dict(self.item,url='https://gazette.gc.ca/other'))
        self.assertFalse(self.matches())

    def test_rejected_refresh_preserves_bytes_and_check_date(self):
        from gazette import collect
        from tempfile import TemporaryDirectory
        from unittest.mock import patch
        import json
        with TemporaryDirectory() as folder:
            path=Path(folder)/'gazette.json'
            saved=json.dumps(dict(checked='2026-12-13',issues=[dict(part=1,date='2026-12-12')]))
            path.write_text(saved)
            older=dict(issues=[dict(part=1,date='2026-12-05')])
            with patch('gazette.snapshot',return_value=older):
                with self.assertRaisesRegex(ValueError,'regressed'):
                    collect(path)
            self.assertEqual(path.read_text(),saved)


    def test_missing_registration_requires_date_or_full_title(self):
        self.row.update(registration='N/A', title='First Remission Order')
        self.assertEqual(self.matches()['2026-1162']['days'],17)
        self.item['printed_orders']['2026-1162']='2026-11-28'
        self.item['document_title']='Second Remission Order'
        self.assertFalse(self.matches())
        self.item['document_title']='First Remission Order'
        self.assertIsNone(self.matches()['2026-1162']['days'])
        self.row['registration']='Registration: SOR/2026-0028 Publication Date: 2026-12-12'
        self.assertFalse(self.matches())

    def test_check_each_instrument_only_once(self):
        import gazette, json
        from datetime import date
        from pathlib import Path
        from tempfile import TemporaryDirectory
        from unittest.mock import patch
        calls=[]
        def listing(part, *args):
            return [dict(part=part, url=f'https://gazette.gc.ca/rp-pr/p{part}/index-eng.html',
                         title='Example, number 1',date='2026-12-12',extra=False)]
        def fetch(url):
            calls.append(url)
            if '/p1/' in url:
                return '<main><a href="notice-avis-eng.html">News</a></main>'
            if url.endswith('sor-dors27-eng.html'):
                return '<main><h1>Test</h1><p>P.C. 2026-1162 November 25, 2026</p></main>'
            if url.endswith('sor-dors28-eng.html'):
                return '<main><h1>Second item</h1><p>No order.</p></main>'
            return ('<main><li><a href="sor-dors27-eng.html">Match</a> SOR/2026-27</li>'
                    '<li><a href="sor-dors28-eng.html">Other</a> SOR/2026-28</li></main>')
        with TemporaryDirectory() as tmp, patch.multiple(gazette,discover=listing, ISSUE_LIMIT=1,INDEX_LIMIT=1):
            folder=Path(tmp)/'data'
            folder.mkdir()
            (folder/'current.json').write_text(json.dumps(self.capture))
            (folder/'history.json').write_text('[]')
            gazette.collect(folder/'gazette.json',fetch,date(2026,12,13))
            self.assertCountEqual([url.rsplit('/',1)[1] for url in calls if 'sor-dors' in url],['sor-dors27-eng.html', 'sor-dors28-eng.html'])
            saved=(folder/'gazette.json').read_bytes()
            with self.assertRaisesRegex(ValueError,'days old'):
                gazette.collect(folder/'gazette.json',fetch,date(2027,1,15))
            self.assertEqual((folder/'gazette.json').read_bytes(),saved)
