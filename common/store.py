"""Adaptador AWS; cada método indica a fronteira entre os serviços."""
import json
from botocore.exceptions import ClientError
from common import config as c


def encode(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(',', ':')).encode('utf-8')


def conditional(error):
    return error.response['Error']['Code'] == 'ConditionalCheckFailedException'


class Store:
    def __init__(self):
        self.db = c.client('dynamodb')
        self.s3 = c.client('s3')
        self.sqs = c.client('sqs')
        self.queue = self.sqs.get_queue_url(QueueName=c.QUEUE)['QueueUrl']

    def put_json(self, key, value):
        # Chave determinística + conteúdo imutável. 412 significa que já existe.
        try:
            self.s3.put_object(Bucket=c.BUCKET, Key=key, Body=encode(value),
                               ContentType='application/json', IfNoneMatch='*')
        except ClientError as e:
            if e.response['Error']['Code'] not in ('PreconditionFailed', '412'):
                raise
            if self.get_json(key) != value:
                raise RuntimeError('Conflito de conteúdo imutável: ' + key)

    def get_json(self, key):
        body = self.s3.get_object(Bucket=c.BUCKET, Key=key)['Body']
        try:
            return json.loads(body.read())
        finally:
            body.close()

    def get_job(self, job):
        r = self.db.get_item(TableName=c.JOBS, Key={'job_id':{'S':job}}, ConsistentRead=True)
        return self.decode_job(r.get('Item'))

    @staticmethod
    def decode_job(item):
        return {k: next(iter(v.values())) for k,v in item.items()} if item else None

    def reserve(self, job, digest, total, count, factor, timestamp):
        try:
            self.db.put_item(TableName=c.JOBS, Item={
                'job_id':{'S':job}, 'digest':{'S':digest}, 'total':{'N':str(total)},
                'count':{'N':str(count)}, 'factor':{'N':str(factor)},
                'created':{'S':timestamp}, 'queued':{'BOOL':False}},
                ConditionExpression='attribute_not_exists(job_id)')
        except ClientError as e:
            if not conditional(e): raise
        return self.get_job(job)

    def mark_queued(self, job):
        self.db.update_item(TableName=c.JOBS, Key={'job_id':{'S':job}},
            UpdateExpression='SET queued = :yes', ExpressionAttributeValues={':yes':{'BOOL':True}})

    def send(self, message):
        self.sqs.send_message(QueueUrl=self.queue, MessageBody=encode(message).decode())

    def receive(self, count):
        return self.sqs.receive_message(QueueUrl=self.queue, MaxNumberOfMessages=count,
              WaitTimeSeconds=10, VisibilityTimeout=c.VISIBILITY).get('Messages', [])

    def renew(self, receipt):
        self.sqs.change_message_visibility(QueueUrl=self.queue, ReceiptHandle=receipt,
                                           VisibilityTimeout=c.VISIBILITY)

    def ack(self, receipt):
        self.sqs.delete_message(QueueUrl=self.queue, ReceiptHandle=receipt)

    def is_done(self, job, batch):
        return 'Item' in self.db.get_item(TableName=c.BATCHES, Key={
            'job_id':{'S':job}, 'batch_id':{'S':batch}}, ConsistentRead=True)

    def started(self, job, batch, worker, pid, started):
        self.db.put_item(TableName=c.BATCHES, Item={
            'job_id':{'S':job}, 'batch_id':{'S':'active#'+batch},
            'worker':{'S':worker}, 'pid':{'N':str(pid)}, 'started':{'S':started}})

    def finish(self, job, batch, count, worker, pid, finished):
        try:
            self.db.put_item(TableName=c.BATCHES, Item={
                'job_id':{'S':job}, 'batch_id':{'S':batch}, 'count':{'N':str(count)},
                'worker':{'S':worker}, 'pid':{'N':str(pid)}, 'finished':{'S':finished}},
                ConditionExpression='attribute_not_exists(job_id)')
        except ClientError as e:
            if not conditional(e): raise

    def records(self, job):
        params = dict(TableName=c.BATCHES, KeyConditionExpression='job_id = :j',
                      ExpressionAttributeValues={':j':{'S':job}}, ConsistentRead=True)
        result = []
        while True:
            r = self.db.query(**params)
            result.extend(self.decode_job(i) for i in r['Items'])
            if not r.get('LastEvaluatedKey'): return result
            params['ExclusiveStartKey'] = r['LastEvaluatedKey']

    def snapshot(self, job):
        records = self.records(job)
        completed = [x for x in records if not x['batch_id'].startswith('active#')]
        done = {x['batch_id'] for x in completed}
        active = [dict(x, batch_id=x['batch_id'][7:]) for x in records
                  if x['batch_id'].startswith('active#') and x['batch_id'][7:] not in done]
        return completed, active

    def history(self):
        # Histórico usa leitura forte a cada atualização manual.
        r = self.db.scan(TableName=c.JOBS, Limit=100, ConsistentRead=True)
        return sorted((self.decode_job(i) for i in r['Items']), key=lambda x:x['created'], reverse=True)
