"""No model, browser, network or real private archive needed."""
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import common as c
import author
import editions as ed
import note_import as ni
import wxr

class TestAuthor(unittest.TestCase):
    def setUp(self):
        t=tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        home=Path(t.name)
        repo=home/'checkout'
        self.private=home/'imports'
        self.private.mkdir()
        self.enterContext(patch.object(c,'imports_dir',return_value=self.private))
        self.enterContext(patch.multiple(c,REPO=repo,CONTENT=repo/'content',ARTICLES=repo/'content/articles',
                                         META=repo/'meta',OUT=repo/'docs/archive',MEDIA=repo/'docs/archive/media'))
        self.enterContext(patch.object(ed,'CACHE',home/'cache'))
        self.enterContext(patch.object(author,'render',side_effect=lambda text:('<p>'+text+'</p>',{})))
        c.write_json(c.CONTENT/'manifest.json',dict(schema=1,articles={}))
        self.file=home/'test.txt'
        self.file.write_text('download','utf8')
        self.n,v=author.save('初版','本文です。',[('資料.txt',self.file)])
        self.first=author.revision(self.n)
        self.assertEqual(v,1)

    def change(self,public,build=lambda:None):
        d=author.revision(self.n)
        author.change(self.n,d['version'],d['digest'],public,build=build)

    def test_bound_approval_and_withdrawal(self):
        self.assertEqual(ed.manifest(),{})
        self.assertFalse(wxr.ID_PATTERN.fullmatch(self.n))
        self.change(True)
        self.assertEqual(len(list(c.MEDIA.glob('*'))),1)
        author.save('改訂版','新版です。',n=self.n,expected=1)
        self.assertEqual(ed.article(self.n)['title'],'初版')
        with self.assertRaises(ValueError):author.change(self.n,1,self.first['digest'],True,lambda:None)
        self.change(True)
        self.assertEqual(ed.article(self.n)['title'],'改訂版')
        self.assertFalse(list(c.MEDIA.glob('*')))
        self.change(False)
        self.assertEqual(ed.manifest(),{})
        self.assertEqual(author.revision(self.n,1),self.first)

    def test_complete_zip_cannot_remove_owned_content(self):
        self.change(True)
        x=dict(parsed=dict(items=[],problems=[],channel={}),assets={},zip=self.file,zip_sha256=c.sha256_file(self.file))
        plan=ni.build_plan(x,self.private,False,False,'withdraw','remove')
        self.assertEqual(plan['managed'],[self.n])
        self.assertEqual(plan['missing']+plan['remove']+plan['media_remove'],[])
        ni.apply(plan,self.private,ni.now_stamp())
        self.assertIn(self.n,ed.manifest())

    def test_rollback_on_failed_build(self):
        self.change(True)
        attempts=[]
        def build():
            attempts.append(1)
            if len(attempts)==1:raise ValueError('failed')
        with self.assertRaisesRegex(ValueError,'failed'):self.change(False,build)
        self.assertIn(self.n,ed.manifest())
        self.assertEqual(len(list(c.MEDIA.glob('*'))),1)

    def test_reject_invalid_attachment_and_stale_edit(self):
        with self.assertRaises(ValueError):author.save('x','x',[('bad.html',self.file)])
        with self.assertRaises(ValueError):author.save('x','x',n=self.n,expected=0)
        with self.assertRaises(ValueError):author.save('x','<img src="file:///secret">')
        with self.assertRaises(ValueError):author.folder('../bad')
        f=next((author.folder(self.n)/'1/files').iterdir())
        f.write_bytes(b'changed')
        with self.assertRaises(ValueError):self.change(True)
        self.assertEqual(ed.manifest(),{})

    def test_wxr_markup_noise_retains_source_hash(self):
        old=dict(title='記事',id='nabcdeabcde',raw_html='<p name="a">本文</p>',source_url='https://note.com/x/n/nabcdeabcde',
                 published='2025-06-01T00:00:00Z',published_local='2025-06-01T09:00:00+09:00',
                 modified='2025-06-01T00:00:00Z',modified_local='2025-06-01T09:00:00+09:00',
                 status='publish',post_type='post',post_password='')
        x=dict(parsed=dict(items=[old],problems=[],channel={}),assets={},zip=self.file,zip_sha256=c.sha256_file(self.file))
        def plan():return ni.build_plan(x,self.private,False,False,'withdraw','remove',{old['id']:'approved'})
        ni.apply(plan(),self.private,ni.now_stamp())
        old['raw_html']='<p name="b">本文</p>'
        self.assertEqual(plan()['unchanged'],[old['id']])
        old['raw_html']='<p name="b">改訂</p>'
        self.assertEqual(plan()['updated'],[old['id']])
