# Tropical cyclone wind exposure of mapped buildings

Research candidate in the personal **private** repository [jianzbit/indicator-cyclone-wind-exposure](https://github.com/jianzbit/indicator-cyclone-wind-exposure). The Singapore pilot is **computed, pending scientific review**. No BIT shared repository has been created, populated or merged by this work.

## Global AWS expansion — prepared, awaiting budget

The global streaming worker, frozen512-object Overture manifest, original-GAR15 sampling/footprint kernel and bounded personal-AWS launch package are prepared.23 tests and full Singapore parity checks pass. **No global paid compute has launched.** The proposed first-run budget is US$30, with private retained S3 storage up to about US$17/month thereafter. See [the concrete launch/cost plan](review/GLOBAL_AWS_PLAN.md) and [local verification](review/GLOBAL_LOCAL_VERIFICATION.json). Singapore results below remain unchanged.

## Singapore GAR15 results

**232,804 mapped Overture buildings have valid native-grid GAR15 gust values at all five supplied return periods. Unknown / NoData assignments: 0.** Each building was assigned using its own representative point, with exact footprint/cell area accounting separately. Country-level classes are not an input.

| Return period (years) | Gust range across building locations (km/h) | Buildings >=80 km/h |
| --- | ---: | ---: |
| 50 | 1.87–2.60 | 0 |
| 100 | 6.02–7.61 | 0 |
| 250 | 16.90–19.44 | 0 |
| 500 | 28.36–31.77 | 0 |
| 1000 | 43.47–47.52 | 0 |

Wind means **3-second gust at 10 m**. The 80 km/h per-return-period screening threshold does not estimate damage probability. All values fall below it in this model and study frame; no zero-risk conclusion is drawn. Approximately 30 km hazard support is retained: the building points occupy five original cells. No wind downscaling occurs.

[Full pilot report](results/gar15/SINGAPORE_PILOT.md) · [Per-building Parquet, ~10.5 MB](results/gar15/singapore_building_exposure.parquet) · [Illustrative building rows](results/gar15/building_review_sample.csv) · [Compact results](results/gar15/summary.json) · [Independent audit](results/gar15/independent_audit.json) · [Artifact hashes](results/gar15/artifact_manifest.json)

![GAR15 native cyclone wind grid and Overture building locations](results/gar15/singapore_gar15_exposure.png)

## Method and checks

The [UNDRR original download page](https://risk.preventionweb.net/) declares GCS_WGS_1984 for all five cyclone layers, matching the HDX node bounds. Original UNDRR and HDX RP50/RP100 unpacked grids are SHA-256 identical. The untagged Surfer files are assigned the publisher-declared EPSG:4326 reference without resampling. See [original-CRS evidence](review/GAR15_ORIGINAL_CRS.json), [method verification](review/GAR15_METHOD_VERIFICATION.md) and the [indicator card](docs/INDICATOR_CARD.md).

The full saved-output audit checks every building against original GDAL-decoded GRD values, masks, source cells and Overture geometries. All global grid values, masks and transforms match after metadata attachment. Native valid zeros remain numeric zeros; missing/invalid/outside values remain unknown with null output attributes. Source GRD masks contain no NoData pixels; the selected Singapore points contain positive values. Fixture tests separately cover masked values and valid zeros.

Centroid sampling changes 17 buildings' gust assignments per return period, with no 80 km/h class change. +/-0.001-degree shifts change 875–1,230 assignments, with no class changes; these scenarios are not confidence intervals. Return levels are monotonic across 931,216 valid adjacent-period comparisons. Positive source-pixel controls are engineering checks, not independent wind-model validation.

The building inventory is Overture 2026-10-21.0, building features only. The pinned study land boundary represents 2016; later reclamation and feature completeness limit present-day country interpretation. Results describe modelled cyclone-gust exposure, without structural vulnerability, damage/loss, rainfall or storm surge estimates.

## Reproduce the GAR15 pilot

```bash
.venv/bin/python scripts/acquire_gar15.py
.venv/bin/python scripts/run_gar15_singapore.py
.venv/bin/python scripts/audit_gar15_singapore.py
.venv/bin/python scripts/plot_gar15_singapore.py
.venv/bin/python -m pytest -q
```

The resumed run uses code commit `c7b0bddbc867bee30241eac5287d0ef0e8b75bdf`, the [GAR15 source lock](config/singapore_gar15.json), and the pinned Overture/boundary inputs. The [run provenance](results/gar15/run_provenance.json) records exact code/config/input hashes and package versions. Raw hazard archives and input inventory remain under ignored `data/`; only derived results and documentation are committed. HDX/UNDRR noncommercial scientific-use terms and Overture/boundary ODbL attribution are retained. Release retention and changed upstream responses can limit later reacquisition.

## Separate WSF and earlier STORM investigation

WSF reports 100% of Singapore built-up area in Very Low (<18 m/s). That remains a separate country reference. WSF's exact raster, mask handling and continuous class boundaries remain unresolved. Its homepage links STORM synthetic tracks, while the earlier fixed-return-period wind comparator is a separate product. The legacy diagnostic lacks valid Singapore support. GAR15 is an independent selected source, with a different gust convention; this pilot does not reproduce WSF preprocessing or transfer WSF country classes.

The earlier country-to-building scenario is withdrawn. [WSF processing audit](review/WSF_PROCESSING_AUDIT.md), [source options](review/CYCLONE_DATA_OPTIONS.md) and [EnergyData checks](review/ENERGYDATA_RESOURCE_CHECK.json) preserve those investigations. No external inquiry was sent.

## Reproduce the available diagnostics

Use Python 3.12 and the frozen dependencies:

```bash
uv venv --python 3.12
uv pip install --python .venv/bin/python -r requirements.txt
.venv/bin/python scripts/acquire_inputs.py
.venv/bin/python scripts/compare_wsf.py
.venv/bin/python scripts/plot_singapore.py
.venv/bin/python -m pytest -q
```

`compare_wsf.py` writes country-reference statistics only. It does not read building-level assignment data or create building classes. A regression test supplies a uniform country class and no building input, and checks that no building results or assignments are generated.

The older numeric-comparator coverage diagnostic is retained unchanged at [singapore_results.json](results/singapore_results.json), with its original [run provenance](results/run_provenance.json) and input configuration in commit `1b98d5f913bc799b44e789022b75bbabf42c0871`. It was not rerun or promoted into a WSF reproduction during this investigation. `run_singapore.py` can replay that comparator diagnostic offline from retained inputs; it does not establish WSF input equivalence.

The additional public-source checks can be replayed offline with `.venv/bin/python scripts/summarize_public_audit.py` using retained files in ignored `data/investigation/continuation/`. [The input manifest](review/public_source_inputs.json) records canonical public URLs, ZIP members and SHA-256 hashes; [the audit output](results/public_source_audit.json) contains source checks without building classifications. Retrieve the exact listed resources before replaying in a new checkout. The audit script verifies retained bytes and does not perform acquisition.

Acquisition pins input hashes, Overture STAC partition selection and a logical building digest. Public release retention and changed API responses can limit future reacquisition; retained local snapshots support replay. Raw inputs and per-building numeric-comparator samples stay under ignored `data/`. The repository contains aggregate results, code and methods.

## Local Singapore tropical cyclone map

Run `.venv/bin/python scripts/serve_singapore_map.py --port 8791`, then open
<http://127.0.0.1:8791/>. This is the completed Singapore pilot shown as an
interactive native-wind-grid / original-building map, with all five return
periods, layer controls, source inspection, neighbourhood views and export.
All 232,804 selected points are retained. Original footprints load on demand;
no national class is transferred to buildings. It uses local frozen inputs,
creates no AWS resources and is not publicly hosted. [Viewer details](web/singapore/README.md).

## Review and provenance

Forge lead `pi-d9b8a908d0092d2322668768365e45bee7ac5d7934acf79c4f37482db8be233e` remains needs_review. [Review questions](review/REVIEW.md) identify the missing processing evidence. A [maintainer inquiry draft](review/WSF_MAINTAINER_INQUIRY.txt) is prepared and has not been sent.

The personal repository is outside Forge's tracked repository registry, so Forge has issued no code-approval challenge. Source evidence and work records remain linked in Forge. Later BIT integration requires its applicable consultation and review. No scientific validation, global run, damage/loss estimate or publication approval is asserted.
