"""Consumidor SQS: um lote por processo, heartbeat e confirmação após persistir."""
import json
import logging
import multiprocessing
import os
import socket
import time
from concurrent.futures import ProcessPoolExecutor, wait, FIRST_COMPLETED
from datetime import datetime, timezone
from common.store import Store
from common.similarity import calculate
from common import config as c

LOG=logging.getLogger('worker')


def execute(message):
    store=Store(); job=message['job_id']; batch=message['batch_id']
    if store.is_done(job,batch): return 'duplicate'
    data=store.get_json(f'inputs/{job}.json')
    host=os.getenv('PC_WORKER_ID',socket.gethostname())
    store.started(job,batch,host,os.getpid(),datetime.now(timezone.utc).isoformat())
    LOG.info('INICIO job=%s lote=%s host=%s pid=%s',job,batch,host,os.getpid())
    rows=calculate(data['documents'],message['pairs'],data['work_factor'])
    store.put_json(f'results/{job}/{batch}.json',rows)
    store.finish(job,batch,len(rows),host,os.getpid(),datetime.now(timezone.utc).isoformat())
    LOG.info('FIM job=%s lote=%s pares=%s',job,batch,len(rows))
    return 'completed'


def run():
    if not 1<=c.WORKERS<=10 or c.VISIBILITY<30: raise ValueError('Configuração de worker inválida')
    store=Store(); pending={}
    with ProcessPoolExecutor(max_workers=c.WORKERS, mp_context=multiprocessing.get_context("spawn")) as pool:
        while True:
            try:
                for future,(receipt,renewed) in list(pending.items()):
                    if future.done():
                        try:
                            outcome=future.result(); store.ack(receipt); LOG.info('ACK %s',outcome)
                        except Exception: LOG.exception('Lote sem ACK: voltará à fila')
                        del pending[future]
                    elif time.monotonic()-renewed>=c.VISIBILITY/3:
                        store.renew(receipt); pending[future]=(receipt,time.monotonic())
                free=c.WORKERS-len(pending)
                # Long polling apenas sem tarefas ativas: não bloqueia heartbeat.
                if free and not pending:
                    for m in store.receive(free):
                        try:
                            future=pool.submit(execute,json.loads(m['Body']))
                            pending[future]=(m['ReceiptHandle'],time.monotonic())
                        except Exception: LOG.exception('Mensagem inválida; sem ACK')
                else:
                    if pending: wait(pending,timeout=1,return_when=FIRST_COMPLETED)
            except Exception:
                LOG.exception('Falha de rede/consumo; nova iteração em 2 s'); time.sleep(2)

if __name__=='__main__':
    logging.basicConfig(level=logging.INFO,format='%(asctime)s %(process)d %(levelname)s %(message)s')
    run()
