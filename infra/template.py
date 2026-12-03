"""Gera o template CloudFormation, sem criar papéis IAM."""
import json

def ref(x):return {'Ref':x}
def att(x,y):return {'Fn::GetAtt':[x,y]}
def sub(x):return {'Fn::Sub':x}
def resource(typ,**props):return {'Type':'AWS::'+typ,'Properties':props}

def build():
    p={name:{'Type':'String'} for name in ['Vpc','SubnetA','SubnetB','Ami','Bucket','BundleKey','ClientCidr','InstanceType']}
    r={}
    for logical,keys in [('Jobs',['job_id']),('Batches',['job_id','batch_id'])]:
        r[logical]=resource('DynamoDB::Table',BillingMode='PAY_PER_REQUEST',AttributeDefinitions=[{'AttributeName':k,'AttributeType':'S'} for k in keys],KeySchema=[{'AttributeName':k,'KeyType':'HASH' if i==0 else 'RANGE'} for i,k in enumerate(keys)])
    r['Queue']=resource('SQS::Queue',VisibilityTimeout=60,MessageRetentionPeriod=345600,ReceiveMessageWaitTimeSeconds=10,SqsManagedSseEnabled=True)
    r['AlbSG']=resource('EC2::SecurityGroup',GroupDescription='PlagiCheck ALB: client IP only',VpcId=ref('Vpc'),SecurityGroupIngress=[{'IpProtocol':'tcp','FromPort':80,'ToPort':80,'CidrIp':ref('ClientCidr')}])
    r['ApiSG']=resource('EC2::SecurityGroup',GroupDescription='PlagiCheck API: ALB only',VpcId=ref('Vpc'),SecurityGroupIngress=[{'IpProtocol':'tcp','FromPort':8080,'ToPort':8080,'SourceSecurityGroupId':ref('AlbSG')}])
    r['WorkerSG']=resource('EC2::SecurityGroup',GroupDescription='PlagiCheck worker: no inbound',VpcId=ref('Vpc'))
    for name,role,zone in [('ApiA','api','A'),('ApiB','api','B'),('WorkerA','worker','A'),('WorkerB','worker','B')]:
        command='api.app' if role=='api' else 'worker.worker'
        user_data='''#!/bin/bash
set -euxo pipefail
exec > >(tee /var/log/plagicheck-bootstrap.log | logger -t plagicheck-bootstrap -s 2>/dev/console) 2>&1
dnf install -y python3.12 python3.12-pip unzip
mkdir -p /opt/plagicheck
cd /opt/plagicheck
aws s3 cp s3://${Bucket}/${BundleKey} code.zip --region us-east-1
unzip -o code.zip
python3.12 -m venv /opt/plagicheck/venv
/opt/plagicheck/venv/bin/python -m pip install --timeout 60 --retries 5 -r requirements.txt
/opt/plagicheck/venv/bin/python -m pip check
TOKEN=$(curl -fsS --max-time 3 -X PUT -H 'X-aws-ec2-metadata-token-ttl-seconds: 60' http://169.254.169.254/latest/api/token)
INSTANCE=$(curl -fsS --max-time 3 -H "X-aws-ec2-metadata-token: $TOKEN" http://169.254.169.254/latest/meta-data/instance-id)
cat > /etc/systemd/system/plagicheck.service <<SERVICE
[Unit]
Description=PlagiCheck
After=network-online.target
Wants=network-online.target
[Service]
WorkingDirectory=/opt/plagicheck
Environment=PC_BUCKET=${Bucket}
Environment=PC_JOBS=${Jobs}
Environment=PC_BATCHES=${Batches}
Environment=PC_QUEUE=${QueueName}
Environment=PC_WORKER_ID=$INSTANCE
Environment=PC_VISIBILITY=60
Environment=PC_PROCESSES=2
Environment=PYTHONUNBUFFERED=1
ExecStart=/opt/plagicheck/venv/bin/python -m COMMAND
Restart=on-failure
RestartSec=5
StandardOutput=journal+console
StandardError=journal+console
[Install]
WantedBy=multi-user.target
SERVICE
systemctl daemon-reload
systemctl enable --now plagicheck.service
'''.replace('COMMAND',command)
        r[name]=resource('EC2::Instance',ImageId=ref('Ami'),InstanceType=ref('InstanceType'),IamInstanceProfile='LabInstanceProfile',MetadataOptions={'HttpTokens':'required'},NetworkInterfaces=[{'AssociatePublicIpAddress':True,'DeviceIndex':'0','SubnetId':ref('Subnet'+zone),'GroupSet':[ref('ApiSG' if role=='api' else 'WorkerSG')]}],BlockDeviceMappings=[{'DeviceName':'/dev/xvda','Ebs':{'VolumeSize':8,'VolumeType':'gp3','DeleteOnTermination':True,'Encrypted':True}}],Tags=[{'Key':'Name','Value':sub('${AWS::StackName}-'+name)},{'Key':'PlagiCheckRole','Value':role}],UserData={'Fn::Base64':{'Fn::Sub':[user_data,{'QueueName':att('Queue','QueueName')}]}})
    r['Alb']=resource('ElasticLoadBalancingV2::LoadBalancer',Scheme='internet-facing',Type='application',Subnets=[ref('SubnetA'),ref('SubnetB')],SecurityGroups=[ref('AlbSG')],LoadBalancerAttributes=[{'Key':'idle_timeout.timeout_seconds','Value':'120'}])
    r['Targets']=resource('ElasticLoadBalancingV2::TargetGroup',VpcId=ref('Vpc'),Port=8080,Protocol='HTTP',TargetType='instance',HealthCheckPath='/saude',HealthCheckIntervalSeconds=10,HealthyThresholdCount=2,UnhealthyThresholdCount=2,Targets=[{'Id':ref('ApiA')},{'Id':ref('ApiB')}])
    r['Listener']=resource('ElasticLoadBalancingV2::Listener',LoadBalancerArn=ref('Alb'),Port=80,Protocol='HTTP',DefaultActions=[{'Type':'forward','TargetGroupArn':ref('Targets')}])
    outputs={'Url':{'Value':{'Fn::Join':['',['http://',att('Alb','DNSName')]]}},'TargetGroup':{'Value':ref('Targets')},'QueueUrl':{'Value':ref('Queue')},'JobsTable':{'Value':ref('Jobs')},'BatchesTable':{'Value':ref('Batches')}}
    for k in ['ApiA','ApiB','WorkerA','WorkerB']:outputs[k]={'Value':ref(k)}
    return {'AWSTemplateFormatVersion':'2010-09-09','Description':'PlagiCheck - duas APIs e dois workers em duas AZs','Parameters':p,'Resources':r,'Outputs':outputs}

if __name__=='__main__':print(json.dumps(build(),indent=2))
