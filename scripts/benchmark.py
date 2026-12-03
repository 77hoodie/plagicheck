"""Cliente HTTP: timeout e retry limitados, mede tempo de ponta a ponta."""
import argparse,json,time,uuid,urllib.request,urllib.error,csv
from pathlib import Path
from collections import Counter

def request(url,payload=None,key=None):
    headers={'Content-Type':'application/json'}
    if key:headers['Idempotency-Key']=key
    for i in range(3):
        try:
            req=urllib.request.Request(url,data=json.dumps(payload).encode() if payload is not None else None,headers=headers)
            with urllib.request.urlopen(req,timeout=60) as r:return json.load(r)
        except urllib.error.HTTPError as e:
            if e.code<500:raise RuntimeError(e.read().decode()) from e
            if i==2:raise
        except (OSError,TimeoutError):
            if i==2:raise
        time.sleep(.5*2**i)

def main():
    p=argparse.ArgumentParser();p.add_argument('--url',default='http://localhost:8080');p.add_argument('--data',default='data/sample');p.add_argument('--factor',type=int,default=1);p.add_argument('--label',default='teste');p.add_argument('--deadline',type=int,default=900);p.add_argument('--repeat',action='store_true');a=p.parse_args()
    files=sorted(Path(a.data).glob('*.txt'));docs=[{'name':f.name,'text':f.read_text(encoding='utf-8')} for f in files]
    if len(docs)!=60:raise SystemExit('O benchmark requer 60 arquivos.')
    payload={'documents':docs,'work_factor':a.factor};key=uuid.uuid4().hex;url=a.url.rstrip('/')+'/api/jobs';start=time.monotonic();st=request(url,payload,key);job=st['job_id'];print('JOB',job,flush=True)
    if a.repeat:
        assert request(url,payload,key)['job_id']==job;print('Idempotência: mesmo ID.',flush=True)
    while time.monotonic()-start<a.deadline:
        st=request(url+'/'+job);print(st['state'],st['done_pairs'],'/',st['total_pairs'],flush=True)
        if st['state']=='completed':break
        time.sleep(1)
    else:raise SystemExit('Prazo excedido; verifique fila, workers e logs.')
    seconds=time.monotonic()-start;rows=request(url+'/'+job+'/results');assert len(rows)==1770 and len({(r['a'],r['b']) for r in rows})==1770
    hosts=Counter(b['worker'] for b in st['batches']);print(f'{seconds:.2f} s; lotes por host: {dict(hosts)}; 1770 pares únicos.')
    out=Path('benchmarks');out.mkdir(exist_ok=True);f=out/'runs.csv';new=not f.exists()
    with f.open('a',encoding='utf-8',newline='') as stream:
        w=csv.writer(stream)
        if new:w.writerow(['label','job','factor','seconds','pairs','batches_per_host'])
        w.writerow([a.label,job,a.factor,round(seconds,3),len(rows),json.dumps(hosts)])
if __name__=='__main__':main()
