"""Summarize retained public-source evidence; never assign hazards to buildings.

Inputs are separately listed with URLs and SHA-256 in the public-source manifest.
This offline audit does not establish the identity of WSF's wind raster.
"""
from __future__ import annotations

import hashlib
import json
from collections import defaultdict
from pathlib import Path

import numpy as np
import pyarrow.parquet as pq
import rasterio
from rasterio.windows import Window, from_bounds

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data/investigation/continuation"


def read_json(path):
    return json.loads(path.read_text())


def summarize():
    manifest = read_json(ROOT / "review/public_source_inputs.json")
    for entry in manifest["files"]:
        path = ROOT / entry["path"]
        if hashlib.sha256(path.read_bytes()).hexdigest() != entry["sha256"]:
            raise ValueError(f"Audit input changed: {entry['path']}")

    layer_inventory = []
    for version in ["v1", "v2", "v3", "v4", "v5", "v6", "v7", "v7.1", "v8"]:
        rows = pq.read_table(RAW / f"wsf_{version}_layers.parquet").to_pylist()
        layer_inventory.append({
            "version": version,
            "rows": len(rows),
            "categories": sorted({row["category"] for row in rows}),
            "layer_names": [row["name"] for row in rows],
            "cyclone_layer_records": sum("cyclone" in json.dumps(row).lower() for row in rows),
        })

    groups = defaultdict(list)
    for row in read_json(RAW / "wsf_sgp_current.json"):
        if row.get("start_date"):
            groups[(row["scenario"], row["return_period"])].append(row)
    observations = []
    for (scenario, return_period), rows in sorted(groups.items()):
        latest_date = max(row["start_date"] for row in rows)
        latest = [row for row in rows if row["start_date"] == latest_date]
        observations.append({
            "scenario": scenario,
            "return_period": return_period,
            "dated_records": len(rows),
            "levels_observed": sorted({row["level"] for row in rows}),
            "latest_rows": [{key: row[key] for key in (
                "start_date", "end_date", "level", "hazard_builtup_area", "total_builtup_area"
            )} for row in latest],
            "population": "WSF built-up area; not Overture buildings",
        })

    metadata = pq.read_table(RAW / "wsf_v8_stats_meta.parquet").to_pylist()
    metadata = [row for row in metadata if row["category"] == "cyclone"]
    footer = read_json(RAW / "wsf_cyclone_stats_footer_metadata.json")
    spark_schema = json.loads(footer["metadata"]["org.apache.spark.sql.parquet.row.metadata"])
    fields = [field["name"] for field in spark_schema["fields"]]

    bbox = read_json(ROOT / "config/singapore.json")["query_bbox"]
    wind_checks = []
    for period in [100, 1000, 10000]:
        path = RAW / f"hzd-sea-stc-rp{period}.tif"
        with rasterio.open(path) as dataset:
            window = from_bounds(*bbox, dataset.transform)
            left, top = np.floor([window.col_off, window.row_off]).astype(int)
            right, bottom = np.ceil([
                window.col_off + window.width, window.row_off + window.height
            ]).astype(int)
            window = Window(left, top, right - left, bottom - top)
            values = dataset.read(1, window=window, masked=True)
            wind_checks.append({
                "file": path.name,
                "return_period_years": period,
                "crs": str(dataset.crs),
                "bounds": list(dataset.bounds),
                "resolution_degrees": list(dataset.res),
                "nodata_metadata": dataset.nodata,
                "query_bbox": bbox,
                "bbox_intersecting_cells": int(values.size),
                "unmasked_cells": int(values.count()),
                "stored_values": np.unique(values.data).tolist(),
                "probe_103_82E_1_35N": float(next(dataset.sample([(103.82, 1.35)]))[0]),
                "zero_value_semantics_confirmed": False,
                "identity_as_wsf_input_confirmed": False,
                "building_overlay_performed": False,
            })

    hdx_checks = []
    for period in [100, 1000]:
        path, = (RAW / f"hdx_gar15_rp{period}").glob("*.grd")
        with rasterio.open(path) as dataset:
            window = from_bounds(*bbox, dataset.transform)
            left, top = np.floor([window.col_off, window.row_off]).astype(int)
            right, bottom = np.ceil([
                window.col_off + window.width, window.row_off + window.height
            ]).astype(int)
            values = dataset.read(1, window=Window(left, top, right-left, bottom-top), masked=True)
            hdx_checks.append({
                "file": path.name,
                "return_period_years": period,
                "driver": dataset.driver,
                "embedded_crs": str(dataset.crs),
                "embedded_units": list(dataset.units),
                "bounds": list(dataset.bounds),
                "native_coordinate_spacing": list(dataset.res),
                "nodata": dataset.nodata,
                "probe_requires_geographic_lon_lat_interpretation": True,
                "bbox_intersecting_cells": int(values.size),
                "bbox_unmasked_cells": int(values.count()),
                "bbox_stored_values": np.unique(values.compressed()).tolist(),
                "probe_103_82E_1_35N_raw": float(next(dataset.sample([(103.82, 1.35)]))[0]),
                "building_overlay_performed": False,
                "identity_as_wsf_input_confirmed": False,
            })

    result = {
        "status": "public_source_audit_partial_spatial_method_unconfirmed",
        "country": "SGP",
        "external_contact_policy": "public sources only; user declined sending inquiry",
        "building_exposure_run_performed": False,
        "country_to_building_transfer_performed": False,
        "building_hazard_results": None,
        "exact_wsf_wind_input_identified": False,
        "wsf_singapore_mask_and_classification_rules_confirmed": False,
        "public_layer_inventory": layer_inventory,
        "wsf_country_reference_observations": observations,
        "wsf_cyclone_metadata_sources": [
            {key: row[key] for key in ("scenario", "return_period", "source")}
            for row in metadata
        ],
        "public_cyclone_statistics": {
            "url": footer["url"],
            "file_bytes": footer["file_bytes"],
            "num_rows": footer["num_rows"],
            "columns": fields,
            "input_raster_or_processing_code_recorded_in_footer": False,
            "interpretation": "Published table contains already aggregated class areas, not a wind raster.",
        },
        "worldbank_candidate_raster_checks": wind_checks,
        "hdx_gar15_candidate_raster_checks": hdx_checks,
        "climate_data_factory": {
            "documentation_url": "https://docs.theclimatedatafactory.com/datasets/climate-projections/tropical-cyclones-cmip6-era5land/",
            "original_products": ["10.4121/12705164.v4", "10.4121/14510817.v4"],
            "new_independent_hazard_model": False,
            "singapore_actual_file_values_checked": False,
            "availability": "Convenience assembly for clients; request link, not a public file examined here.",
        },
        "interpretation": (
            "The World Bank candidate contains unmasked stored zeros around Singapore. "
            "Neither GDAL's valid mask nor the catalogue's Singapore coverage label establishes "
            "whether those zeros encode below-threshold wind or padding outside a model domain. "
            "No zero wind, zero damage risk or Very Low class is assigned to Overture buildings. "
            "Public WSF statistics and candidate similarity do not identify WSF's actual raster."
        ),
    }
    output = ROOT / "results/public_source_audit.json"
    output.write_text(json.dumps(result, indent=2) + "\n")
    print(f"Verified {len(manifest['files'])} retained inputs; audited {len(layer_inventory)} layer versions.")
    print("No building hazard classes generated. WSF spatial processing remains unconfirmed.")
    return result


if __name__ == "__main__":
    summarize()
