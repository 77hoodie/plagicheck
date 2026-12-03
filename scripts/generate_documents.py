"""Corpus determinístico: cópias conhecidas, variações e textos independentes."""
import argparse
from pathlib import Path
import random


def generate(directory, words=1200, seed=2026):
    directory=Path(directory); directory.mkdir(parents=True,exist_ok=True)
    rng=random.Random(seed)
    vocabulary=[f'termo{i:04d}' for i in range(2500)]
    docs=[]
    for i in range(60):
        topic=['rede','nuvem','dados','segurança','algoritmos','processamento'][i%6]
        text=[topic]+rng.choices(vocabulary,k=words-1)
        if i in (1,11,21): text=docs[i-1].copy()
        if i in (2,12,22):
            text=docs[i-2].copy()
            for pos in rng.sample(range(1,words),max(1,words//25)):text[pos]=rng.choice(vocabulary)
        docs.append(text)
        (directory/f'trabalho_{i+1:02d}.txt').write_text(' '.join(text)+'\n',encoding='utf-8')
    print(f'60 arquivos em {directory}; cópias exatas 01/02, 11/12, 21/22; variações 03, 13, 23.')

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--out',default='data/sample');p.add_argument('--words',type=int,default=1200);a=p.parse_args()
    if not 100<=a.words<=8000:p.error('words deve estar entre 100 e 8000')
    generate(a.out,a.words)
