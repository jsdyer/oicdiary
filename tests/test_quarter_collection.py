import unittest,sys
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
import collect

FORM=b'<form><input name="fromDate"><input name="toDate"><input name="searchList"></form>'
BASE=collect.source.PCO
class QuarterCheck(unittest.TestCase):
    @patch('collect.time.sleep')
    def test_full_search_session_and_tail(self,sleep):
        with patch('collect.source.get',side_effect=[FORM,b'a',b'b']) as get, patch('collect.source.parse_pco',side_effect=[
            ([dict(date='2026-12-14')],BASE+'results.php?pageNum=2&lang=en'),([dict(date='2026-12-13')],None)]):
            self.assertEqual(len(collect.period('2026-10-01','2026-12-27')),2)
        first,second,third=get.call_args_list
        self.assertNotIn('data',first.kwargs)
        self.assertIn(b'fromDate=2026-10-01',second.kwargs['data'])
        self.assertIs(first.kwargs['opener'],second.kwargs['opener'])
        self.assertIs(first.kwargs['opener'],third.kwargs['opener'])
    def test_broken_session_and_skipped_results(self):
        with patch('collect.source.get',return_value=b'<html>Unavailable</html>'):
            with self.assertRaisesRegex(ValueError,'form'):collect.period('2026-01-01','2026-03-31')
        for url in (BASE+'results.php?pageNum=3','https://example.org/results.php?pageNum=2'):
            with patch('collect.source.get',side_effect=[FORM,b'a']),patch('collect.source.parse_pco',return_value=([dict(date='2026-01-01')],url)):
                with self.assertRaisesRegex(ValueError,'pagination'):collect.period('2026-01-01','2026-03-31')
    def test_truncation_of_one_quarter_cannot_hide_in_an_annual_increase(self):
        a=[dict(date='2026-01-16')]*100
        b=[dict(date='2026-05-16')]*100
        with self.assertRaisesRegex(ValueError,'quarter 1'):
            collect.verify_coverage(a+b,a[:80]+b*2,'2026-01-01','2026-12-27')
        collect.verify_coverage(a+b,a[:99]+b,'2026-01-01','2026-12-27')
        collect.verify_coverage(a+b,[dict(date='2027-01-01')],'2027-01-01','2027-01-04')
