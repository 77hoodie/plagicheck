"""Mede uma amostra real de CPU; não substitui benchmark distribuído."""
import argparse,time
from pathlib import Path
from common.similarity import blocks,calculate

def main():
    p=argparse.ArgumentParser();p.add_argument('--data',default='data/sample');p.add_argument('--factor',type=int,default=100);a=p.parse_args()
    docs=[{'name':f.name,'text':f.read_text(encoding='utf-8')} for f in sorted(Path(a.data).glob('*.txt'))]
    if len(docs)!=60 or not 1<=a.factor<=1000:p.error('Use 60 textos e fator de 1 a 1000.')
    groups=blocks(len(docs));start=time.monotonic();calculate(docs,groups[0],a.factor);elapsed=time.monotonic()-start
    print(f'Um lote: {elapsed:.3f} s com fator {a.factor}. Estimativa puramente CPU serial: {elapsed*len(groups):.1f} s. Calibre novamente na AWS.')
if __name__=='__main__':main()
