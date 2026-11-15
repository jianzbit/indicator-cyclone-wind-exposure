"""Independently specified coordinate, unit and local-raster classification checks."""
import struct
import sys
from pathlib import Path

import numpy as np
import pytest
from rasterio.io import MemoryFile
import shapely

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/"scripts"))
from gar15 import NODATA, decode_surfer, independent_node_sample, screen_gust, gust_summary
from run_singapore import sample_points, area_overlap


def raw_grid(tmp_path, bottom_first):
    values = np.asarray(bottom_first, dtype="<f4")
    ny, nx = values.shape
    path = tmp_path/"fixture.grd"
    path.write_bytes(struct.pack("<4shh6d", b"DSBB", nx, ny, 100., 100.+nx-1,
                                 0., float(ny-1), 0., 100.) + values.tobytes())
    return path


def test_node_centres_half_pixel_edges_and_south_first_storage(tmp_path):
    source = raw_grid(tmp_path, [[10,20,30],[40,50,NODATA]])
    values, transform, header = decode_surfer(source)
    assert values[0,:2].tolist() == [40,50]  # Northern row is last in raw payload.
    assert values[1].tolist() == [10,20,30]
    assert transform@(0.5,0.5) == (100,1)
    assert transform@(2.5,1.5) == (102,0)
    assert transform@(0,0) == (99.5,1.5)
    assert header["embedded_crs"] is None
    v, inside = independent_node_sample(source,[100,101,102,99.49],[1,0,1,1])
    assert v[:3].tolist() == [40,20,NODATA]
    assert inside.tolist() == [True,True,True,False]


def test_same_country_adjacent_buildings_use_different_raster_values(tmp_path):
    source = raw_grid(tmp_path, [[79,81,NODATA],[79,81,NODATA]])
    values, transform, _ = decode_surfer(source)
    with MemoryFile() as memory:
        with memory.open(driver="GTiff",height=2,width=3,count=1,dtype="float32",
                         crs="EPSG:4326",transform=transform,nodata=NODATA) as dataset:
            dataset.write(values,1)
            # Both buildings are in the same hypothetical country; no national class is supplied.
            buildings = np.array([shapely.box(99.9,0.4,100.1,0.6),
                                  shapely.box(100.9,0.4,101.1,0.6),
                                  shapely.box(101.9,0.4,102.1,0.6)],dtype=object)
            points = shapely.point_on_surface(buildings)
            v, status, _, cols = sample_points(dataset,points)
            classes = screen_gust(v,status)
            assert classes.tolist() == ["below_threshold","at_or_above_threshold","unknown"]
            assert cols.tolist() == [0,1,2]
            summary = gust_summary(v,status)
            assert summary["coverage_percent"] == pytest.approx(200/3)
            assert summary["at_or_above_percent_valid"] == 50
            assert summary["all_mapped_exposure_upper_percent"] == pytest.approx(200/3)
            overlap = area_overlap(dataset,buildings,[80],threshold_field="gust_threshold_kmh")
            entry = overlap["thresholds"][0]
            assert entry["gust_threshold_kmh"] == 80
            assert "wind_threshold_ms" not in entry
            assert entry["positive_area_building_hits"] == 1
            assert entry["exposed_area_percent_valid"] == pytest.approx(50)


def test_threshold_inclusive_no_unit_or_averaging_period_confusion():
    values=np.array([79.999,80.,80.001,0.,np.nan,-1.,99.])
    status=np.array(["valid"]*6+["source_nodata"])
    classes=screen_gust(values,status)
    assert classes.tolist() == ["below_threshold","at_or_above_threshold",
                               "at_or_above_threshold","below_threshold","unknown","unknown","unknown"]
    result=gust_summary(values,status)
    assert result["threshold_ms"] == pytest.approx(22.2222222222)
    assert result["at_or_above_threshold_buildings"] == 2
    unknown=gust_summary(np.array([0.]),np.array(["source_nodata"]))
    assert unknown["at_or_above_percent_valid"] is None
    assert unknown["below_threshold_buildings"] == 0


def test_reject_html_truncated_payload_and_wrong_grid_dimensions(tmp_path):
    path=tmp_path/"false.grd";path.write_bytes(b"<!doctype html>"*10)
    with pytest.raises(ValueError):decode_surfer(path)
    source=raw_grid(tmp_path,[[10,20],[30,40]])
    source.write_bytes(source.read_bytes()[:-4])
    with pytest.raises(ValueError,match="payload length"):decode_surfer(source)


def test_unconfirmed_source_datum_cannot_silently_trigger_overlay(tmp_path):
    import json
    from run_gar15_singapore import run
    (tmp_path/"config").mkdir()
    (tmp_path/"config/singapore_gar15.json").write_text(json.dumps({"source_datum_confirmed":False}))
    with pytest.raises(ValueError,match="Original source metadata"):
        run(tmp_path)
    assert not (tmp_path/"results").exists()


def test_user_execution_hold_applies_even_after_source_crs_confirmation(tmp_path):
    import json
    from run_gar15_singapore import run
    (tmp_path/"config").mkdir()
    (tmp_path/"config/singapore_gar15.json").write_text(json.dumps({
        "source_datum_confirmed":True,"execution_hold":True}))
    with pytest.raises(ValueError,match="paused at the user's request"):
        run(tmp_path)
    assert not (tmp_path/"results").exists()
