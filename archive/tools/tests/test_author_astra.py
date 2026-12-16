import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import author_astra as astra
import common as c
import editions as ed
import edition_abstracts as ab
import edition_direct as direct

class TestAstra(unittest.TestCase):
    def setUp(self):
        self.home = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.rev = dict(digest='v2',record={'source_hash':'hash'})
        self.n = 'j'+'f'*32
        self.row = dict(id='line',source='問い',protected='問い',locks=[])
        self.r = dict(id=self.n,title='問い',source_hash='hash')
        self.progress = {self.n:dict(hash='hash',summary=[dict(id='line',text='問い')],genre='essay')}
        self.enterContext(patch.object(direct,'prepare',return_value=('essay',[self.row],[],'recipe')))
        self.enterContext(patch.object(direct,'PRIVATE',self.home/'direct'))
        self.enterContext(patch.object(ab,'PRIVATE',self.home/'abstracts'))
        self.enterContext(patch.object(ed,'glossary',return_value={}))
    def run_job(self,translation='Question',quote='Quest'):
        def ask(folder,model,task,payload):
            if model=='gpt-6.3-astra':
                return {'line':translation}
            self.assertEqual(model,'gpt-6.2-astra')
            return dict(assessment='A question',evidence_id='line',ja='問',en=quote,issues={})
        with patch.object(astra,'ask',side_effect=ask):
            return astra.run(self.home,self.rev,self.r,self.progress)
    def ticket(self,**kw):
        ed.atomic(self.home/'job.json',dict(status='処理中',**kw))
    def test_no_send_without_permission(self):
        with patch.object(astra,'ask') as ask:
            for ticket in [{},{'astra':False,'digest':'v2'},{'astra':True,'digest':'v1'}]:
                self.ticket(**ticket)
                with self.assertRaises(ValueError):
                    astra.run(self.home,self.rev,self.r,self.progress)
            ask.assert_not_called()
    def test_independent_check_and_excerpt(self):
        self.ticket(astra=True,digest='v2')
        self.run_job()
        self.assertEqual(ab.read(self.r,self.progress)['candidate']['passages'],['Question'])
        state=c.read_json(direct.PRIVATE/(self.n+'.json'))
        self.assertEqual(state['model'],'gpt-6.3-astra')
        self.assertNotIn('whole',state)
        self.assertNotIn('editorial',state)
        self.assertIsNone(direct.release(self.r,[self.row],[],state))
    def test_invalid_evidence(self):
        self.ticket(astra=True,digest='v2')
        with self.assertRaises(ValueError):
            self.run_job(quote='Missing')
    def test_numeric_guard(self):
        self.ticket(astra=True,digest='v2')
        with self.assertRaises(ValueError):
            self.run_job('Question 3')
    def test_note_recipe_unchanged(self):
        self.assertEqual(direct.models_for(dict(id='n123456789abc')),(direct.MODEL,direct.REVIEWER))
    def test_emphasized_ten_thousands(self):
        row = dict(inline=[dict(tag='strong')],source='8万人')
        value = '<strong>8 × ten thousand people</strong>'
        self.assertEqual(direct.display_markup(row,value,'80,000 people'),'<strong>80,000 people</strong>')
        for html, bad in [(value,'8,000 people'),(value,'80,000 <b>people</b>'),
                          ('<strong><a>8 × ten thousand people</a></strong>','80,000 people')]:
            with self.assertRaises(ValueError):
                direct.display_markup(row,html,bad)
