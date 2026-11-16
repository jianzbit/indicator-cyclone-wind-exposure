"""Run the independent GAR15 / Overture native-grid Singapore screening pilot."""
from __future__ import annotations

from collections import Counter
from datetime import datetime, timezone
import importlib.metadata
import json
from pathlib import Path
import subprocess

import numpy as np
import pyarrow as pa
import pyarrow.parquet as pq
from pyproj import Transformer
import rasterio
import shapely
from shapely.geometry import shape

from acquire_inputs import ROOT, digest, verify_partitions
from gar15 import NODATA, decode_surfer, independent_node_sample, screen_gust, gust_summary
from run_singapore import inventory, sample_points, area_overlap, save_json


def prepare_raster(item, config, root=ROOT):
    source = root / "data/raw/gar15" / item["member"]
    if digest(source) != item["member_sha256"]:
        raise ValueError("GAR15 member differs from frozen input")
    values, transform, header = decode_surfer(source)
    for key, expected in config["source_header"].items():
        if header[key] != expected:
            raise ValueError(f"Unexpected source georeferencing: {key}")
    path = root / "data/derived/gar15" / f"gar15_rp{item['return_period']}_kmh.tif"
    path.parent.mkdir(parents=True, exist_ok=True)
    with rasterio.open(path, "w", driver="GTiff", height=values.shape[0], width=values.shape[1],
                       count=1, dtype="float32", crs=config["working_crs"], transform=transform,
                       nodata=NODATA, compress="deflate") as target:
        target.write(values, 1)
        target.set_band_unit(1, "km/h")
        target.set_band_description(1, "GAR15 cyclone peak gust; native node support")
        target.update_tags(AREA_OR_POINT="Point", source_sha256=item["member_sha256"],
                           crs_assignment="UNDRR original layer metadata: GCS_WGS_1984; no embedded GRD CRS",
                           resampling="none", source_format="Surfer6 DSBB")
    return path, header


def select_inventory(root, lock):
    raw = root / "data/raw"
    for name in ["sgp_boundary.geojson", "overture_collections.parquet"]:
        if digest(raw/name) != lock["static_inputs"][name]["sha256"]:
            raise ValueError(f"Inventory input changed: {name}")
    partition_check = verify_partitions(lock, raw)
    table, accounting = inventory(pq.read_table(raw/"sgp_buildings_bbox.parquet"))
    if accounting["logical_extract_sha256"] != lock["building_logical_sha256"]:
        raise ValueError("Overture logical input changed")
    geometries = shapely.from_wkb(table["geometry"].combine_chunks().to_numpy(zero_copy_only=False))
    if (~shapely.is_valid(geometries) | shapely.is_empty(geometries)
            | ~np.isin(shapely.get_type_id(geometries), [3, 6])).any():
        raise ValueError("Invalid building geometry")
    boundary = shapely.union_all([shape(f["geometry"]) for f in json.loads(
        (raw/"sgp_boundary.geojson").read_text())["features"]])
    if not shapely.is_valid(boundary):
        raise ValueError("Invalid study boundary")
    representative = shapely.point_on_surface(geometries)
    selected = shapely.covers(boundary, representative)
    return (table.filter(pa.array(selected)), geometries[selected], representative[selected],
            boundary, accounting, partition_check, int((~selected).sum()))


def run(root=ROOT):
    config = json.loads((root/"config/singapore_gar15.json").read_text())
    if not config.get("source_datum_confirmed", False):
        raise ValueError("Source datum is unconfirmed. Original source metadata is required before overlay.")
    if config.get("execution_hold", True):
        raise ValueError("Singapore overlay is paused at the user's request. Resume instruction is required before execution.")
    lock = json.loads((root/config["inventory_lock"]).read_text())
    out = root/"results/gar15"
    out.mkdir(parents=True, exist_ok=True)
    frame, geometries, points, boundary, accounting, partition_check, excluded = select_inventory(root, lock)
    clipped = shapely.intersection(geometries, boundary)
    centroids = shapely.centroid(geometries)
    xy = shapely.get_coordinates(points)
    transform_area = Transformer.from_crs(4326, 6933, always_xy=True).transform
    areas = shapely.area(shapely.transform(clipped, transform_area, interleaved=False))
    columns = {"id": frame["id"], "longitude": xy[:,0], "latitude": xy[:,1],
               "boundary_clipped_footprint_m2": areas}
    result = {"name": config["name"], "status": "research_pilot_computed_pending_review",
              "country": "SGP", "source": "HDX UNDRR GAR15 / CAPRA",
              "overture_release": config["overture_release"], "study_boundary": config["study_boundary"],
              "mapped_buildings": len(points), "bbox_records_outside_boundary": excluded,
              "inventory": accounting, "stac_partition_check": partition_check,
              "boundary_clipped_footprint_m2": float(areas.sum()),
              "country_statistics_used_as_hazard_input": False, "wsf_reproduction": False,
              "spatial_assignment": "Point-on-surface to native nearest node; exact clipped-footprint cell overlap separately.",
              "working_crs": config["working_crs"], "crs_assignment": config["crs_assignment"],
              "source_datum_confirmed": config["source_datum_confirmed"],
              "wind_definition": config["wind_definition"], "classification": config["classification"],
              "scientific_validation": "not_established", "risk_or_damage_probability": "not_estimated",
              "return_periods": {}}
    expected_values, headers, cell_rows = [], [], []
    validation = {"source_hashes": "passed", "no_country_transfer": True,
                  "independent_raw_node_sampling": {}, "original_gdal_driver_checks": {},
                  "alignment_sensitivity": {}, "positive_controls": {}}
    print(f"GAR15 inventory: {len(points):,} selected mapped buildings.", flush=True)
    for item in config["resources"]:
        rp = item["return_period"]
        path, header = prepare_raster(item, config, root)
        headers.append(header)
        with rasterio.open(path) as dataset:
            values, status, rows, cols = sample_points(dataset, points)
            classes = screen_gust(values, status, config["threshold_kmh"])
            direct, inside = independent_node_sample(root/"data/raw/gar15"/item["member"], xy[:,0], xy[:,1])
            assigned_inside = (rows >= 0) & (cols >= 0)
            if not np.array_equal(inside, assigned_inside) or not np.allclose(values, direct, rtol=0, atol=0, equal_nan=True):
                raise AssertionError("Raw Surfer sampler disagrees with the georeferenced grid")
            validation["independent_raw_node_sampling"][str(rp)] = {"all_buildings_match": True, "checked": len(points)}
            original = root/"data/raw/gar15"/item["member"]
            if "GSBG" in rasterio.env.Env().drivers():
                with rasterio.open(original) as source:
                    agrees = (np.array_equal(source.read(1), dataset.read(1))
                              and source.transform.almost_equals(dataset.transform))
                    if not agrees:
                        raise AssertionError("Native GDAL driver disagrees with explicit Surfer decoder")
                validation["original_gdal_driver_checks"][str(rp)] = "full matrix and transform match"
            else:
                validation["original_gdal_driver_checks"][str(rp)] = "driver unavailable; raw decoder check retained"
            summary = gust_summary(values, status, config["threshold_kmh"])
            cv, cs, _, _ = sample_points(dataset, centroids)
            summary["centroid_sensitivity"] = {
                "different_gust_assignments": int(np.count_nonzero(values != cv)),
                "different_screening_classes": int(np.count_nonzero(classes != screen_gust(cv, cs, config["threshold_kmh"]))),
                "summary": gust_summary(cv, cs, config["threshold_kmh"])}
            overlap = area_overlap(dataset, clipped, [config["threshold_kmh"]], threshold_field="gust_threshold_kmh")
            summary["exact_footprint_cell_overlap"] = overlap
            population = Counter(zip(rows.tolist(), cols.tolist()))
            summary["native_cells_with_representative_points"] = len(population)
            summary["annual_exceedance_probability_of_return_level"] = 1/rp
            summary["raster"] = {"working_crs": str(dataset.crs), "resolution_degrees": list(dataset.res),
                                  "node_header": header, "nodata": dataset.nodata,
                                  "source_sha256": item["member_sha256"], "normalised_sha256": digest(path),
                                  "resampling": "none", "unit": "km/h gust"}
            for cell in overlap["native_cells_overlapping_footprints"]:
                row, col = cell["row"], cell["col"]
                x, y = dataset.xy(row, col)
                cell_rows.append({"return_period_years": rp, "cell_id": f"r{row}c{col}",
                                  "row": row, "col": col, "longitude": x, "latitude": y,
                                  "gust_kmh": cell["source_value"], "valid": cell["valid"],
                                  "representative_point_buildings": population[(row,col)],
                                  "footprint_overlap_buildings": cell["overlap_buildings"],
                                  "footprint_overlap_m2": cell["overlap_footprint_m2"]})
            columns[f"rp{rp}_gust_kmh"] = pa.array(values, mask=classes=="unknown")
            columns[f"rp{rp}_gust_ms"] = pa.array(values/3.6, mask=classes=="unknown")
            columns[f"rp{rp}_status"] = status.tolist()
            columns[f"rp{rp}_screening_class"] = classes.tolist()
            columns[f"rp{rp}_source_row"] = rows
            columns[f"rp{rp}_source_col"] = cols
            expected_values.append(np.where(classes != "unknown", values, np.nan))
            shifts = []
            for dx, dy in [(0.001,0),(-0.001,0),(0,0.001),(0,-0.001)]:
                shifted = shapely.points(xy[:,0]+dx, xy[:,1]+dy)
                sv, ss, _, _ = sample_points(dataset, shifted)
                shifts.append({"longitude_shift_degrees": dx, "latitude_shift_degrees": dy,
                               "changed_values": int(np.count_nonzero(values != sv)),
                               "changed_classes": int(np.count_nonzero(classes != screen_gust(sv,ss,config["threshold_kmh"]))),
                               "maximum_absolute_gust_change_kmh": float(np.nanmax(np.abs(sv-values)))})
            validation["alignment_sensitivity"][str(rp)] = shifts
            control = float(next(dataset.sample([(121.0,14.6)]))[0])
            if not np.isfinite(control) or control < config["threshold_kmh"]:
                raise AssertionError("Expected positive native-source control did not exceed screening threshold")
            validation["positive_controls"][str(rp)] = {"longitude":121.0,"latitude":14.6,
                "gust_kmh": control, "purpose":"Engineering source-pixel control, not a second country pilot."}
        result["return_periods"][str(rp)] = summary
        print(f"RP{rp}: {summary['coverage_percent']:.2f}% coverage; "
              f"gust {summary['gust_kmh_min']:.3f}-{summary['gust_kmh_max']:.3f} km/h; "
              f">=80: {summary['at_or_above_threshold_buildings']:,} buildings.", flush=True)
    data = np.stack(expected_values)
    decreases = int(np.count_nonzero(np.any(np.diff(data,axis=0) < -1e-5,axis=0)))
    if decreases:
        raise AssertionError(f"Return levels decrease at {decreases} building locations")
    valid_pairs = np.isfinite(data[:-1]) & np.isfinite(data[1:])
    validation["return_level_monotonicity"] = {
        "buildings_checked":len(points),"violations":decreases,
        "valid_adjacent_return_period_pairs":int(valid_pairs.sum()),
        "unknown_pairs_excluded":int(valid_pairs.size-valid_pairs.sum())}
    assignment = pa.table(columns)
    pq.write_table(assignment, out/"singapore_building_exposure.parquet", compression="zstd")
    import csv
    with (out/"native_cell_accounting.csv").open("w",newline="") as stream:
        writer = csv.DictWriter(stream,fieldnames=list(cell_rows[0]))
        writer.writeheader();writer.writerows(cell_rows)
    save_json(out/"singapore_results.json", result)
    save_json(out/"validation.json", validation)
    code = ["scripts/gar15.py","scripts/run_gar15_singapore.py","scripts/run_singapore.py","scripts/acquire_inputs.py"]
    provenance = {"run_at_utc": datetime.now(timezone.utc).isoformat(),
                  "git_code_commit": subprocess.check_output(["git","rev-parse","HEAD"],cwd=root,text=True).strip(),
                  "code_sha256":{name:digest(root/name) for name in code},
                  "config_sha256":digest(root/"config/singapore_gar15.json"),
                  "inventory_lock_sha256":digest(root/config["inventory_lock"]),
                  "assignment_sha256":digest(out/"singapore_building_exposure.parquet"),
                  "boundary_sha256":digest(root/"data/raw/sgp_boundary.geojson"),
                  "building_logical_sha256":accounting["logical_extract_sha256"],
                  "packages":{name:importlib.metadata.version(name) for name in ["numpy","rasterio","pyproj","shapely","pyarrow"]},
                  "private_repository":"jianzbit/indicator-cyclone-wind-exposure",
                  "country_class_transfer":False,"raw_data_redistributed":False,
                  "derived_building_results_in_private_repository":True}
    provenance["source_datum_confirmed"] = config["source_datum_confirmed"]
    save_json(out/"run_provenance.json",provenance)
    return result


if __name__ == "__main__":
    with rasterio.Env():
        run()
