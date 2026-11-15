"""Run the frozen Singapore STORM/Overture coverage and exposure pilot offline."""
from __future__ import annotations

from collections import Counter
from datetime import datetime, timezone
import hashlib
import importlib.metadata
import json
from pathlib import Path
from uuid import UUID

import numpy as np
import pyarrow as pa
import pyarrow.parquet as pq
from pyproj import Transformer
import rasterio
from rasterio.windows import Window
import shapely
from shapely.geometry import shape

from acquire_inputs import ROOT, digest, verify_partitions


def save_json(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, indent=2, allow_nan=False) + "\n")


def sample_points(dataset, points):
    """Preserve the source mask before interpreting numeric wind values."""
    values = np.full(len(points), np.nan)
    status = np.full(len(points), "outside_raster", dtype=object)
    rows, cols = np.full(len(points), -1), np.full(len(points), -1)
    if not len(points):
        return values, status, rows, cols
    xy = shapely.get_coordinates(points)
    x, y = xy[:, 0], xy[:, 1]
    if dataset.crs != rasterio.crs.CRS.from_epsg(4326):
        x, y = Transformer.from_crs(4326, dataset.crs, always_xy=True).transform(x, y)
    rr, cc = (np.asarray(v) for v in rasterio.transform.rowcol(dataset.transform, x, y))
    inside = (rr >= 0) & (rr < dataset.height) & (cc >= 0) & (cc < dataset.width)
    rows[inside], cols[inside] = rr[inside], cc[inside]
    if inside.any():
        r0, r1 = int(rr[inside].min()), int(rr[inside].max()) + 1
        c0, c1 = int(cc[inside].min()), int(cc[inside].max()) + 1
        window = Window(c0, r0, c1 - c0, r1 - r0)
        data = dataset.read(1, window=window)
        mask = dataset.read_masks(1, window=window) > 0
        v = data[rr[inside] - r0, cc[inside] - c0]
        good = mask[rr[inside] - r0, cc[inside] - c0]
        values[inside] = v
        status[inside] = np.where(~good, "source_nodata", np.where(
            ~np.isfinite(v), "nonfinite", np.where(v < 0, "negative_wind", "valid")))
    return values, status, rows, cols


def summarize(values, status, thresholds, weights=None):
    valid = status == "valid"
    n, covered = len(values), int(valid.sum())
    result = {
        "mapped_buildings": n, "valid_wind_buildings": covered,
        "unknown_wind_buildings": n - covered,
        "coverage_percent": 100 * covered / n if n else None,
        "unknown_reasons": dict(Counter(str(s) for s in status[~valid])),
        "numeric_source_zero_buildings": int((values == 0).sum()),
        "valid_wind_min_ms": float(values[valid].min()) if covered else None,
        "valid_wind_max_ms": float(values[valid].max()) if covered else None,
        "valid_wind_mean_ms": float(values[valid].mean()) if covered else None,
        "thresholds": [],
    }
    if weights is not None:
        result["point_assigned_footprint_total_m2"] = float(weights.sum())
        result["point_assigned_footprint_valid_m2"] = float(weights[valid].sum())
    for threshold in thresholds:
        hits = valid & (values >= threshold)
        count = int(hits.sum())
        # No covered denominator means no exposure estimate, even though the
        # count of observed positive assignments is mechanically zero.
        entry = {"wind_threshold_ms": threshold,
                 "known_exposed_buildings": count,
                 "exposed_percent_valid": 100 * count / covered if covered else None,
                 "all_mapped_share_lower_percent": 100 * count / n if n else None,
                 "all_mapped_share_upper_percent": 100 * (count + n - covered) / n if n else None}
        if weights is not None:
            valid_area = float(weights[valid].sum())
            entry["point_assigned_exposed_footprint_m2"] = float(weights[hits].sum())
            entry["point_assigned_area_percent_valid"] = (
                100 * float(weights[hits].sum()) / valid_area if valid_area else None)
        result["thresholds"].append(entry)
    return result


def inventory(table):
    """Check identities and collapse only identical analysis-input records."""
    fields = [c for c in ["id", "geometry", "sources", "type", "theme", "version"] if c in table.column_names]
    records, keep, identical, fingerprints = {}, [], 0, []
    for index, row in enumerate(table.select(fields).to_pylist()):
        identifier = row["id"]
        if str(UUID(identifier)) != identifier:
            raise ValueError("Noncanonical building ID")
        if row.get("type", "building") != "building" or row.get("theme", "buildings") != "buildings":
            raise ValueError("Inventory includes a feature outside type=building")
        row["geometry"] = row["geometry"].hex()
        signature = hashlib.sha256(json.dumps(row, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
        fingerprints.append((identifier, signature))
        if identifier in records:
            if records[identifier] != signature:
                raise ValueError(f"Conflicting versions of building {identifier}")
            identical += 1
        else:
            records[identifier] = signature
            keep.append(index)
    logical = hashlib.sha256(json.dumps(sorted(fingerprints), separators=(",", ":")).encode()).hexdigest()
    return table.take(pa.array(keep, type=pa.int64())), {
        "bbox_source_records": table.num_rows, "unique_records": len(keep),
        "identical_duplicate_rows": identical, "logical_extract_sha256": logical,
        "logical_digest_columns": fields,
    }


def area_overlap(dataset, clipped, thresholds, threshold_field="wind_threshold_ms"):
    """Intersect native cells with boundary-clipped footprints in equal-area CRS."""
    if dataset.crs != rasterio.crs.CRS.from_epsg(4326) or dataset.transform.b or dataset.transform.d:
        raise ValueError("Footprint overlay requires the pinned north-up WGS84 grid")
    project = Transformer.from_crs(4326, 6933, always_xy=True).transform
    projected = shapely.transform(clipped, project, interleaved=False)
    total_area = float(shapely.area(projected).sum())
    tree = shapely.STRtree(clipped)
    xmin, ymin, xmax, ymax = shapely.total_bounds(clipped)
    raw = rasterio.windows.from_bounds(xmin, ymin, xmax, ymax, dataset.transform)
    c0 = max(0, int(np.floor(raw.col_off)))
    r0 = max(0, int(np.floor(raw.row_off)))
    c1 = min(dataset.width, int(np.ceil(raw.col_off + raw.width)))
    r1 = min(dataset.height, int(np.ceil(raw.row_off + raw.height)))
    valid_area, exposed = 0.0, np.zeros(len(thresholds))
    hits = np.zeros((len(thresholds), len(clipped)), dtype=bool)
    unknown_hit = np.zeros(len(clipped), dtype=bool)
    cells = []
    if c1 > c0 and r1 > r0:
        w = Window(c0, r0, c1 - c0, r1 - r0)
        data = dataset.read(1, window=w)
        mask = dataset.read_masks(1, window=w) > 0
        for ir, row in enumerate(range(r0, r1)):
            for ic, col in enumerate(range(c0, c1)):
                x0, y0 = dataset.transform @ (col, row)
                x1, y1 = dataset.transform @ (col + 1, row + 1)
                cell = shapely.box(min(x0, x1), min(y0, y1), max(x0, x1), max(y0, y1))
                candidates = tree.query(cell, predicate="intersects")
                if not len(candidates):
                    continue
                overlaps = shapely.intersection(clipped[candidates], cell)
                areas = shapely.area(shapely.transform(overlaps, project, interleaved=False))
                positive = areas > 0
                value = float(data[ir, ic])
                valid = bool(mask[ir, ic] and np.isfinite(value) and value >= 0)
                area = float(areas.sum())
                cells.append({"row": row, "col": col, "source_value": value if np.isfinite(value) else None,
                              "valid": valid, "overlap_buildings": int(positive.sum()),
                              "overlap_footprint_m2": area})
                if valid:
                    valid_area += area
                    for j, threshold in enumerate(thresholds):
                        if value >= threshold:
                            exposed[j] += area
                            hits[j, candidates[positive]] = True
                else:
                    unknown_hit[candidates[positive]] = True
    outside = ~shapely.covers(shapely.box(*dataset.bounds), clipped)
    unknown_hit |= outside
    unknown_area = max(0.0, total_area - valid_area)
    entries = []
    for j, threshold in enumerate(thresholds):
        entries.append({threshold_field: threshold, "known_exposed_footprint_m2": float(exposed[j]),
                        "exposed_area_percent_valid": 100 * float(exposed[j]) / valid_area if valid_area else None,
                        "all_mapped_area_lower_percent": 100 * float(exposed[j]) / total_area if total_area else None,
                        "all_mapped_area_upper_percent": 100 * (float(exposed[j]) + unknown_area) / total_area if total_area else None,
                        "positive_area_building_hits": int(hits[j].sum()),
                        "unknown_buildings_without_known_hit": int((unknown_hit & ~hits[j]).sum())})
    return {"area_crs": "EPSG:6933", "boundary_clipped_footprint_m2": total_area,
            "valid_wind_footprint_m2": valid_area, "unknown_wind_footprint_m2": unknown_area,
            "area_coverage_percent": 100 * valid_area / total_area if total_area else None,
            "thresholds": entries, "native_cells_overlapping_footprints": cells}


def run(root=ROOT):
    config = json.loads((root / "config/singapore.json").read_text())
    raw, output = root / "data/raw", root / "results"
    output.mkdir(exist_ok=True)
    for name, source in config["static_inputs"].items():
        if digest(raw / name) != source["sha256"]:
            raise ValueError(f"Frozen source differs: {name}")
    for name, expected in config["storm_member_sha256"].items():
        if digest(raw / name) != expected:
            raise ValueError(f"Frozen raster differs: {name}")
    partition_check = verify_partitions(config, raw)
    table, accounting = inventory(pq.read_table(raw / "sgp_buildings_bbox.parquet"))
    expected = config.get("building_logical_sha256")
    if expected and accounting["logical_extract_sha256"] != expected:
        raise ValueError("Logical building inventory changed")
    print(f"Verified {table.num_rows:,} unique bbox building records.", flush=True)
    geometries = shapely.from_wkb(table["geometry"].combine_chunks().to_numpy(zero_copy_only=False))
    bad = (~shapely.is_valid(geometries) | shapely.is_empty(geometries)
           | ~np.isin(shapely.get_type_id(geometries), [3, 6]))
    if bad.any():
        raise ValueError(f"Resolve {bad.sum()} invalid or non-polygon footprints")
    boundary = shapely.union_all([shape(f["geometry"]) for f in json.loads(
        (raw / "sgp_boundary.geojson").read_text())["features"]])
    if not shapely.is_valid(boundary):
        raise ValueError("Invalid study boundary")
    all_points = shapely.point_on_surface(geometries)
    in_country = shapely.covers(boundary, all_points)
    selected, points = geometries[in_country], all_points[in_country]
    frame = table.filter(pa.array(in_country))
    clipped = shapely.intersection(selected, boundary)
    to_area = Transformer.from_crs(4326, 6933, always_xy=True).transform
    areas = shapely.area(shapely.transform(selected, to_area, interleaved=False))
    centroids = shapely.centroid(selected)
    all_centroid_inside = shapely.covers(boundary, shapely.centroid(geometries))
    results = {"name": config["name"], "prospective_id": config["prospective_id"],
               "status": "engineering_pilot_complete_pending_review", "country": "SGP",
               "scientific_validation": "not_established", "overture_release": config["overture_release"],
               "study_boundary": config["study_boundary"], "inventory": accounting,
               "stac_partition_check": partition_check,
               "mapped_buildings": len(selected), "bbox_records_outside_boundary": int((~in_country).sum()),
               "centroid_country_membership_changes": int((in_country != all_centroid_inside).sum()),
               "threshold_note": config["threshold_note"], "return_periods": {}}
    assignment_columns = {"id": frame["id"], "longitude": shapely.get_x(points),
                          "latitude": shapely.get_y(points), "footprint_area_m2": areas}
    positive_controls = {}
    for rp in config["return_periods"]:
        path = raw / f"STORM_FIXED_RETURN_PERIODS_constant_{rp}_YR_RP.tif"
        with rasterio.open(path) as dataset:
            values, status, rows, cols = sample_points(dataset, points)
            cv, cs, _, _ = sample_points(dataset, centroids)
            result = summarize(values, status, config["thresholds_ms"], areas)
            result["raster"] = {"crs": dataset.crs.to_string(), "resolution_degrees": list(dataset.res),
                                "bounds": list(dataset.bounds), "transform": list(dataset.transform),
                                "nodata": dataset.nodata, "mask_flags": [str(f) for f in dataset.mask_flag_enums[0]],
                                "width": dataset.width, "height": dataset.height, "sha256": digest(path)}
            result["centroid_sensitivity"] = summarize(cv, cs, config["thresholds_ms"])
            result["point_centroid_status_changes"] = int((status != cs).sum())
            comparable = (status == "valid") & (cs == "valid")
            result["point_centroid_valid_value_changes"] = int((values[comparable] != cv[comparable]).sum())
            result["footprint_overlay"] = area_overlap(dataset, clipped, config["thresholds_ms"])
            # A separate rasterio sampling implementation checks every selected
            # point's source value and mask, independently of the window sampler.
            check = list(dataset.sample(shapely.get_coordinates(points), masked=True))
            check_values = np.asarray([float(v.data[0]) for v in check])
            check_masks = np.asarray([bool(np.ma.getmaskarray(v)[0]) for v in check])
            assert np.array_equal(values, check_values, equal_nan=True)
            assert np.array_equal(status == "source_nodata", check_masks)
            result["independent_sampler_all_buildings_match"] = True
            pv, ps, _, _ = sample_points(dataset, shapely.points([120.95], [14.60]))
            positive_controls[str(rp)] = {"location": "Manila source-pixel engineering control only",
                                           "longitude": 120.95, "latitude": 14.60,
                                           "source_value_ms": float(pv[0]), "status": str(ps[0])}
            assert ps[0] == "valid" and pv[0] > 0, "Positive control must contain real wind data"
        assert result["valid_wind_buildings"] + result["unknown_wind_buildings"] == len(selected)
        results["return_periods"][str(rp)] = result
        for key, value in {"source_value": values, "status": status, "row": rows, "col": cols}.items():
            assignment_columns[f"rp{rp}_{key}"] = value
        print(f"RP{rp}: {result['valid_wind_buildings']}/{len(selected)} valid; "
              f"area coverage {result['footprint_overlay']['area_coverage_percent']:.3f}%", flush=True)
    results["positive_source_pixel_controls"] = positive_controls
    results["interpretation"] = (
        "All Singapore assignments are source NoData in this pinned product. Exposure shares and wind "
        "statistics are null. This does not establish zero cyclone hazard. The source-specific meaning "
        "of absent return levels remains unresolved; no imputation or downscaling was performed.")
    if any(r["valid_wind_buildings"] for r in results["return_periods"].values()):
        results["interpretation"] = "Coverage-specific model-derived exposure diagnostics; review required."
    (root / "data/derived").mkdir(exist_ok=True)
    pq.write_table(pa.table(assignment_columns), root / "data/derived/singapore_assignments.parquet", compression="zstd")
    save_json(output / "singapore_results.json", results)
    provenance = {"run_utc": datetime.now(timezone.utc).isoformat(),
                  "config_sha256": digest(root / "config/singapore.json"),
                  "analysis_code_sha256": digest(Path(__file__)),
                  "acquisition_code_sha256": digest(root / "scripts/acquire_inputs.py"),
                  "source_sha256": {p.name: digest(p) for p in sorted(raw.iterdir()) if p.is_file()},
                  "logical_inventory_sha256": accounting["logical_extract_sha256"],
                  "versions": {p: importlib.metadata.version(p) for p in
                               ["numpy", "pyarrow", "rasterio", "shapely", "pyproj", "requests", "remotezip"]},
                  "raw_data_redistributed": False, "scientific_validation": "not_established"}
    save_json(output / "run_provenance.json", provenance)
    return results


if __name__ == "__main__":
    run()
