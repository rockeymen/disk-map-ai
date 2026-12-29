import json,os,sys,tempfile,threading,unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
import assess,history
from details import Pages,request

class Details(unittest.TestCase):
    def test_sizes(self):
        for n in (0,8,999,1000,1001,2345):
            rows={str(i):(i,-1) for i in range(n)}
            p=Pages('folder',0,lambda _:rows)
            result=p.metadata()
            self.assertEqual(len(result['items']),min(n,1000))
            self.assertEqual([r[3] for r in result['items']],list(reversed(range(n)))[:1000])
            self.assertEqual(result['remaining_count'],max(0,n-1000))
            self.assertEqual(result['remaining_known_bytes'],sum(range(n-1000)))
            self.assertFalse(p.advance(1))
            self.assertEqual(p.advance('next'),n>1000)
            if n>1000:self.assertEqual(p.metadata()['offset'],1000)
        for val in ('../','/tmp',True,{},[]):
            self.assertIsNone(request(json.dumps({'disk_page':val})))

    def test_snapshot_review(self):
        with tempfile.TemporaryDirectory() as d,patch.dict(os.environ,{'LOCALAPPDATA':d}):
            root=Path(d);target=root/'selected';target.mkdir()
            tree=[{'selected':(999999,1,'1')},{str(i):(i,-1,'2') for i in range(1001)},{'deep':(77,-1,'4')}]
            tree[1]['big']=(9000,2,'3')
            live=SimpleNamespace(catalog=threading.RLock(),lock=threading.RLock(),state={})
            rv=assess.Reviews(dict(agent='codex',idx=0),tree.__getitem__,live)
            rv.preference.parent.mkdir()
            (rv.preference.parent/'share-names-v1-codex.txt').write_text('names')
            self.assertIsNone(rv.policy({})['mode'])
            rv.policy(dict(mode='names'))
            with patch.object(assess,'evaluate',side_effect=['{"disk_page":1,"findings":"big folder"}','OK','{"disk_page":"root"}','{"disk_page":"next"}','OK']) as ai:
                rv.submit(['selected'],target,target.stat(),dict(id='t',bytes=999999),root/'review',names=True)
                rv.pool.submit(lambda:None).result()
                self.assertEqual(rv.snapshot()[0]['answer'],'OK')
                self.assertNotIn('pages',rv.snapshot()[0])
                self.assertEqual(ai.call_args.args[1]['page']['items'][0][1],'deep')
                rv.chat('continue',names=True)
                rv.pool.submit(lambda:None).result()
                self.assertEqual(ai.call_args.args[1]['page']['offset'],1000)
            a=dict(root=d,stamp=1,ts='a',partial=False,rows={'/selected':[77,True],'/selected/gone':[42,False]})
            b=dict(a,stamp=2,ts='b',rows={'/selected':[999999,True]})
            history.persist(a)
            change,older=history.change(b,'1','/selected')
            with patch.object(assess,'evaluate',side_effect=['{"disk_page":"next"}','OK']) as ai:
                rv.change(['selected'],change,older,True,True)
                rv.pool.shutdown()
                self.assertEqual(rv.snapshot()[0]['answer'],'OK')
                self.assertEqual(ai.call_args.args[1]['page']['items'][-1][1:],['gone','file',None,42])
                self.assertNotIn(d,str(ai.call_args))
