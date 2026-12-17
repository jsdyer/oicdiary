import json,sys,unittest
from pathlib import Path
root=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root/'scripts'))
from calendar_data import validate,digest

class Checks(unittest.TestCase):
    def test_dates_keys_and_links(self):
        doc=json.loads((root/'data/calendar.json').read_text())
        validate(doc)
        for key,value in [('source_url','javascript:void(0)'),('date','2024-04-01'),('id',doc['records'][1]['id'])]:
            row=doc['records'][0]
            old=row[key];row[key]=value
            doc['digest']=digest(doc['records'])
            with self.assertRaises(ValueError):
                validate(doc)
            row[key]=old
