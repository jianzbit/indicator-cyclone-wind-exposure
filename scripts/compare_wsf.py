"""Report WSF country statistics without assigning country classes to buildings."""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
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
    result = {"country": "SGP", "status": "country_reference_only_processing_unconfirmed",
              "scientific_validation": "not_established", "review_required": True,
              "mapped_overture_buildings": strict["mapped_buildings"],
              "wsf_country_statistics_are_observed": True,
              "overture_class_transfer_performed": False,
              "building_hazard_results": None,
              "wsf_exact_wind_product_confirmed": False,
              "wsf_raster_preprocessing_reproduced": False,
              "numeric_local_wind_recovered": False,
              "source_urls": {name: lock["static_inputs"][name]["url"] for name in
                              ["wsf_sgp_cyclone_statistics.json", "wsf_hazard_metadata.json"]},
              "return_periods": {}}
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
            original_info = {"bounds": list(dataset.bounds), "nodata": dataset.nodata,
                             "sha256": digest(original),
                             "study_bbox_south_of_comparator_raster": lock["query_bbox"][3] < dataset.bounds.bottom,
                             "identity_is_confirmed_wsf_input": False}
        result["return_periods"][str(rp)] = {
            "observed_wsf_reference": reference, "original_storm_extent_check": original_info,
            "strict_storm_valid_wind_buildings": strict["return_periods"][str(rp)]["valid_wind_buildings"],
            "strict_storm_numeric_wind_ms": None}
    result["interpretation"] = (
        "WSF reports a Very Low class for its Singapore built-up area. This country statistic is retained "
        "as a separate reference and assigns no hazard class, share or area to Overture buildings. "
        "The selected numeric wind comparator is not established as WSF's exact input. "
        "Building exposure awaits confirmed processing rules and spatial hazard inputs.")
    save_json(output / "wsf_reference_comparison.json", result)
    print("WSF country reference retained. No building hazard classes or exposure shares generated.")
    return result


if __name__ == "__main__":
    compare()
