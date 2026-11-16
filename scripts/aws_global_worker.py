"""Run only in the task's bounded EC2 worker. Uses instance-role credentials."""
from concurrent.futures import ProcessPoolExecutor, wait, FIRST_COMPLETED
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import shutil
import subprocess
import time

from acquire_inputs import digest
from run_gar15_partition import run_partition, merge_summary

ROOT=Path(__file__).resolve().parents[1]


def aws(*args, **kwargs):
    p=subprocess.run(["aws",*args,"--region","us-west-2","--output","json"],capture_output=True,text=True,check=True,**kwargs)
    return json.loads(p.stdout) if p.stdout.strip() else {}


def get_json(bucket,key):
    p=Path('/tmp')/f"cyclone-json-{os.getpid()}.json"
    try:
        aws('s3api','get-object','--bucket',bucket,'--key',key,str(p))
        return json.loads(p.read_text())
    except subprocess.CalledProcessError as e:
        if 'NoSuchKey' in e.stderr or 'Not Found' in e.stderr or '404' in e.stderr:return None
        raise
    finally:p.unlink(missing_ok=True)


def put_json(bucket,key,value):
    p=Path('/tmp')/f"cyclone-put-{os.getpid()}.json";p.write_text(json.dumps(value,indent=2,allow_nan=False)+'\n')
    try:aws('s3api','put-object','--bucket',bucket,'--key',key,'--body',str(p),'--content-type','application/json','--server-side-encryption','AES256')
    finally:p.unlink(missing_ok=True)


def execute(item, plan):
    bucket,prefix=plan['bucket'],plan['run_prefix']; done_key=f"{prefix}/partitions/{item['index']:04d}/complete.json"
    done=get_json(bucket,done_key)
    if done:
        if done['bundle_sha256']!=plan['bundle_sha256'] or done['summary']['input']!=item:
            raise ValueError('Existing completion manifest belongs to different frozen inputs/code')
        for artifact in done['artifacts']:
            h=aws('s3api','head-object','--bucket',bucket,'--key',artifact['key'])
            if h['ContentLength']!=artifact['bytes'] or h.get('Metadata',{}).get('sha256')!=artifact['sha256']:
                raise ValueError('Completed output differs; refuse silent replacement')
        return done
    work=Path('/var/tmp/cyclone')/f"part-{item['index']:04d}";work.mkdir(parents=True,exist_ok=True)
    name=item['s3_uri'].rsplit('/',1)[1]; snapshot_key=f"inputs/overture/{plan['release']}/{name}"
    h=None
    try:h=aws('s3api','head-object','--bucket',bucket,'--key',snapshot_key)
    except subprocess.CalledProcessError as e:
        if not any(x in e.stderr for x in ['Not Found','404','NoSuchKey']):raise
    if h is None:
        source=item['s3_uri'][5:]
        aws('s3api','copy-object','--bucket',bucket,'--key',snapshot_key,'--copy-source',source,
            '--copy-source-if-match',item['etag'],'--metadata-directive','REPLACE',
            '--metadata',json.dumps({'upstream-etag':item['etag'].strip('"'),'release':plan['release']}),
            '--server-side-encryption','AES256')
        h=aws('s3api','head-object','--bucket',bucket,'--key',snapshot_key)
    if h['ContentLength']!=item['bytes'] or h.get('Metadata',{}).get('upstream-etag')!=item['etag'].strip('"'):
        raise ValueError('Owned input snapshot identity differs')
    source_path=work/'source.parquet';aws('s3api','get-object','--bucket',bucket,'--key',snapshot_key,
        '--if-match',h['ETag'],str(source_path))
    summary=run_partition(source_path,work/'output',ROOT/'config/global_gar15.json',ROOT/'hazard',item,plan['partition_output_cap_bytes'])
    artifacts=[]
    for file in sorted((work/'output').iterdir()):
        key=f"{prefix}/partitions/{item['index']:04d}/{file.name}";sha=digest(file)
        aws('s3api','put-object','--bucket',bucket,'--key',key,'--body',str(file),
            '--metadata',json.dumps({'sha256':sha}),'--server-side-encryption','AES256')
        artifacts.append({'key':key,'bytes':file.stat().st_size,'sha256':sha})
    done={'bundle_sha256':plan['bundle_sha256'],'summary':summary,'artifacts':artifacts,
          'completed_at_utc':datetime.now(timezone.utc).isoformat()}
    put_json(bucket,done_key,done) # Commit marker is last; partial uploads never mean completed work.
    shutil.rmtree(work)
    return done


def main(plan_path):
    plan=json.loads(Path(plan_path).read_text());manifest=json.loads((ROOT/'config/global_overture_manifest.json').read_text())
    if plan['release']!=manifest['release']:raise ValueError('Release mismatch')
    start=time.monotonic();complete=[];failed=[];total={};cells={};coverage={};reserved=0
    queue=iter(manifest['partitions']);pending={};exhausted=False
    def progress(status):
        display=json.loads(json.dumps(total))
        for s in display.get('return_periods',{}).values():
            n=display['source_features'];valid=s['valid_features']
            s['coverage_percent']=100*valid/n if n else None
            s['gust_mean_kmh']=s['gust_sum_kmh']/valid if valid else None
        value={'status':status,'complete_partitions':len(complete),'expected_partitions':len(manifest['partitions']),
               'expected_source_features':manifest['total_rows'],'summary':display,'failures':failed,
               'output_bytes':sum(a['bytes'] for d in complete for a in d['artifacts']),
               'elapsed_seconds':time.monotonic()-start,'bundle_sha256':plan['bundle_sha256'],
               'native_resolution_retained':True,'country_class_input':False,
               'coverage_grid_basis':'1degree bins of locatable valid-geometry representative points; invalid/unlocatable geometries counted globally only',
               'global_id_uniqueness':'Within-object verified; cross-object upstream GERS contract, not independently certified'}
        put_json(plan['bucket'],plan['run_prefix']+'/progress.json',value)
        return value
    with ProcessPoolExecutor(max_workers=plan['processes']) as pool:
        while pending or not exhausted:
            while len(pending)<plan['processes'] and not exhausted and not failed:
                used=sum(a['bytes'] for d in complete for a in d['artifacts'])
                if (time.monotonic()-start>plan['max_runtime_seconds']-900 or
                    used+reserved+plan['partition_output_cap_bytes']>plan['output_cap_bytes']):
                    failed.append({'reason':'runtime_or_output_budget_guard','partial_results_preserved':True});exhausted=True;break
                try:item=next(queue)
                except StopIteration:exhausted=True;break
                future=pool.submit(execute,item,plan);pending[future]=item['index'];reserved+=plan['partition_output_cap_bytes']
            if not pending:break
            finished,_=wait(pending,return_when=FIRST_COMPLETED)
            for future in finished:
                idx=pending.pop(future);reserved-=plan['partition_output_cap_bytes']
                try:
                    result=future.result();complete.append(result);merge_summary(total,result['summary'])
                except Exception as e:
                    failed.append({'partition':idx,'error':str(e)[:1000]});exhausted=True
                progress('running' if not failed else 'partial')
    state='completed' if len(complete)==len(manifest['partitions']) and not failed else 'partial'
    if state=='completed' and total['source_features']!=manifest['total_rows']:raise AssertionError('Global row count mismatch')
    final=progress('aggregating' if state=='completed' else state)
    if state=='completed':
        for done in complete:
            artifact=next(a for a in done['artifacts'] if a['key'].endswith('/native_cells.json'))
            c=get_json(plan['bucket'],artifact['key'])
            for k,v in c.items():cells[k]=cells.get(k,0)+v
            artifact=next(a for a in done['artifacts'] if a['key'].endswith('/coverage_1deg.json'))
            for k,values in get_json(plan['bucket'],artifact['key']).items():
                dest=coverage.setdefault(k,[0]*len(values))
                for j,v in enumerate(values):dest[j]+=v
        put_json(plan['bucket'],plan['run_prefix']+'/native_cells.json',cells)
        put_json(plan['bucket'],plan['run_prefix']+'/coverage_1deg.json',coverage)
        final=progress('completed')
        put_json(plan['bucket'],plan['run_prefix']+'/global_complete.json',final)
    return final


if __name__=='__main__':
    import sys
    print(json.dumps(main(sys.argv[1]),indent=2))
