"""Scientific accounting checks using independently specified small fixtures."""
import sys
import json
from pathlib import Path

import numpy as np
import pyarrow as pa
import pytest
from rasterio.io import MemoryFile
from rasterio.transform import from_origin
import shapely

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from run_singapore import area_overlap, inventory, sample_points, summarize
from compare_wsf import check_reference, compare


def raster(values, nodata=None):
    values = np.asarray(values, dtype="float32")
    memory = MemoryFile()
    dataset = memory.open(driver="GTiff", width=values.shape[1], height=values.shape[0],
                          count=1, dtype="float32", crs="EPSG:4326", nodata=nodata,
                          transform=from_origin(0, values.shape[0], 1, 1))
    dataset.write(values, 1)
    return memory, dataset


def test_declared_nodata_zero_is_unknown_and_no_denominator_stays_null():
    memory, dataset = raster([[0, 30]], nodata=0)
    with memory, dataset:
        values, status, _, _ = sample_points(dataset, shapely.points([0.5, 1.5, 2.5], [0.5] * 3))
    assert list(status) == ["source_nodata", "valid", "outside_raster"]
    result = summarize(values, status, [29, 40])
    assert result["valid_wind_buildings"] == 1
    assert result["thresholds"][0]["exposed_percent_valid"] == 100
    unknown = summarize(values[:1], status[:1], [29])
    assert unknown["thresholds"][0]["exposed_percent_valid"] is None
    assert unknown["thresholds"][0]["all_mapped_share_upper_percent"] == 100
    assert unknown["valid_wind_mean_ms"] is None


def test_zero_without_nodata_flag_is_valid_and_bad_values_are_unknown():
    memory, dataset = raster([[0, np.nan, -1, 40]])
    with memory, dataset:
        values, status, _, _ = sample_points(dataset, shapely.points([0.5, 1.5, 2.5, 3.5], [0.5] * 4))
    assert list(status) == ["valid", "nonfinite", "negative_wind", "valid"]
    result = summarize(values, status, [20, 40, 50])
    assert result["valid_wind_mean_ms"] == 20
    assert [t["known_exposed_buildings"] for t in result["thresholds"]] == [1, 1, 0]


def test_footprint_crossing_known_unknown_cells_and_zero_area_touch():
    memory, dataset = raster([[30, 0]], nodata=0)
    with memory, dataset:
        # Equal-width pieces have equal area in EPSG:6933. Second footprint
        # only touches the exposed pixel boundary and must not count as a hit.
        polygons = np.array([shapely.box(0.5, 0.25, 1.5, 0.75),
                             shapely.box(1.0, 0.25, 1.5, 0.75)], dtype=object)
        result = area_overlap(dataset, polygons, [29, 40])
    assert result["area_coverage_percent"] == pytest.approx(100 / 3, rel=1e-6)
    assert result["thresholds"][0]["positive_area_building_hits"] == 1
    assert result["thresholds"][0]["exposed_area_percent_valid"] == pytest.approx(100)
    assert result["thresholds"][0]["unknown_buildings_without_known_hit"] == 1
    assert result["thresholds"][1]["positive_area_building_hits"] == 0


def test_duplicate_inventory_and_conflicting_geometry():
    identifier = "00000000-0000-4000-8000-000000000001"
    geometry = shapely.to_wkb(shapely.box(0, 0, 1, 1))
    table = pa.table({"id": [identifier, identifier], "geometry": [geometry, geometry],
                      "type": ["building", "building"]})
    selected, accounting = inventory(table)
    assert selected.num_rows == 1 and accounting["identical_duplicate_rows"] == 1
    conflict = table.set_column(1, "geometry", pa.array([geometry, shapely.to_wkb(shapely.box(1, 1, 2, 2))]))
    with pytest.raises(ValueError, match="Conflicting"):
        inventory(conflict)
    parts = table.set_column(2, "type", pa.array(["building_part"] * 2))
    with pytest.raises(ValueError, match="type=building"):
        inventory(parts)


def test_empty_inventory_does_not_generate_zero_exposure():
    result = summarize(np.array([]), np.array([], dtype=object), [29])
    assert result["coverage_percent"] is None
    assert result["thresholds"][0]["exposed_percent_valid"] is None


def test_wsf_reference_requires_actual_uniform_matching_country_and_scenario():
    row = {"admin_code": "SGP", "category": "cyclone", "scenario": "2020", "return_period": "100y",
           "start_date": "2025-07-01", "end_date": "2025-12-31", "level": 0,
           "total_builtup_area": 200.0, "hazard_builtup_area": 200.0}
    assert check_reference([row], 100)["percent_of_wsf_builtup"] == 100
    for change in [{"level": 1}, {"hazard_builtup_area": 150.0}, {"total_builtup_area": 0.0},
                   {"admin_code": "MYS"}, {"scenario": "rpc85-2050"}]:
        with pytest.raises(ValueError):
            check_reference([{**row, **change}], 100)


def test_country_reference_never_generates_building_classes(tmp_path):
    """Even a uniform country total cannot provide a building classification."""
    from acquire_inputs import digest
    raw, results = tmp_path / "data/raw", tmp_path / "results"
    (raw / "original_4tu").mkdir(parents=True)
    results.mkdir()
    (tmp_path / "config").mkdir()
    rows = [{"admin_code": "SGP", "category": "cyclone", "scenario": "2020", "return_period": "100y",
             "start_date": "2025-07-01", "end_date": "2025-12-31", "level": 0,
             "total_builtup_area": 200.0, "hazard_builtup_area": 200.0}]
    metadata = [{"name": "cyclone", "children": [{"name": "100y", "children": [
        {"name": "2020", "levels": [{"description": "<18 m/s", "label": "Very Low", "value": 0}]}]}]}]
    (raw / "wsf_sgp_cyclone_statistics.json").write_text(json.dumps(rows))
    (raw / "wsf_hazard_metadata.json").write_text(json.dumps(metadata))
    memory, dataset = raster([[30]])
    with memory, dataset:
        dataset.close()
        path = raw / "original_4tu/STORM_FIXED_RETURN_PERIODS_WP_100_YR_RP.tif"
        path.write_bytes(memory.read())
    inputs = {n: {"url": "https://example.test/" + n, "sha256": digest(raw / n)}
              for n in ["wsf_sgp_cyclone_statistics.json", "wsf_hazard_metadata.json"]}
    lock = {"static_inputs": inputs, "return_periods": [100], "query_bbox": [103.6, 1.2, 104.1, 1.5],
            "original_storm": {"members_sha256": {path.name: digest(path)}}}
    (tmp_path / "config/singapore.json").write_text(json.dumps(lock))
    (results / "singapore_results.json").write_text(json.dumps({"mapped_buildings": 999,
        "return_periods": {"100": {"valid_wind_buildings": 0}}}))
    # Deliberately supply no building file or derived-data directory.
    output = compare(tmp_path)
    assert output["return_periods"]["100"]["observed_wsf_reference"]["percent_of_wsf_builtup"] == 100
    assert output["overture_class_transfer_performed"] is False
    assert output["building_hazard_results"] is None
    assert "conditional_transfer_to_overture" not in json.dumps(output)
    assert not (tmp_path / "data/derived").exists()
