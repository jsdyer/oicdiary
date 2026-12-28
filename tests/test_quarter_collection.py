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
        with patch('collect.read_page',side_effect=[FORM,b'a',b'b']) as get, patch('collect.source.parse_pco',side_effect=[
            ([dict(date='2026-12-14')],BASE+'results.php?pageNum=2&lang=en'),([dict(date='2026-12-13')],None)]):
            self.assertEqual(len(collect.period('2026-10-01','2026-12-27')),2)
        first,second,third=get.call_args_list
        self.assertNotIn('data',first.kwargs)
        self.assertIn(b'fromDate=2026-10-01',second.kwargs['data'])
        self.assertIs(first.kwargs['opener'],second.kwargs['opener'])
        self.assertIs(first.kwargs['opener'],third.kwargs['opener'])
    def test_broken_session_and_skipped_results(self):
        with patch('collect.read_page',return_value=b'<html>Unavailable</html>'):
            with self.assertRaisesRegex(ValueError,'form'):collect.period('2026-01-01','2026-03-31')
        for url in (BASE+'results.php?pageNum=3','https://example.org/results.php?pageNum=2'):
            with patch('collect.read_page',side_effect=[FORM,b'a']),patch('collect.source.parse_pco',return_value=([dict(date='2026-01-01')],url)):
                with self.assertRaisesRegex(ValueError,'pagination'):collect.period('2026-01-01','2026-03-31')
    def test_truncation_of_one_quarter_cannot_hide_in_an_annual_increase(self):
        a=[dict(date='2026-01-16')]*100
        b=[dict(date='2026-05-16')]*100
        with self.assertRaisesRegex(ValueError,'quarter 1'):
            collect.verify_coverage(a+b,a[:80]+b*2,'2026-01-01','2026-12-27')
        collect.verify_coverage(a+b,a[:99]+b,'2026-01-01','2026-12-27')
        collect.verify_coverage(a+b,[dict(date='2027-01-01')],'2027-01-01','2027-01-04')

    @patch('collect.time.sleep')
    def test_retry_only_transport_failures_and_keep_session(self,sleep):
        from unittest.mock import MagicMock
        op=MagicMock()
        result=MagicMock()
        r=result.__enter__.return_value
        r.status_code=200
        r.iter_content.return_value=[b'one',b'two']
        op.request.side_effect=[collect.requests.ConnectTimeout(),result]
        self.assertEqual(collect.read_page(BASE,opener=op),b'onetwo')
        self.assertEqual(op.request.call_count,2)
        sleep.assert_called_once_with(1)
        op.request.side_effect=[collect.requests.HTTPError('403')]
        with self.assertRaises(collect.requests.HTTPError):collect.read_page(BASE,opener=op)

    def test_accept_only_search_to_results_redirect(self):
        from unittest.mock import MagicMock
        op=MagicMock()
        redirect,result=MagicMock(),MagicMock()
        r=redirect.__enter__.return_value
        r.status_code=302
        r.headers={'Location':'results.php?lang=en'}
        result.__enter__.return_value.status_code=200
        result.__enter__.return_value.iter_content.return_value=[b'page']
        op.request.side_effect=[redirect,result]
        self.assertEqual(collect.read_page(BASE+'index.php',opener=op,data=b'q'),b'page')
        self.assertEqual(op.request.call_args.args,('GET',BASE+'results.php?lang=en'))
        r.headers={'Location':'https://example.org/results.php?lang=en'}
        op.request.side_effect=[redirect]
        with self.assertRaisesRegex(ValueError,'redirect'):collect.read_page(BASE,opener=op,data=b'q')
