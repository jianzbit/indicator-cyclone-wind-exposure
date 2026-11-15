# Tropical cyclone wind exposure of mapped buildings

This new indicator remains a **needs-review research candidate** in the personal **private** repository [jianzbit/indicator-cyclone-wind-exposure](https://github.com/jianzbit/indicator-cyclone-wind-exposure). No BIT repository has been created, populated or merged by this work.

## Current Singapore status — original CRS verified, execution held

**The selected source is now HDX GAR15. No GAR15 building overlay has been run.** The user's latest instruction is to continue original-coordinate-system research and not run yet. `config/singapore_gar15.json` therefore keeps `execution_hold: true`; the runner stops before reading buildings or creating results. There is no working-datum override.

The [original UNDRR download page](https://risk.preventionweb.net/) explicitly declares **GCS_WGS_1984** in the Info panels for all five cyclone return periods. Node bounds match the HDX headers exactly. The original UNDRR and HDX RP50/RP100 unpacked grids also have identical SHA-256 hashes. See [the original-CRS evidence](review/GAR15_ORIGINAL_CRS.json) and [method verification](review/GAR15_METHOD_VERIFICATION.md).

| Verified source property | GAR15 interpretation |
| --- | --- |
| Geographic reference | WGS84 / EPSG:4326, declared by original publisher metadata; untagged in the Surfer file |
| Wind intensity | Peak 3-second gust at 10 m, km/h; divide by 3.6 for m/s gusts |
| Return periods | 50, 100, 250, 500, 1000 years |
| Native support | 0.2713213349 degrees, approximately 30 km near Singapore |
| Proposed screening bins | Each RP independently: valid gust <80; >=80 km/h; unknown retained |
| Building assignment | Each footprint's representative point to its own native cell; exact footprint/cell area overlap separately |

The 80 km/h threshold comes from GFDRR's cyclone-specific methodology. The binary screening bins are not WSF classes or damage probabilities. The workflow never takes a country-level class as building hazard input and never treats masked NoData as low wind.

Source archives, a native Surfer decoder, independent sampling checks and the paused overlay pipeline are prepared. The frozen Overture 2026-10-21.0 inventory contains 232,804 selected features inside the 2016 study boundary; this is an inventory count. Coarse wind support is retained. The source supports broad research screening, with no structural vulnerability or damage/loss estimate.

## Prepared GAR15 workflow

```bash
.venv/bin/python scripts/acquire_gar15.py --hazard-only
.venv/bin/python -m pytest -q
```

Acquisition downloads and hashes the five hazard archives only; it does not overlay buildings. Without `--hazard-only`, it also verifies/acquires the frozen inventory inputs. `scripts/run_gar15_singapore.py` and `scripts/plot_gar15_singapore.py` are prepared for a later resumed run. The current execution hold must remain in place until the user resumes. No `results/gar15/` output is claimed. Source facts and fixture checks are not wind-model validation.

## Separate WSF and earlier STORM investigation

WSF reports 100% of Singapore built-up area in Very Low (<18 m/s). This is a country reference only. WSF's exact wind raster, mask handling and continuous class boundaries remain unresolved. Its homepage links STORM synthetic tracks v4, while the previously investigated fixed-return-period wind comparator is a separate product. That comparator lacks valid Singapore support; the legacy results below preserve that finding. The independent GAR15 choice does not reproduce WSF preprocessing.

The country-to-building transfer was withdrawn; no such classification is active. [WSF processing audit](review/WSF_PROCESSING_AUDIT.md), [public-source comparison](review/CYCLONE_DATA_OPTIONS.md) and [EnergyData link checks](review/ENERGYDATA_RESOURCE_CHECK.json) preserve those earlier investigations. The user's public-source-only instruction remains in force; no external inquiry was sent.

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

## Review and provenance

Forge lead `pi-d9b8a908d0092d2322668768365e45bee7ac5d7934acf79c4f37482db8be233e` remains needs_review. [Review questions](review/REVIEW.md) identify the missing processing evidence. A [maintainer inquiry draft](review/WSF_MAINTAINER_INQUIRY.txt) is prepared and has not been sent.

The personal repository is outside Forge's tracked repository registry, so Forge has issued no code-approval challenge. Source evidence and work records remain linked in Forge. Later BIT integration requires its applicable consultation and review. No scientific validation, global run, damage/loss estimate or publication approval is asserted.
