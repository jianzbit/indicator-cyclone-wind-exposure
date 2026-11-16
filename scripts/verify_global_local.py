"""Replay global-kernel parity and throughput on retained Singapore inputs only."""
import json
from pathlib import Path
import time

import numpy as np
import pyarrow.compute as pc
import pyarrow.parquet as pq
import shapely
from shapely.geometry import shape

from acquire_inputs import ROOT, digest
from global_gar15 import Cube, process_batch, footprint_overlap
from run_gar15_partition import run_partition


def verify():
    cube=Cube(ROOT/'config/global_gar15.json',ROOT/'data/raw/gar15')
    source=ROOT/'data/raw/sgp_buildings_bbox.parquet'
    raw=pq.read_table(source,columns=['id','geometry'])
    reference=pq.read_table(ROOT/'results/gar15/singapore_building_exposure.parquet')
    selected=raw.take(pc.index_in(reference['id'],value_set=raw['id']))
    start=time.perf_counter();output,_=process_batch(selected,cube);seconds=time.perf_counter()-start
    for rp in cube.periods:
        for suffix in ['gust_kmh','status','screening_class']:
            np.testing.assert_array_equal(output[f'rp{rp}_{suffix}'].to_numpy(),reference[f'rp{rp}_{suffix}'].to_numpy())
    for name in ['source_row','source_col']:
        np.testing.assert_array_equal(output[name].to_numpy(),reference['rp1000_'+name].to_numpy())
    for name in ['longitude','latitude']:
        np.testing.assert_array_equal(output[name].to_numpy(),reference[name].to_numpy())
    geometry=shapely.from_wkb(selected['geometry'].combine_chunks().to_numpy(zero_copy_only=False))
    boundary=shapely.union_all([shape(f['geometry']) for f in json.loads((ROOT/'data/raw/sgp_boundary.geojson').read_text())['features']])
    clipped=shapely.intersection(geometry,boundary)
    area,va,ea,ua,state=footprint_overlap(cube,clipped,np.ones(len(clipped),dtype=bool))
    old=json.loads((ROOT/'results/gar15/singapore_results.json').read_text())
    for k,rp in enumerate(cube.periods):
        s=old['return_periods'][str(rp)]['exact_footprint_cell_overlap']
        np.testing.assert_allclose(va[k].sum(),s['valid_wind_footprint_m2'],rtol=1e-10,atol=.01)
        assert ea[k].sum()==s['thresholds'][0]['known_exposed_footprint_m2']
    values,status,_,_=cube.sample(np.array([121.,121.]),np.array([14.6,65.]),np.array([True,True]))
    assert (values[:,0]>80).all() and (status[:,1]=='outside_raster').all()
    metadata=pq.ParquetFile(source).metadata
    item={'index':0,'id':'local-singapore-bbox-extract','rows':metadata.num_rows,
          'bytes':source.stat().st_size,'row_groups':metadata.num_row_groups,'s3_uri':'retained-local-pilot-extract'}
    result=run_partition(source,ROOT/'data/global/local_partition_benchmark',ROOT/'config/global_gar15.json',ROOT/'data/raw/gar15',item)
    evidence={'scope':'Local retained-input parity and benchmark only; no global AWS execution',
        'selected_buildings_checked':len(reference),'point_values_status_classes_coordinates_source_cells':'all5periods_match',
        'boundary_clipped_footprint_statistics':'all5periods_match_with_declared_numeric_tolerance',
        'engineering_source_control_gust_kmh':values[:,0].tolist(),'outside_native_latitude65_status':status[:,1].tolist(),
        'vectorized_kernel_seconds':seconds,'local_partition_features':result['source_features'],
        'local_partition_seconds':result['elapsed_seconds'],'local_partition_output_bytes':result['output_bytes'],
        'global_output_GiB_linear_scenario':result['output_bytes']/result['source_features']*2533842612/2**30,
        'benchmark_limitation':'One regional extract and local hardware; global/cloud runtime, morphology and output distribution can differ.',
        'code_sha256':{name:digest(ROOT/name) for name in ['scripts/global_gar15.py','scripts/run_gar15_partition.py','scripts/verify_global_local.py']},
        'global_computation_complete':False,'paid_AWS_compute_launched':False,'country_class_input':False}
    (ROOT/'review/GLOBAL_LOCAL_VERIFICATION.json').write_text(json.dumps(evidence,indent=2)+'\n')
    print(json.dumps(evidence,indent=2))


if __name__=='__main__':verify()
