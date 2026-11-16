"""Create a reproducible, credential-free AWS package and bounded launch plan."""
import gzip
import hashlib
import io
import json
from pathlib import Path
import tarfile

ROOT=Path(__file__).resolve().parents[1]


def prepare():
    out=ROOT/'data/global/aws';out.mkdir(parents=True,exist_ok=True)
    config=json.loads((ROOT/'config/global_gar15.json').read_text())
    manifest=json.loads((ROOT/'config/global_overture_manifest.json').read_text())
    if not all(p.get('etag') for p in manifest['partitions']):raise ValueError('Live input ETags required')
    if max(p['bytes'] for p in manifest['partitions'])>=5*1024**3:raise ValueError('Input requires multipart copy support')
    files=[('requirements.txt',ROOT/'requirements.txt'),('config/global_gar15.json',ROOT/'config/global_gar15.json'),
           ('config/global_overture_manifest.json',ROOT/'config/global_overture_manifest.json')]
    for name in ['acquire_inputs.py','gar15.py','global_gar15.py','run_gar15_partition.py','aws_global_worker.py']:
        files.append(('scripts/'+name,ROOT/'scripts'/name))
    for resource in config['resources']:
        p=ROOT/'data/raw/gar15'/resource['member']
        if hashlib.sha256(p.read_bytes()).hexdigest()!=resource['member_sha256']:raise ValueError('Hazard bytes changed')
        files.append(('hazard/'+resource['member'],p))
    bundle=out/'global_package.tar.gz'
    with bundle.open('wb') as stream,gzip.GzipFile(filename='',mode='wb',fileobj=stream,mtime=0) as compressed:
        with tarfile.open(fileobj=compressed,mode='w') as archive:
            for name,path in sorted(files):
                data=path.read_bytes();info=tarfile.TarInfo(name);info.size=len(data);info.mode=0o644;info.mtime=0
                archive.addfile(info,io.BytesIO(data))
    sha=hashlib.sha256(bundle.read_bytes()).hexdigest()
    plan={'status':'prepared_not_launched_budget_required','account_id':'884776996556','region':'us-west-2',
          'bucket':'jianzbit-cyclone-884776996556-usw2','instance_type':'c7i.4xlarge',
          'ami_id':'ami-0346507e743a5ffc6','ami_source':'Canonical Ubuntu24.04 public SSM parameter, version81',
          'release':manifest['release'],'source_partitions':manifest['partition_count'],'source_features':manifest['total_rows'],
          'source_bytes':manifest['total_bytes'],'source_manifest_sha256':hashlib.sha256((ROOT/'config/global_overture_manifest.json').read_bytes()).hexdigest(),
          'processes':8,'max_runtime_seconds':43200,'volume_gb':64,'output_cap_bytes':400*1024**3,
          'partition_output_cap_bytes':2*1024**3,'archive_original_overture_inputs':True,
          'bundle_sha256':sha,'bundle_bytes':bundle.stat().st_size,'run_prefix':'runs/global-'+sha[:16],
          'package_key':'packages/global-'+sha+'.tar.gz','plan_key':'plans/global-'+sha+'.json',
          'price_evidence':{'source':'AWS Price List GetProducts,2026-11-16','ec2_usd_per_hour':.714,
                            's3_standard_usd_per_GB_month':.023,'gp3_usd_per_GB_month':.08,
                            'public_ipv4_usd_per_hour':.005},
          'expected_runtime_hours_scenario':[2,6],
          'max_compute_cost_usd':.714*12,
          'max_first_month_storage_cost_usd':(manifest['total_bytes']+400*1024**3)/1e9*.023,
          'max_volume_12h_cost_usd':64*.08*12/720,
          'requested_project_budget_usd':30,
          'budget_scope':'First12h compute plus up to one month of project S3 storage and small request/network/volume reserve; excludes tax and other account workloads. Runtime/output guards are not an AWS invoice hard cap.',
          'continuing_storage':'Inputs and results remain private in S3; full retained inputs plus capped outputs cost up to about17USD/month at these rates until owner changes retention.',
          'no_BIT_shared_changes':True,'country_class_input':False}
    (out/'launch_plan.json').write_text(json.dumps(plan,indent=2)+'\n')
    return plan


if __name__=='__main__':print(json.dumps(prepare(),indent=2))
