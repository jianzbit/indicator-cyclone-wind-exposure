"""Audit saved per-building results against original GDAL-decoded GAR15 grids."""
from collections import Counter
import csv
from pathlib import Path
import hashlib
import json

import numpy as np
import pyarrow.compute as pc
import pyarrow.parquet as pq
import rasterio
import shapely

ROOT = Path(__file__).resolve().parents[1]


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def audit():
    out = ROOT / "results/gar15"
    config = json.loads((ROOT / "config/singapore_gar15.json").read_text())
    result = json.loads((out / "singapore_results.json").read_text())
    provenance = json.loads((out / "run_provenance.json").read_text())
    assigned_path = out / "singapore_building_exposure.parquet"
    assert sha(assigned_path) == provenance["assignment_sha256"]
    assigned = pq.read_table(assigned_path)
    raw = pq.read_table(ROOT / "data/raw/sgp_buildings_bbox.parquet", columns=["id", "geometry"])
    assert pc.count_distinct(raw["id"]).as_py() == raw.num_rows
    assert pc.count_distinct(assigned["id"]).as_py() == assigned.num_rows
    positions = pc.index_in(assigned["id"], value_set=raw["id"])
    assert positions.null_count == 0
    selected = raw.take(positions)
    geometry = shapely.from_wkb(selected["geometry"].combine_chunks().to_numpy(zero_copy_only=False))
    points = shapely.point_on_surface(geometry)
    xy = shapely.get_coordinates(points)
    np.testing.assert_array_equal(xy[:, 0], assigned["longitude"].to_numpy())
    np.testing.assert_array_equal(xy[:, 1], assigned["latitude"].to_numpy())
    checks = {"method": "Original GDAL GSBG reader, separate saved-output audit", "buildings": assigned.num_rows,
              "unique_ids_and_original_overture_geometry_match": True,
              "country_classification_read": False, "return_periods": {}}
    for item in config["resources"]:
        rp = item["return_period"]
        source_path = ROOT / "data/raw/gar15" / item["member"]
        assert sha(source_path) == item["member_sha256"]
        normal_path = ROOT / "data/derived/gar15" / f"gar15_rp{rp}_kmh.tif"
        with rasterio.open(source_path) as source, rasterio.open(normal_path) as normal:
            native = source.read(1)
            source_mask = source.read_masks(1) > 0
            np.testing.assert_array_equal(source_mask, normal.read_masks(1) > 0)
            np.testing.assert_array_equal(native, normal.read(1))
            assert source.transform.almost_equals(normal.transform)
            fractional_cols, fractional_rows = (~source.transform) @ (xy[:, 0], xy[:, 1])
            rows, cols = np.floor(fractional_rows).astype(int), np.floor(fractional_cols).astype(int)
            inside = (rows >= 0) & (rows < source.height) & (cols >= 0) & (cols < source.width)
            expected = np.full(len(rows), np.nan)
            valid = np.zeros(len(rows), dtype=bool)
            expected[inside] = native[rows[inside], cols[inside]]
            valid[inside] = (source_mask[rows[inside], cols[inside]] &
                             np.isfinite(expected[inside]) & (expected[inside] >= 0))
            stored = assigned[f"rp{rp}_gust_kmh"]
            np.testing.assert_array_equal(stored.is_null().to_numpy(), ~valid)
            np.testing.assert_array_equal(stored.to_numpy()[valid], expected[valid])
            np.testing.assert_array_equal(assigned[f"rp{rp}_gust_ms"].to_numpy()[valid], expected[valid] / 3.6)
            np.testing.assert_array_equal(assigned[f"rp{rp}_status"].to_numpy() == "valid", valid)
            expected_class = np.full(len(rows), "unknown", dtype=object)
            expected_class[valid & (expected < config["threshold_kmh"])] = "below_threshold"
            expected_class[valid & (expected >= config["threshold_kmh"])] = "at_or_above_threshold"
            np.testing.assert_array_equal(assigned[f"rp{rp}_screening_class"].to_numpy(), expected_class)
            np.testing.assert_array_equal(assigned[f"rp{rp}_source_row"].to_numpy()[inside], rows[inside])
            np.testing.assert_array_equal(assigned[f"rp{rp}_source_col"].to_numpy()[inside], cols[inside])
            s = result["return_periods"][str(rp)]
            assert int(valid.sum()) == s["valid_buildings"]
            assert int((~valid).sum()) == s["unknown_buildings"]
            assert int(np.count_nonzero(expected_class == "at_or_above_threshold")) == s["at_or_above_threshold_buildings"]
            overlap = s["exact_footprint_cell_overlap"]
            np.testing.assert_allclose(overlap["valid_wind_footprint_m2"] + overlap["unknown_wind_footprint_m2"],
                                       result["boundary_clipped_footprint_m2"], rtol=1e-10, atol=.01)
            cells = overlap["native_cells_overlapping_footprints"]
            np.testing.assert_allclose(sum(c["overlap_footprint_m2"] for c in cells),
                                       result["boundary_clipped_footprint_m2"], rtol=1e-10, atol=.01)
            checks["return_periods"][str(rp)] = {
                "all_buildings_match_original_GDAL_values_masks_classes_and_cell_indices": True,
                "source_global_nodata_pixels": int((~source_mask).sum()),
                "source_global_valid_pixels": int(source_mask.sum()),
                "source_global_valid_zero_pixels": int(np.count_nonzero(source_mask & (native == 0))),
                "normalised_grid_values_transform_and_masks_identical": True,
                "unknown_buildings": int((~valid).sum()), "unknown_values_are_null": True,
                "native_cells_with_building_points": len(Counter(zip(rows[inside], cols[inside]))),
                "area_sum_minus_total_m2": sum(c["overlap_footprint_m2"] for c in cells) - result["boundary_clipped_footprint_m2"],
                "area_accounting_tolerance": "rtol1e-10 plus atol0.01 m2 for projected polygon sums",
                "footprint_area_accounting_passed": True}
    checks["assignment_sha256"] = sha(assigned_path)
    checks["audit_script_sha256"] = sha(Path(__file__))
    checks["code_commit_executed"] = provenance["git_code_commit"]
    # A compact deterministic illustration for human review, not a validation sample.
    records = assigned.select(["id", "longitude", "latitude"] +
        [f"rp{rp}_gust_kmh" for rp in config["return_periods"]] +
        ["rp1000_status", "rp1000_source_row", "rp1000_source_col"]).to_pylist()
    groups = {}
    for record in records:
        groups.setdefault((record["rp1000_source_row"], record["rp1000_source_col"]), []).append(record)
    sample = []
    for key in sorted(groups):
        group = sorted(groups[key], key=lambda x: x["id"])
        sample.extend([group[0], group[-1]] if len(group) > 1 else group)
    with (out / "building_review_sample.csv").open("w", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(sample[0]))
        writer.writeheader()
        writer.writerows(sample)
    checks["review_sample"] = {"rows": len(sample), "selection": "first and last ID in each RP1000 native cell; illustration only"}
    (out / "independent_audit.json").write_text(json.dumps(checks, indent=2, allow_nan=False) + "\n")
    print(json.dumps({"buildings": assigned.num_rows, "all_five_periods_passed": True,
                      "source_global_nodata_pixels_preserved": {rp: x["source_global_nodata_pixels"]
                        for rp, x in checks["return_periods"].items()}}, indent=2))


if __name__ == "__main__":
    audit()
