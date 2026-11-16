"""Review by default. Apply only with an explicit accepted project budget."""
import argparse
import base64
import json
import math
from pathlib import Path
import shlex
import subprocess
import time

from prepare_global_aws import prepare, ROOT


def call(*args):
    p=subprocess.run(['aws',*args,'--region','us-west-2','--output','json'],capture_output=True,text=True,check=True)
    return json.loads(p.stdout) if p.stdout.strip() else {}


def optional(*args, missing):
    try:return call(*args)
    except subprocess.CalledProcessError as e:
        if any(x in e.stderr for x in missing):return None
        raise


def resources(plan):
    sha=plan['bundle_sha256'];name='jianzbit-cyclone-'+sha[:12]
    trust={'Version':'2012-10-17','Statement':[{'Effect':'Allow','Principal':{'Service':'ec2.amazonaws.com'},'Action':'sts:AssumeRole'}]}
    policy={'Version':'2012-10-17','Statement':[
        {'Effect':'Allow','Action':['s3:ListBucket','s3:GetBucketLocation'],'Resource':'arn:aws:s3:::'+plan['bucket']},
        {'Effect':'Allow','Action':['s3:GetObject','s3:PutObject'],'Resource':'arn:aws:s3:::'+plan['bucket']+'/*'},
        {'Effect':'Allow','Action':'s3:GetObject','Resource':'arn:aws:s3:::overturemaps-us-west-2/release/'+plan['release']+'/theme=buildings/type=building/*'}]}
    bootstrap=f'''#!/bin/bash
set -euo pipefail
cleanup() {{
  if command -v aws >/dev/null && [ -f /var/tmp/cyclone/worker.log ]; then
    aws s3 cp /var/tmp/cyclone/worker.log s3://{plan['bucket']}/{plan['run_prefix']}/worker.log || true
  fi
  /sbin/shutdown -h now
}}
trap cleanup EXIT
systemd-run --unit=cyclone-deadline --on-active={plan['max_runtime_seconds']}s /sbin/shutdown -h now
export DEBIAN_FRONTEND=noninteractive
export AWS_DEFAULT_REGION=us-west-2 AWS_RETRY_MODE=standard AWS_MAX_ATTEMPTS=3
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
apt-get update -q
apt-get install -y python3-venv awscli
mkdir -p /opt/cyclone /var/tmp/cyclone
cd /opt/cyclone
aws s3api get-object --bucket {shlex.quote(plan['bucket'])} --key {shlex.quote(plan['package_key'])} /var/tmp/cyclone/package.tar.gz >/dev/null
echo '{sha}  /var/tmp/cyclone/package.tar.gz' | sha256sum --check
tar -xzf /var/tmp/cyclone/package.tar.gz -C /opt/cyclone
aws s3api get-object --bucket {shlex.quote(plan['bucket'])} --key {shlex.quote(plan['plan_key'])} /opt/cyclone/launch_plan.json >/dev/null
python3 -m venv /opt/cyclone/venv
/opt/cyclone/venv/bin/pip install --disable-pip-version-check -r requirements.txt
/opt/cyclone/venv/bin/python -u scripts/aws_global_worker.py launch_plan.json > /var/tmp/cyclone/worker.log 2>&1
aws s3 cp /var/tmp/cyclone/worker.log s3://{plan['bucket']}/{plan['run_prefix']}/worker.log
'''
    request={'ImageId':plan['ami_id'],'InstanceType':plan['instance_type'],'MinCount':1,'MaxCount':1,
             'ClientToken':sha,'IamInstanceProfile':{'Name':name},
             'InstanceInitiatedShutdownBehavior':'terminate',
             'MetadataOptions':{'HttpTokens':'required','HttpEndpoint':'enabled'},
             'BlockDeviceMappings':[{'DeviceName':'/dev/sda1','Ebs':{'VolumeType':'gp3','VolumeSize':plan['volume_gb'],'DeleteOnTermination':True,'Encrypted':True}}],
             'NetworkInterfaces':[{'DeviceIndex':0,'SubnetId':'subnet-0ba61e0246b49f03a','AssociatePublicIpAddress':True,'Groups':['RESOLVED_TASK_SECURITY_GROUP']}],
             'TagSpecifications':[{'ResourceType':'instance','Tags':[{'Key':'Name','Value':name},{'Key':'Project','Value':'jianzbit-cyclone-global'},{'Key':'BundleSHA256','Value':sha}]}]}
    return name,trust,policy,bootstrap,request


def launch(accepted_budget=None, apply=False):
    plan=prepare();out=ROOT/'data/global/aws';name,trust,policy,bootstrap,request=resources(plan)
    for filename,value in [('trust_policy.json',trust),('worker_policy.json',policy),('run_instances.json',request)]:
        (out/filename).write_text(json.dumps(value,indent=2)+'\n')
    (out/'bootstrap.sh').write_text(bootstrap)
    if not apply:
        return {'status':'dry_run_no_AWS_mutations','plan':plan,'review_files':str(out),
                'will_create':['one dedicated private encrypted S3 bucket','one EC2-only role/profile with access only to this bucket and public Overture inputs',
                               'one task security group with no inbound ports','one bounded EC2 instance with encrypted temporary disk, automatic termination and no SSH key']}
    if accepted_budget is None or not math.isfinite(accepted_budget) or accepted_budget<plan['requested_project_budget_usd']:
        raise ValueError('Explicit accepted project budget is required before paid execution')
    head=subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT,text=True).strip()
    code=['requirements.txt','config/global_gar15.json','config/global_overture_manifest.json']+[
        'scripts/'+name for name in ['acquire_inputs.py','gar15.py','global_gar15.py','run_gar15_partition.py',
                                     'aws_global_worker.py','prepare_global_aws.py','launch_global_aws.py']]
    for name_in_git in code:
        if subprocess.check_output(['git','show',head+':'+name_in_git],cwd=ROOT)!=(ROOT/name_in_git).read_bytes():
            raise ValueError('Commit the exact execution snapshot before paid launch: '+name_in_git)
    plan['git_code_commit']=head
    identity=call('sts','get-caller-identity')
    if identity['Account']!=plan['account_id']:raise ValueError('AWS account mismatch; refuse cross-account deployment')
    quota=call('service-quotas','get-service-quota','--service-code','ec2','--quota-code','L-1216C47A')['Quota']['Value']
    if quota<16:raise ValueError('Insufficient vCPU quota; no automatic quota expansion')
    running=call('ec2','describe-instances','--filters','Name=instance-state-name,Values=pending,running')
    used=sum(i.get('CpuOptions',{}).get('CoreCount',0)*i.get('CpuOptions',{}).get('ThreadsPerCore',1)
             for r in running['Reservations'] for i in r['Instances'])
    if used:raise ValueError('Existing regional workload found; review remaining capacity before launching this plan')
    image=call('ec2','describe-images','--image-ids',plan['ami_id'])['Images'][0]
    if image['OwnerId']!='099720109477' or image['State']!='available':raise ValueError('Pinned Canonical image identity changed')
    head=optional('s3api','head-bucket','--bucket',plan['bucket'],'--expected-bucket-owner',plan['account_id'],missing=['404','Not Found','NoSuchBucket'])
    if head is None:
        call('s3api','create-bucket','--bucket',plan['bucket'],'--create-bucket-configuration','LocationConstraint=us-west-2')
    call('s3api','put-public-access-block','--bucket',plan['bucket'],'--public-access-block-configuration',
         'BlockPublicAcls=true,IgnorePublicAcls=true,BlockPublicPolicy=true,RestrictPublicBuckets=true')
    call('s3api','put-bucket-encryption','--bucket',plan['bucket'],'--server-side-encryption-configuration',
         json.dumps({'Rules':[{'ApplyServerSideEncryptionByDefault':{'SSEAlgorithm':'AES256'}}]}))
    call('s3api','put-bucket-ownership-controls','--bucket',plan['bucket'],'--ownership-controls',
         json.dumps({'Rules':[{'ObjectOwnership':'BucketOwnerEnforced'}]}))
    call('s3api','put-bucket-tagging','--bucket',plan['bucket'],'--tagging',json.dumps({'TagSet':[{'Key':'Project','Value':'jianzbit-cyclone-global'}]}))
    description='Private cyclone worker bundle '+plan['bundle_sha256']
    role=optional('iam','get-role','--role-name',name,missing=['NoSuchEntity'])
    if role is None:call('iam','create-role','--role-name',name,'--assume-role-policy-document',json.dumps(trust),'--description',description)
    elif role['Role'].get('Description')!=description:raise ValueError('Role name belongs to another work item')
    existing=optional('iam','get-role-policy','--role-name',name,'--policy-name','CycloneDatasetOnly',missing=['NoSuchEntity'])
    if existing and existing['PolicyDocument']!=policy:raise ValueError('Existing role policy differs; refuse silent permission change')
    if existing is None:call('iam','put-role-policy','--role-name',name,'--policy-name','CycloneDatasetOnly','--policy-document',json.dumps(policy))
    profile=optional('iam','get-instance-profile','--instance-profile-name',name,missing=['NoSuchEntity'])
    if profile is None:
        call('iam','create-instance-profile','--instance-profile-name',name)
        call('iam','add-role-to-instance-profile','--instance-profile-name',name,'--role-name',name)
    elif [r['RoleName'] for r in profile['InstanceProfile']['Roles']]!=[name]:raise ValueError('Instance profile role differs')
    groups=call('ec2','describe-security-groups','--filters','Name=group-name,Values='+name)['SecurityGroups']
    if groups:
        group=groups[0]
        if group['VpcId']!='vpc-0ec36e444e17b33eb':raise ValueError('Task security group VPC differs')
        if group['IpPermissions']:raise ValueError('Existing task security group has inbound rules; review instead of silently reusing')
        sg=group['GroupId']
    else:
        sg=call('ec2','create-security-group','--group-name',name,'--description','Private cyclone worker, no inbound ports','--vpc-id','vpc-0ec36e444e17b33eb')['GroupId']
        call('ec2','revoke-security-group-egress','--group-id',sg,'--ip-permissions',json.dumps([{'IpProtocol':'-1','IpRanges':[{'CidrIp':'0.0.0.0/0'}]}]))
        call('ec2','authorize-security-group-egress','--group-id',sg,'--ip-permissions',json.dumps([
            {'IpProtocol':'tcp','FromPort':port,'ToPort':port,'IpRanges':[{'CidrIp':'0.0.0.0/0'}]} for port in [80,443]]))
    request['NetworkInterfaces'][0]['Groups']=[sg]
    plan.update({'accepted_project_budget_usd':accepted_budget,'status':'authorized_launch_requested'})
    (out/'launch_plan.json').write_text(json.dumps(plan,indent=2)+'\n')
    for local,key in [(out/'global_package.tar.gz',plan['package_key']),(out/'launch_plan.json',plan['plan_key'])]:
        call('s3api','put-object','--bucket',plan['bucket'],'--key',key,'--body',str(local),'--server-side-encryption','AES256')
    time.sleep(10) # IAM profile propagation; no compute has started yet.
    (out/'run_instances.json').write_text(json.dumps(request,indent=2)+'\n')
    # The documented CLI file parameter performs its own base64 encoding.
    response=call('ec2','run-instances','--cli-input-json','file://'+str(out/'run_instances.json'),
                  '--user-data','file://'+str(out/'bootstrap.sh'))
    instance=response['Instances'][0]['InstanceId']
    registered=call('ec2','describe-instance-attribute','--instance-id',instance,'--attribute','userData')
    if base64.b64decode(registered.get('UserData',{}).get('Value',''))!=bootstrap.encode():
        call('ec2','terminate-instances','--instance-ids',instance)
        raise ValueError('Bootstrap bytes differ; terminated only the newly created task instance')
    receipt={'instance_id':instance,'bucket':plan['bucket'],'run_prefix':plan['run_prefix'],
             'account_id':plan['account_id'],'region':plan['region'],'bundle_sha256':plan['bundle_sha256'],
             'max_runtime_seconds':plan['max_runtime_seconds'],'accepted_project_budget_usd':accepted_budget}
    (out/'launch_receipt.json').write_text(json.dumps(receipt,indent=2)+'\n')
    return receipt


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--apply',action='store_true');p.add_argument('--accepted-budget-usd',type=float)
    args=p.parse_args();print(json.dumps(launch(args.accepted_budget_usd,args.apply),indent=2))
