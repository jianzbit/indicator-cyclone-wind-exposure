"""Inspect only this private run; download compact summaries after its commit marker."""
import json
from pathlib import Path
import subprocess

ROOT=Path(__file__).resolve().parents[1]


def main():
    receipt_path=ROOT/'data/global/aws/launch_receipt.json'
    if not receipt_path.exists():
        print(json.dumps({'status':'not_launched','reason':'no paid launch receipt','prepared_plan':'data/global/aws/launch_plan.json'}))
        return
    receipt=json.loads(receipt_path.read_text());out=ROOT/'data/global/monitor';out.mkdir(parents=True,exist_ok=True)
    def get(key,path):
        p=subprocess.run(['aws','s3api','get-object','--region',receipt['region'],'--bucket',receipt['bucket'],
                          '--key',key,str(path),'--output','json'],capture_output=True,text=True)
        if p.returncode:
            if any(x in p.stderr for x in ['404','Not Found','NoSuchKey']):return None
            raise RuntimeError(p.stderr)
        return json.loads(path.read_text())
    progress=get(receipt['run_prefix']+'/progress.json',out/'progress.json')
    complete=get(receipt['run_prefix']+'/global_complete.json',out/'global_complete.json')
    if complete:
        if complete['bundle_sha256']!=receipt['bundle_sha256']:raise ValueError('Run identity differs')
        if complete['complete_partitions']!=512 or complete['summary']['source_features']!=complete['expected_source_features']:
            raise ValueError('Global completion marker has inconsistent row accounting')
        destination=ROOT/'results/global';destination.mkdir(parents=True,exist_ok=True)
        (destination/'global_summary.json').write_text(json.dumps(complete,indent=2)+'\n')
        for name in ['coverage_1deg.json','native_cells.json']:
            value=get(receipt['run_prefix']+'/'+name,destination/name)
            if value is None:raise ValueError('Completed run is missing '+name)
        text=['# Global GAR15 / Overture results','',f"{complete['summary']['source_features']:,} source building features; all512 source objects completed.",'',
              'Original native gust support retained. No country-class transfer. Invalid/outside/missing values remain unknown.','',
              '| RP years | Valid features | Unknown features | >=80km/h features | Gust range km/h |',
              '| --- | ---: | ---: | ---: | --- |']
        for rp,s in complete['summary']['return_periods'].items():
            text.append(f"| {rp} | {s['valid_features']:,} | {s['unknown_features']:,} | {s['at_or_above_threshold_features']:,} | {s['gust_min_kmh']}–{s['gust_max_kmh']} |")
        text+=['','Per-building Parquet and frozen original inputs remain in the dedicated private S3 bucket. Source-object hashes and per-shard output hashes accompany every completion marker.',
               'Within-object ID uniqueness is checked. Cross-object global GERS uniqueness follows the upstream contract and is not independently certified. This is exposure screening, not damage probability or independent wind-model validation.',
               '',f"Private run: `s3://{receipt['bucket']}/{receipt['run_prefix']}/`."]
        (destination/'GLOBAL_REPORT.md').write_text('\n'.join(text)+'\n')
    current=complete or progress
    state=subprocess.run(['aws','ec2','describe-instances','--region',receipt['region'],'--instance-ids',receipt['instance_id'],
                          '--query','Reservations[0].Instances[0].State.Name','--output','text'],capture_output=True,text=True,check=True).stdout.strip()
    status='completed' if complete else (current or {}).get('status','bootstrapping')
    if not complete and state in ['stopped','terminated','shutting-down']:status='stopped_without_global_completion'
    print(json.dumps({'status':status,'instance_state':state,
                      'complete_partitions':(current or {}).get('complete_partitions',0),
                      'source_features':(current or {}).get('summary',{}).get('source_features',0),
                      'instance_id':receipt['instance_id'],'global_commit_marker_present':complete is not None},indent=2))


if __name__=='__main__':main()
