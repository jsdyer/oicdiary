import json
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'scripts'))
from collect_gazette_dates import compare
from gazette import document, printed_orders, contents
from gazette_study import check, shift


class DateStudyTest(unittest.TestCase):
    def test_checked_sources_and_bounds(self):
        data = json.loads((ROOT/'data/gazette-dates.json').read_text())
        check(data, ROOT)
        self.assertEqual(len(data['rows']), 776)
        self.assertEqual(sum(shift(r)!=0 for r in data['rows']), 19)
        self.assertEqual([r['pc'] for r in data['rows'] if r['issue']=='2026-07-29'],
                         ['2026-0695','2026-0696','2026-0702','2026-0703'])
        data['rows'][0]['source'] = data['rows'][1]['source']
        with self.assertRaisesRegex(ValueError, 'identity'):
            check(data, ROOT)

    def test_match_by_number_without_selecting_on_date(self):
        pco = {'2025-0001':dict(date='2025-03-04',source_url='source')}
        header = dict(issue='2025-03-12',part=2,pc='2025-0001',printed='2025-02-04')
        pairs, ignored = compare([header], pco)
        self.assertEqual(shift(pairs[0]), -28)
        self.assertFalse(ignored)
        pairs, ignored = compare([header, dict(header, printed='2025-03-04')], pco)
        self.assertFalse(pairs)
        self.assertEqual([r['reason'] for r in ignored], ['duplicate','duplicate'])

    def test_headings_and_notes(self):
        doc = document('<main><h4>P.C. 2025-2 January 3, 2025</h4>'
                       '<aside><p>P.C. 2025-1 January 1, 2025</p></aside>'
                       '<dl><dd><p>P.C. 2024-42 December 1, 2024</p></dd></dl></main>')
        self.assertEqual(printed_orders(doc), {'2025-0002':'2025-01-03'})
        issue = dict(part=2,url='https://gazette.gc.ca/rp-pr/p2/2023/2023-05-10/html/index-eng.html')
        result = contents(issue, '<main><a href="erratum-eng.html">Erratum</a></main>')
        self.assertTrue(result[0]['url'].endswith('/erratum-eng.html'))
