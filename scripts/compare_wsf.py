"""Compare source wind coverage with WSF's observed Singapore class totals.

The optional transfer of a country-wide WSF class to Overture is an explicit
inference scenario. It neither recovers a missing wind value nor proves WSF's
unpublished raster preprocessing.
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pyarrow as pa
import pyarrow.parquet as pq
import rasterio

from acquire_inputs import ROOT, digest
from run_singapore import save_json


def check_reference(rows, return_period):
    selected = [r for r in rows if r["admin_code"] == "SGP" and r["category"] == "cyclone"
                and r["scenario"] == "2020" and r["return_period"] == f"{return_period}y"
                and r["start_date"] is not None]
    if not selected:
        raise ValueError("Missing Singapore baseline reference")
    dates = sorted({r["start_date"] for r in selected})
    all_unanimous = all(r["level"] == 0 and r["total_builtup_area"] > 0
                        and np.isclose(r["hazard_builtup_area"], r["total_builtup_area"], rtol=0, atol=1e-9)
                        for r in selected)
    if not all_unanimous:
        raise ValueError("WSF does not support a uniform Singapore Very Low scenario")
    latest = [r for r in selected if r["start_date"] == dates[-1]]
    if len(latest) != 1:
        raise ValueError("Ambiguous latest WSF classification")
    r = latest[0]
    return {"country": "SGP", "return_period_years": return_period,
            "scenario": "2020", "start_date": r["start_date"], "end_date": r["end_date"],
            "level": 0, "label": "Very Low", "description": "<18 m/s",
            "builtup_area_in_class_km2": r["hazard_builtup_area"],
            "total_builtup_area_km2": r["total_builtup_area"], "percent_of_wsf_builtup": 100.0,
            "dated_reference_records_checked": len(selected), "all_dates_uniform_very_low": True}


def compare(root=ROOT):
    lock = json.loads((root / "config/singapore.json").read_text())
    raw, output = root / "data/raw", root / "results"
    for name in ["wsf_sgp_cyclone_statistics.json", "wsf_hazard_metadata.json"]:
        if digest(raw / name) != lock["static_inputs"][name]["sha256"]:
            raise ValueError(f"Frozen WSF reference changed: {name}")
    rows = json.loads((raw / "wsf_sgp_cyclone_statistics.json").read_text())
    metadata = next(r for r in json.loads((raw / "wsf_hazard_metadata.json").read_text()) if r["name"] == "cyclone")
    strict = json.loads((output / "singapore_results.json").read_text())
    table = pq.read_table(root / "data/derived/singapore_assignments.parquet")
    latitude = table["latitude"].to_numpy()
    if not np.all((latitude > 0) & (latitude < 4.95)):
        raise ValueError("The explicit Singapore equatorial scenario does not cover this inventory")
    result = {"country": "SGP", "status": "comparison_and_conditional_transfer_pending_review",
              "scientific_validation": "not_established", "review_required": True,
              "mapped_overture_buildings": table.num_rows,
              "wsf_country_statistics_are_observed": True,
              "overture_class_transfer_is_inferred": True,
              "wsf_raster_preprocessing_reproduced": False,
              "numeric_local_wind_recovered": False,
              "source_urls": {name: lock["static_inputs"][name]["url"] for name in
                              ["wsf_sgp_cyclone_statistics.json", "wsf_hazard_metadata.json"]},
              "return_periods": {}}
    assignment = {"id": table["id"], "classification_basis": ["country_reference_transfer_scenario"] * table.num_rows}
    for rp in lock["return_periods"]:
        reference = check_reference(rows, rp)
        level = next(x for x in next(x for x in metadata["children"] if x["name"] == f"{rp}y")["children"]
                     if x["name"] == "2020")["levels"][0]
        if level != {"description": "<18 m/s", "label": "Very Low", "value": 0}:
            raise ValueError("WSF class-zero definition changed")
        original = raw / "original_4tu" / f"STORM_FIXED_RETURN_PERIODS_WP_{rp}_YR_RP.tif"
        if digest(original) != lock["original_storm"]["members_sha256"][original.name]:
            raise ValueError("Original STORM raster changed")
        with rasterio.open(original) as dataset:
            if not np.all(latitude < dataset.bounds.bottom):
                raise ValueError("Some selected buildings fall inside the original WP latitude extent")
            original_info = {"bounds": list(dataset.bounds), "nodata": dataset.nodata,
                             "sha256": digest(original), "all_selected_points_south_of_raster": True}
        n = table.num_rows
        area = strict["return_periods"][str(rp)]["footprint_overlay"]["boundary_clipped_footprint_m2"]
        result["return_periods"][str(rp)] = {
            "observed_wsf_reference": reference, "original_storm_extent_check": original_info,
            "strict_storm_valid_wind_buildings": strict["return_periods"][str(rp)]["valid_wind_buildings"],
            "strict_storm_numeric_wind_ms": None,
            "conditional_transfer_to_overture": {
                "assumption": "Apply WSF's uniform Singapore built-up class to the selected Singapore Overture inventory.",
                "evidence_status": "inferred_from_country_aggregate; not_building_level_raster_observation",
                "very_low_buildings": n, "very_low_share_percent": 100.0,
                "low_or_higher_buildings": 0, "low_or_higher_share_percent": 0.0,
                "very_low_boundary_clipped_footprint_m2": area,
                "very_low_footprint_share_percent": 100.0,
                "numeric_wind_speed_ms": None,
                "limitation": "WSF built-up area and Overture buildings are different populations. WSF preprocessing has not been recovered. This scenario is not a direct wind measurement or a validated building hazard map."
            }}
        assignment[f"rp{rp}_scenario_level"] = np.zeros(n, dtype=np.int8)
    result["interpretation"] = (
        "WSF has an actual country-wide Very Low classification for Singapore. Our raw STORM wind-coverage "
        "diagnostic cannot negate that classification. The WSF-consistent building scenario is available "
        "with explicit aggregate-to-building transfer uncertainty; original numeric wind remains unavailable.")
    save_json(output / "wsf_reference_comparison.json", result)
    pq.write_table(pa.table(assignment), root / "data/derived/wsf_reference_scenario_assignments.parquet", compression="zstd")
    print(f"WSF reference: 100% Very Low at RP10/RP100/RP1000. "
          f"Conditional Overture transfer: {table.num_rows:,} buildings. Numeric wind remains null.")
    return result


if __name__ == "__main__":
    compare()
