"""Cria recursos SOMENTE no emulador local."""
import time
from common import config as c
from botocore.exceptions import ClientError

def main():
    if not c.ENDPOINT: raise SystemExit('PC_ENDPOINT obrigatório; não executa contra a AWS real.')
    for _ in range(40):
        try: c.client('s3').list_buckets(); break
        except Exception: time.sleep(1)
    else: raise SystemExit('Emulador indisponível.')
    s3=c.client('s3'); db=c.client('dynamodb'); sqs=c.client('sqs')
    s3.create_bucket(Bucket=c.BUCKET)
    for table,keys in [(c.JOBS,['job_id']),(c.BATCHES,['job_id','batch_id'])]:
        try: db.create_table(TableName=table,KeySchema=[{'AttributeName':k,'KeyType':'HASH' if i==0 else 'RANGE'} for i,k in enumerate(keys)],AttributeDefinitions=[{'AttributeName':k,'AttributeType':'S'} for k in keys],BillingMode='PAY_PER_REQUEST')
        except ClientError as e:
            if e.response['Error']['Code']!='ResourceInUseException': raise
    sqs.create_queue(QueueName=c.QUEUE,Attributes={'VisibilityTimeout':str(c.VISIBILITY)})
    print('Recursos locais prontos.')
if __name__=='__main__': main()
