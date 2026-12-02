import sys
from pathlib import Path
import unittest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
from gazette import contents

class GazetteTest(unittest.TestCase):
    def test_section_labels_and_external_links(self):
        issue=dict(part=1,url='https://gazette.gc.ca/rp-pr/p1/2026/example/html/index-eng.html')
        markup='<main><a href="./reg1-eng.html">A proposal</a><a href="notice-avis-eng.html">Notices</a><a href="https://example.org/reg1-eng.html">Elsewhere</a></main>'
        rows=contents(issue,markup)
        self.assertEqual([r['kind'] for r in rows],['Proposed regulation','Notice or issue section'])
