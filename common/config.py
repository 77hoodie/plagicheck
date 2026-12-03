"""Configuração compartilhada; credenciais reais são resolvidas pelo SDK."""
import os
import boto3
from botocore.config import Config

REGION = 'us-east-1'
BUCKET = os.getenv('PC_BUCKET', 'plagicheck-local')
JOBS = os.getenv('PC_JOBS', 'plagicheck-jobs')
BATCHES = os.getenv('PC_BATCHES', 'plagicheck-batches')
QUEUE = os.getenv('PC_QUEUE', 'plagicheck-lots')
ENDPOINT = os.getenv('PC_ENDPOINT')
VISIBILITY = int(os.getenv('PC_VISIBILITY', '60'))
WORKERS = int(os.getenv('PC_PROCESSES', '2'))

def client(service):
    # O modo local usa apenas credenciais fictícias e endpoint explícito.
    kwargs = dict(region_name=REGION, config=Config(connect_timeout=3,
        read_timeout=20 if service == 'sqs' else 10,
        retries={'mode':'standard','total_max_attempts':3},
        s3={'addressing_style':'path'} if ENDPOINT else None))
    if ENDPOINT:
        kwargs.update(endpoint_url=ENDPOINT, aws_access_key_id='local', aws_secret_access_key='local')
    return boto3.client(service, **kwargs)
