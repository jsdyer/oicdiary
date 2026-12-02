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
