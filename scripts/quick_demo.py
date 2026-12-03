"""Demonstração local do algoritmo (sem Docker, boto3, internet ou AWS)."""
import argparse,time
from pathlib import Path
from concurrent.futures import ProcessPoolExecutor
from multiprocessing import get_context
from common.similarity import calculate,blocks

def main():
    p=argparse.ArgumentParser();p.add_argument('--data',default='data/sample');p.add_argument('--processes',type=int,default=2);p.add_argument('--factor',type=int,default=1);a=p.parse_args()
    docs=[{'name':f.name,'text':f.read_text(encoding='utf-8')} for f in sorted(Path(a.data).glob('*.txt'))]
    if len(docs)!=60 or not 1<=a.processes<=16 or not 1<=a.factor<=1000:p.error('Use 60 arquivos, 1 a 16 processos, fator 1 a 1000.')
    start=time.monotonic()
    with ProcessPoolExecutor(max_workers=a.processes,mp_context=get_context('spawn')) as pool:
        futures=[pool.submit(calculate,docs,b,a.factor) for b in blocks(len(docs))];rows=[r for f in futures for r in f.result()]
    print(f'{len(rows)} pares; {a.processes} processos; {time.monotonic()-start:.3f}s (apenas local).')
    for r in sorted(rows,key=lambda r:-r['similarity'])[:12]:print(f"{r['a']} × {r['b']}: {r['similarity']:.2f}%")
if __name__=='__main__':main()
