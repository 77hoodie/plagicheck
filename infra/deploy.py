"""Automação AWS Academy. Executar como módulo na raiz, com credenciais temporárias."""
import argparse, hashlib, io, ipaddress, json, re, time, zipfile
from pathlib import Path
import boto3
from botocore.config import Config
from botocore.exceptions import ClientError
from infra.template import build

ROOT=Path(__file__).resolve().parents[1]
REGION='us-east-1'
CONF=Config(connect_timeout=5,read_timeout=30,retries={'mode':'standard','total_max_attempts':3})

def clients(profile):
    session=boto3.Session(profile_name=profile,region_name=REGION)
    return {k:session.client(k,config=CONF) for k in ['sts','s3','ec2','cloudformation','elbv2']}

def stack_info(cf,name):
    try:return cf.describe_stacks(StackName=name)['Stacks'][0]
    except ClientError as e:
        if e.response['Error']['Code']=='ValidationError' and 'does not exist' in str(e):return None
        raise

def bundle():
    buffer=io.BytesIO()
    with zipfile.ZipFile(buffer,'w',zipfile.ZIP_DEFLATED) as z:
        paths=[ROOT/'requirements.txt']
        for folder in ['api','worker','common']:
            paths.extend(p for p in (ROOT/folder).rglob('*') if p.is_file() and p.suffix in ('.py','.html','.js','.css'))
        for p in sorted(paths):
            info=zipfile.ZipInfo(p.relative_to(ROOT).as_posix(),date_time=(2026,1,1,0,0,0));info.compress_type=zipfile.ZIP_DEFLATED;z.writestr(info,p.read_bytes())
    return buffer.getvalue()

def network(ec2):
    vpcs=ec2.describe_vpcs(Filters=[{'Name':'is-default','Values':['true']}])['Vpcs']
    if not vpcs:raise SystemExit('VPC padrão inexistente. Solicite orientação antes de criar rede extra.')
    vpc=vpcs[0]['VpcId'];subs=ec2.describe_subnets(Filters=[{'Name':'vpc-id','Values':[vpc]},{'Name':'default-for-az','Values':['true']},{'Name':'state','Values':['available']}])['Subnets']
    # Em uma VPC padrão, sub-redes padrão normalmente têm rota ao internet gateway.
    chosen={}
    for s in sorted(subs,key=lambda s:s['AvailabilityZone']):
        if s['AvailableIpAddressCount']<10:continue
        tables=ec2.describe_route_tables(Filters=[{'Name':'association.subnet-id','Values':[s['SubnetId']]}])['RouteTables']
        if not tables:tables=ec2.describe_route_tables(Filters=[{'Name':'vpc-id','Values':[vpc]},{'Name':'association.main','Values':['true']}])['RouteTables']
        if any(rt.get('DestinationCidrBlock')=='0.0.0.0/0' and rt.get('GatewayId','').startswith('igw-') and rt.get('State')=='active' for t in tables for rt in t['Routes']):chosen[s['AvailabilityZone']]=s['SubnetId']
    if len(chosen)<2:raise SystemExit('Necessárias duas sub-redes públicas padrão em zonas distintas.')
    return vpc,list(chosen.values())[:2]

def bucket_name(account,name):return f'pc-{account}-{name.lower()}'

def ensure_bucket(s3,bucket):
    try:s3.head_bucket(Bucket=bucket)
    except ClientError as e:
        if e.response['Error']['Code'] not in ('404','NoSuchBucket'):raise
        s3.create_bucket(Bucket=bucket)
    s3.put_public_access_block(Bucket=bucket,PublicAccessBlockConfiguration={k:True for k in ['BlockPublicAcls','IgnorePublicAcls','BlockPublicPolicy','RestrictPublicBuckets']})
    s3.put_bucket_encryption(Bucket=bucket,ServerSideEncryptionConfiguration={'Rules':[{'ApplyServerSideEncryptionByDefault':{'SSEAlgorithm':'AES256'}}]})
    s3.put_bucket_tagging(Bucket=bucket,Tagging={'TagSet':[{'Key':'Project','Value':'PlagiCheck'}]})

def outputs(stack):return {o['OutputKey']:o['OutputValue'] for o in stack.get('Outputs',[])}

def show(stack):
    print('Stack:',stack['StackStatus']);print(json.dumps(outputs(stack),indent=2))

def deploy(cs,name,bucket,a):
    cf,ec2,s3=cs['cloudformation'],cs['ec2'],cs['s3'];existing=stack_info(cf,name)
    data=bundle();key='deploy/'+hashlib.sha256(data).hexdigest()+'.zip'
    if existing:
        old={p['ParameterKey']:p['ParameterValue'] for p in existing.get('Parameters',[])}
        if existing['StackStatus'] not in ('CREATE_COMPLETE','UPDATE_COMPLETE'):raise SystemExit('Stack não está pronta; consulte status ou remova antes de repetir.')
        if old.get('BundleKey')!=key:raise SystemExit('Código alterado. Faça destroy e deploy para reinstalar (perde dados de teste).')
        # Permite mudar IP do cliente sem reinstalar EC2.
        if old.get('ClientCidr')!=a.cidr:
            cf.update_stack(StackName=name,UsePreviousTemplate=True,Parameters=[{'ParameterKey':k,'ParameterValue':a.cidr} if k=='ClientCidr' else {'ParameterKey':k,'UsePreviousValue':True} for k in old]);cf.get_waiter('stack_update_complete').wait(StackName=name,WaiterConfig={'Delay':15,'MaxAttempts':80})
        show(stack_info(cf,name));return
    vpc,subs=network(ec2)
    images=ec2.describe_images(Owners=['amazon'],Filters=[{'Name':'name','Values':['al2023-ami-2023.*-x86_64']},{'Name':'state','Values':['available']},{'Name':'architecture','Values':['x86_64']},{'Name':'root-device-type','Values':['ebs']}])['Images']
    if not images:raise SystemExit('AMI Amazon Linux 2023 não localizada.')
    ami=max(images,key=lambda i:i['CreationDate'])['ImageId']
    cf.validate_template(TemplateBody=json.dumps(build()))
    ensure_bucket(s3,bucket);s3.put_object(Bucket=bucket,Key=key,Body=data)
    params=dict(Vpc=vpc,SubnetA=subs[0],SubnetB=subs[1],Ami=ami,Bucket=bucket,BundleKey=key,ClientCidr=a.cidr,InstanceType=a.instance_type)
    cf.create_stack(StackName=name,TemplateBody=json.dumps(build()),Parameters=[{'ParameterKey':k,'ParameterValue':v} for k,v in params.items()],Tags=[{'Key':'Project','Value':'PlagiCheck'}])
    print('Stack enviada; acompanhe CloudFormation > Events. Aguarde conclusão e health checks.',flush=True)
    cf.get_waiter('stack_create_complete').wait(StackName=name,WaiterConfig={'Delay':15,'MaxAttempts':80});show(stack_info(cf,name))

def destroy(cs,name,bucket):
    cf,s3=cs['cloudformation'],cs['s3'];stack=stack_info(cf,name)
    if stack:
        cf.delete_stack(StackName=name);cf.get_waiter('stack_delete_complete').wait(StackName=name,WaiterConfig={'Delay':15,'MaxAttempts':80})
    try:
        # Bucket exclusivo, criado sem versionamento; não apaga buckets de outros projetos.
        tags=s3.get_bucket_tagging(Bucket=bucket)['TagSet']
        if {'Key':'Project','Value':'PlagiCheck'} not in tags:raise SystemExit('Bucket sem tag esperada; não será apagado.')
        for page in s3.get_paginator('list_objects_v2').paginate(Bucket=bucket):
            keys=[{'Key':o['Key']} for o in page.get('Contents',[])]
            if keys:
                r=s3.delete_objects(Bucket=bucket,Delete={'Objects':keys,'Quiet':True})
                if r.get('Errors'):raise RuntimeError(r['Errors'])
        s3.delete_bucket(Bucket=bucket)
    except ClientError as e:
        if e.response['Error']['Code'] not in ('NoSuchBucket','404'):raise
    print('Remoção concluída. Confira no console se não restaram recursos.')

def main():
    p=argparse.ArgumentParser();p.add_argument('action',choices=['deploy','status','start','stop','destroy','template']);p.add_argument('--profile');p.add_argument('--stack',default='plagicheck');p.add_argument('--cidr');p.add_argument('--instance-type',choices=['t3.micro','t3.small','t3.medium'],default='t3.micro');p.add_argument('--yes',action='store_true');a=p.parse_args()
    if a.action=='template':print(json.dumps(build(),indent=2));return
    if not re.fullmatch('[a-z][a-z0-9-]{2,23}',a.stack):p.error('Nome de stack inválido.')
    if a.action=='deploy':
        try:
            ip=ipaddress.ip_network(a.cidr or '',strict=True)
            if ip.version!=4 or ip.prefixlen!=32:raise ValueError()
        except ValueError:p.error('Informe --cidr SEU_IP_PUBLICO/32, nunca 0.0.0.0/0.')
    cs=clients(a.profile);account=cs['sts'].get_caller_identity()['Account'];bucket=bucket_name(account,a.stack)
    print('Conta AWS:',account,'Região:',REGION,'Stack:',a.stack,'Bucket:',bucket)
    if a.action in ('deploy','destroy','start','stop') and not a.yes:
        if input('Confirme digitando o nome da stack: ')!=a.stack:raise SystemExit('Cancelado.')
    if a.action=='deploy':deploy(cs,a.stack,bucket,a)
    elif a.action=='destroy':destroy(cs,a.stack,bucket)
    else:
        st=stack_info(cs['cloudformation'],a.stack)
        if not st:raise SystemExit('Stack inexistente.')
        show(st);out=outputs(st)
        if a.action=='status':
            if out.get('TargetGroup'):print(json.dumps(cs['elbv2'].describe_target_health(TargetGroupArn=out['TargetGroup'])['TargetHealthDescriptions'],default=str,indent=2))
            ids=[out[k] for k in ['ApiA','ApiB','WorkerA','WorkerB'] if k in out]
            if ids:
                r=cs['ec2'].describe_instances(InstanceIds=ids)
                for reservation in r['Reservations']:
                    for i in reservation['Instances']:print(i['InstanceId'],i['Placement']['AvailabilityZone'],i['State']['Name'])
        else:
            ids=[out[k] for k in ['ApiA','ApiB','WorkerA','WorkerB'] if k in out]
            getattr(cs['ec2'],a.action+'_instances')(InstanceIds=ids);print('Solicitação enviada. STOP não elimina custos de ALB/EBS; prefira destroy após exportar evidências.')

if __name__=='__main__':main()
