"""Regras da API, independentes do servidor HTTP."""
from datetime import datetime, timezone
import hashlib
import re
from common.similarity import blocks
from common.store import encode


def now(): return datetime.now(timezone.utc).isoformat()


class Invalid(ValueError): pass
class Conflict(ValueError): pass


def validate(payload):
    if not isinstance(payload, dict): raise Invalid('JSON deve ser um objeto.')
    docs = payload.get('documents')
    factor = payload.get('work_factor', 1)
    if type(factor) is not int or not 1 <= factor <= 1000:
        raise Invalid('work_factor deve ser inteiro de 1 a 1000.')
    if not isinstance(docs, list) or not 2 <= len(docs) <= 100:
        raise Invalid('Envie de 2 a 100 arquivos TXT.')
    clean = []
    names = set()
    total = 0
    for d in docs:
        if not isinstance(d, dict): raise Invalid('Documento inválido.')
        name, text = d.get('name'), d.get('text')
        if not isinstance(name, str) or not name.lower().endswith('.txt') or len(name)>180 or re.search(r'[/\\\x00-\x1f]',name):
            raise Invalid('Nome de arquivo TXT inválido.')
        if name.casefold() in names: raise Invalid('Nomes de arquivos precisam ser únicos.')
        if not isinstance(text,str) or not text.strip(): raise Invalid('Texto vazio ou inválido.')
        size = len(text.encode('utf-8'))
        if size > 256*1024: raise Invalid('Máximo de 256 KiB por texto.')
        total += size
        if total > 8*1024*1024: raise Invalid('Máximo de 8 MiB de texto por pedido.')
        names.add(name.casefold()); clean.append({'name':name,'text':text})
    return {'documents':sorted(clean,key=lambda d:d['name']), 'work_factor':factor}


def submit(store, key, payload):
    if not isinstance(key,str) or not re.fullmatch(r'[A-Za-z0-9_.:-]{8,128}',key):
        raise Invalid('Cabeçalho Idempotency-Key obrigatório (8 a 128 caracteres ASCII).')
    data = validate(payload)
    digest = hashlib.sha256(encode(data)).hexdigest()
    job = hashlib.sha256(key.encode()).hexdigest()[:32]
    groups = blocks(len(data['documents']))
    saved = store.reserve(job, digest, len(groups), len(data['documents']), data['work_factor'], now())
    if saved['digest'] != digest:
        raise Conflict('Chave já usada com conteúdo diferente. Gere uma nova chave.')
    if not saved['queued']:
        store.put_json(f'inputs/{job}.json', data)
        # Se houver interrupção, a repetição reenvia todos os lotes; os workers deduplicam.
        for i, pairs in enumerate(groups):
            store.send({'job_id':job,'batch_id':f'{i:04d}', 'pairs':[list(p) for p in pairs]})
        store.mark_queued(job)
    return status(store,job)


def status(store, job):
    saved = store.get_job(job)
    if not saved: return None
    done, active = store.snapshot(job)
    total = int(saved['total']); count = int(saved['count'])
    pairs = sum(int(b['count']) for b in done)
    state = 'completed' if len(done)==total and pairs==count*(count-1)//2 else ('processing' if done else ('queued' if saved['queued'] else 'submitting'))
    return {'job_id':job,'created':saved['created'],'state':state,'documents':count,
            'total_batches':total,'done_batches':len(done),'total_pairs':count*(count-1)//2,
            'done_pairs':pairs,'work_factor':int(saved['factor']), 'batches':done,'active':active}


def results(store, job):
    st = status(store,job)
    if not st: return None
    if st['state'] != 'completed': raise Conflict('A análise ainda não terminou.')
    items = []
    for batch in st['batches']:
        items.extend(store.get_json(f'results/{job}/{batch["batch_id"]}.json'))
    if len(items)!=st['total_pairs'] or len({(r['a'],r['b']) for r in items})!=len(items):
        raise RuntimeError('Resultados inconsistentes.')
    return sorted(items,key=lambda r:(-r['similarity'],r['a'],r['b']))
