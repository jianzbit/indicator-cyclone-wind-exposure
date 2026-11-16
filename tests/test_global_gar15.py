"""Global edge cases and streaming transaction guards on independent tiny grids."""
import hashlib
import json
from pathlib import Path
import struct
import sys

import numpy as np
import pyarrow as pa
import pyarrow.parquet as pq
import pytest
import shapely

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
from gar15 import NODATA
from global_gar15 import Cube, process_batch
from run_gar15_partition import run_partition, merge_summary


@pytest.fixture
def setup_cube(tmp_path):
    values=np.array([[0,81,NODATA],[79,81,NODATA]],dtype='<f4')
    grid=tmp_path/'fixture.grd'
    grid.write_bytes(struct.pack('<4shh6d',b'DSBB',3,2,100.,102.,0.,1.,0.,81.)+values.tobytes())
    config=tmp_path/'config.json'
    config.write_text(json.dumps({'source_datum_confirmed':True,'threshold_kmh':80.,'overture_release':'test',
        'batch_rows':2,'resources':[{'return_period':100,'member':grid.name,
        'member_sha256':hashlib.sha256(grid.read_bytes()).hexdigest()}]}))
    return Cube(config,tmp_path),config


def table(polygons, ids=None):
    return pa.table({'id':ids or [str(i) for i in range(len(polygons))],
                     'geometry':shapely.to_wkb(polygons).tolist()})


def test_global_valid_zero_nodata_outside_and_invalid_remain_distinct(setup_cube):
    cube,_=setup_cube
    polygons=[shapely.box(99.9,-.1,100.1,.1),shapely.box(100.9,.9,101.1,1.1),
              shapely.box(101.9,.9,102.1,1.1),shapely.box(99.9,64.9,100.1,65.1),
              shapely.Polygon([(100,0),(101,1),(100,1),(101,0),(100,0)])]
    result,stats=process_batch(table(polygons),cube)
    assert result['rp100_status'].to_pylist()==['valid','valid','source_nodata','outside_raster','invalid_geometry']
    assert result['rp100_gust_kmh'].to_pylist()==[0.,81.,None,None,None]
    assert result['rp100_screening_class'].to_pylist()==['below_threshold','at_or_above_threshold','unknown','unknown','unknown']
    assert stats['return_periods']['100']['valid_zero_features']==1
    assert stats['source_features']==5


def test_positive_area_crossings_keep_threshold_and_mask_fractions(setup_cube):
    cube,_=setup_cube
    result,_=process_batch(table([shapely.box(100.4,.9,100.6,1.1),
                                 shapely.box(101.4,.9,101.6,1.1)]),cube)
    a=result['footprint_m2'].to_numpy();v=result['rp100_valid_footprint_m2'].to_numpy()
    e=result['rp100_exposed_footprint_m2'].to_numpy();u=result['rp100_unknown_footprint_m2'].to_numpy()
    np.testing.assert_allclose(e/a,[.5,.5],rtol=1e-8)
    np.testing.assert_allclose(v/a,[1.,.5],rtol=1e-8)
    np.testing.assert_allclose(u/a,[0.,.5],atol=1e-8)


def test_streamed_source_rows_and_duplicate_guard(tmp_path,setup_cube):
    cube,config=setup_cube
    source=tmp_path/'source.parquet';pq.write_table(table([shapely.box(99.9,.9,100.1,1.1)]*3),source)
    item={'index':0,'rows':3,'bytes':source.stat().st_size,'row_groups':1}
    summary=run_partition(source,tmp_path/'out',config,tmp_path,item)
    saved=pq.read_table(tmp_path/'out/buildings.parquet')
    assert saved['input_feature_row'].to_pylist()==[0,1,2]
    assert summary['unique_ids_within_partition_verified']
    assert summary['source_features']==3
    bad=tmp_path/'bad.parquet';pq.write_table(table([shapely.box(99.9,.9,100.1,1.1)]*3,['a','b','a']),bad)
    item['bytes']=bad.stat().st_size
    with pytest.raises(ValueError,match='Duplicate'):
        run_partition(bad,tmp_path/'badout',config,tmp_path,item)
    assert not (tmp_path/'badout/summary.json').exists()


def test_output_guard_never_commits_success(tmp_path,setup_cube):
    cube,config=setup_cube
    source=tmp_path/'source.parquet';pq.write_table(table([shapely.box(99.9,.9,100.1,1.1)]),source)
    item={'index':0,'rows':1,'bytes':source.stat().st_size,'row_groups':1}
    with pytest.raises(RuntimeError,match='output-size guard'):
        run_partition(source,tmp_path/'out',config,tmp_path,item,max_output_bytes=1)
    assert not (tmp_path/'out/summary.json').exists()


def test_aggregation_preserves_unknown_counts_and_extrema():
    total={}
    for n,lo,hi in [(2,10.,90.),(3,None,None)]:
        merge_summary(total,{'source_features':n,'invalid_geometry_features':0,
            'return_periods':{'100':{'valid_features':2 if lo else 0,'unknown_features':0 if lo else 3,
            'unknown_reasons':{} if lo else {'outside_raster':3},'gust_min_kmh':lo,'gust_max_kmh':hi}}})
    assert total['source_features']==5
    assert total['return_periods']['100']['unknown_reasons']=={'outside_raster':3}
    assert total['return_periods']['100']['gust_min_kmh']==10.


def test_antimeridian_polygon_is_retained_as_unknown(setup_cube):
    cube,_=setup_cube
    result,summary=process_batch(table([shapely.box(-179,.9,179,1.1)]),cube)
    assert result['rp100_gust_kmh'].to_pylist()==[None]
    assert summary['invalid_geometry_features']==1


@pytest.mark.parametrize('budget',[None,0,float('nan'),float('inf')])
def test_no_paid_api_without_explicit_budget(tmp_path,monkeypatch,budget):
    import launch_global_aws as launcher
    plan={'bundle_sha256':'a'*64,'bucket':'test-owned-bucket','release':'test',
          'package_key':'packages/test.tar.gz','plan_key':'plans/test.json','run_prefix':'runs/test',
          'max_runtime_seconds':43200,'volume_gb':64,'ami_id':'ami-test','instance_type':'c7i.4xlarge',
          'requested_project_budget_usd':30}
    (tmp_path/'data/global/aws').mkdir(parents=True)
    monkeypatch.setattr(launcher,'ROOT',tmp_path)
    monkeypatch.setattr(launcher,'prepare',lambda:plan)
    def forbidden(*args):raise AssertionError('AWS API called without budget')
    monkeypatch.setattr(launcher,'call',forbidden)
    with pytest.raises(ValueError,match='accepted project budget'):
        launcher.launch(budget,apply=True)
    preview=launcher.launch(apply=False)
    assert preview['status']=='dry_run_no_AWS_mutations'
