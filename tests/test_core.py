import copy, json, threading, unittest, tempfile, multiprocessing
from pathlib import Path
from unittest.mock import patch
from concurrent.futures import ProcessPoolExecutor
from urllib.request import Request, urlopen
from http.server import ThreadingHTTPServer
from api import service, app
from common.similarity import blocks, shingles, jaccard, calculate
from worker.worker import execute
from infra.template import build
from scripts.generate_documents import generate

class FakeStore:
    """Contrato em memória para testes; não emula garantias reais da AWS."""
    def __init__(self):self.jobs={};self.objects={};self.queue=[];self.finished={};self.running={};self.fail_at=None
    def reserve(self,job,digest,total,count,factor,timestamp):
        return self.jobs.setdefault(job,dict(job_id=job,digest=digest,total=total,count=count,factor=factor,created=timestamp,queued=False))
    def get_job(self,job):return self.jobs.get(job)
    def mark_queued(self,job):self.jobs[job]['queued']=True
    def put_json(self,key,value):
        if key in self.objects and self.objects[key]!=value:raise RuntimeError('immutable')
        self.objects[key]=copy.deepcopy(value)
    def get_json(self,key):return copy.deepcopy(self.objects[key])
    def send(self,m):
        if self.fail_at is not None and len(self.queue)>=self.fail_at:raise OSError('failure')
        self.queue.append(copy.deepcopy(m))
    def is_done(self,j,b):return (j,b) in self.finished
    def started(self,j,b,worker,pid,started):self.running[j,b]=dict(batch_id=b,worker=worker,pid=pid,started=started)
    def finish(self,j,b,count,worker,pid,finished):self.finished.setdefault((j,b),dict(batch_id=b,count=count,worker=worker,pid=pid,finished=finished))
    def completed(self,j):return [x for (job,b),x in self.finished.items() if job==j]
    def activity(self,j):return [x for (job,b),x in self.running.items() if job==j and (job,b) not in self.finished]
    def snapshot(self,j):return self.completed(j),self.activity(j)
    def history(self):return list(self.jobs.values())

def payload(n=60):return {'documents':[{'name':f'{i:02}.txt','text':f'computação em nuvem e redes distribuídas {i}'} for i in range(n)]}

class TestCore(unittest.TestCase):
    def test_pairs(self):
        batches=blocks(60);flat=[p for b in batches for p in b]
        self.assertEqual(len(batches),30);self.assertEqual(len(flat),1770);self.assertEqual(len(set(flat)),1770)
    def test_jaccard(self):
        self.assertEqual(jaccard(shingles('A B C D'),shingles('a b c d!')),100)
        self.assertEqual(jaccard(shingles('a b c'),shingles('x y z')),0)
        self.assertEqual(jaccard(shingles('a b c d'),shingles('a b c e')),33.3333)
        self.assertEqual(jaccard(shingles(''),shingles('')),0)
    def test_corpus_and_process_pool(self):
        with tempfile.TemporaryDirectory() as folder:
            generate(folder,100)
            docs=[dict(name=f.name,text=f.read_text(encoding='utf-8')) for f in sorted(Path(folder).glob('*.txt'))]
            with ProcessPoolExecutor(max_workers=2, mp_context=multiprocessing.get_context("spawn")) as pool:
                futures=[pool.submit(calculate,docs,b) for b in blocks(60)]
                rows=[r for f in futures for r in f.result()]
            self.assertEqual(len(rows),1770)
            scores={(r['a'],r['b']):r['similarity'] for r in rows}
            self.assertEqual(scores['trabalho_01.txt','trabalho_02.txt'],100)
            self.assertGreater(scores['trabalho_01.txt','trabalho_03.txt'],60)
            self.assertLess(scores['trabalho_01.txt','trabalho_04.txt'],10)
    def test_idempotency_and_conflict(self):
        s=FakeStore();a=service.submit(s,'test-key-001',payload());b=service.submit(s,'test-key-001',payload());self.assertEqual(a['job_id'],b['job_id']);self.assertEqual(len(s.queue),30)
        with self.assertRaises(service.Conflict):service.submit(s,'test-key-001',payload(4))
    def test_enqueue_interruption(self):
        s=FakeStore();s.fail_at=3
        with self.assertRaises(OSError):service.submit(s,'test-key-002',payload())
        s.fail_at=None;st=service.submit(s,'test-key-002',payload());self.assertEqual(len(s.queue),33)
        with patch('worker.worker.Store',return_value=s):
            for m in s.queue:execute(m)
        self.assertEqual(service.status(s,st['job_id'])['done_pairs'],1770)
        self.assertEqual(len(service.results(s,st['job_id'])),1770)
    def test_worker_crash_after_s3(self):
        s=FakeStore();st=service.submit(s,'test-key-003',payload(3));m=s.queue[0]
        with patch('worker.worker.Store',return_value=s):
            with patch.object(s,'finish',side_effect=OSError('interrupted')):
                with self.assertRaises(OSError):execute(m)
            self.assertFalse(s.is_done(st['job_id'],m['batch_id']))
            self.assertEqual(execute(m),'completed');self.assertEqual(execute(m),'duplicate')
        self.assertEqual(len(service.results(s,st['job_id'])),3)
    def test_validation(self):
        with self.assertRaises(service.Invalid):service.submit(FakeStore(),'test-key-005',payload(1))
        with self.assertRaises(service.Invalid):service.validate({'documents':[{'name':'../x.txt','text':'x'}]*2})
    def test_http(self):
        store=FakeStore();server=ThreadingHTTPServer(('127.0.0.1',0),app.Handler);t=threading.Thread(target=server.serve_forever,daemon=True);t.start();base=f'http://127.0.0.1:{server.server_port}'
        try:
            with patch('api.app.Store',return_value=store):
                with urlopen(base+'/saude',timeout=5) as r:self.assertEqual(r.status,200)
                with urlopen(base+'/',timeout=5) as r:self.assertIn(b'PlagiCheck',r.read())
                req=Request(base+'/api/jobs',data=json.dumps(payload(3)).encode(),headers={'Idempotency-Key':'test-key-http','Content-Type':'application/json'})
                with urlopen(req,timeout=5) as r:st=json.load(r);self.assertEqual(r.status,202)
                with patch('worker.worker.Store',return_value=store):execute(store.queue[0])
                with urlopen(base+'/api/jobs/'+st['job_id']+'/results',timeout=5) as r:self.assertEqual(len(json.load(r)),3)
        finally:server.shutdown();server.server_close();t.join()
    def test_environment_info(self):
        server=ThreadingHTTPServer(('127.0.0.1',0),app.Handler)
        t=threading.Thread(target=server.serve_forever,daemon=True);t.start()
        try:
            url=f'http://127.0.0.1:{server.server_port}/api/info'
            for value,expected in [('http://moto:5000','local'),('','aws')]:
                with patch.dict('os.environ',{'PC_ENDPOINT':value}):
                    with urlopen(url,timeout=5) as r:self.assertEqual(json.load(r),{'environment':expected})
        finally:server.shutdown();server.server_close();t.join()

    def test_template(self):
        r=build()['Resources'];self.assertEqual(len([x for x in r.values() if x['Type']=='AWS::EC2::Instance']),4)
        self.assertNotEqual(r['WorkerA']['Properties']['NetworkInterfaces'][0]['SubnetId'],r['WorkerB']['Properties']['NetworkInterfaces'][0]['SubnetId'])
        self.assertEqual(r['WorkerA']['Properties']['IamInstanceProfile'],'LabInstanceProfile')
        self.assertFalse(any(x['Type'].startswith('AWS::IAM') for x in r.values()))
        self.assertEqual(r['Queue']['Properties']['VisibilityTimeout'],60)

if __name__=='__main__':unittest.main()
