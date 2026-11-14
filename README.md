# Tropical cyclone wind exposure of mapped buildings

This new indicator remains a **needs-review research candidate** in the personal **private** repository [jianzbit/indicator-cyclone-wind-exposure](https://github.com/jianzbit/indicator-cyclone-wind-exposure). No BIT repository has been created, populated or merged by this work.

## Current Singapore status

**Building hazard classifications are not computed.** The previous country-to-building class-transfer scenario has been withdrawn at the user's request. Its code and current aggregate outputs have been removed; local per-building scenario assignments are archived outside the active output directory.

The selected 2016 land boundary contains 232,804 mapped Overture building features from release 2026-10-21.0. This remains an inventory count, not a count of buildings in a cyclone hazard class.

| Separate evidence | Current result |
| --- | --- |
| WSF's own Singapore built-up-area statistic | 100% Very Low (<18 m/s), baseline 2020, RP10/100/1000 |
| Building hazard classes or class shares from that country statistic | Not generated |
| Previously selected STORM wind comparator | No valid numeric wind in the selected Singapore frame |
| Identity of that comparator as WSF's exact input | Unconfirmed |
| WSF's actual preprocessing and continuous numeric class boundaries | Unconfirmed |

A new source check found that the website links [STORM synthetic cyclone tracks v4](https://doi.org/10.4121/12706085.v4). The previously selected [fixed-return-period wind product](https://doi.org/10.4121/12705164.v4) is a separate product. This establishes source lineage but does not identify WSF's exact wind raster. The tracker-only public download, metadata labels and country statistics do not disclose its treatment of outside-domain cells, NoData, resampling or numeric boundary inclusivity.

See the [processing investigation](review/WSF_PROCESSING_AUDIT.md), [machine-readable evidence ledger](review/wsf_processing_evidence.json) and [Singapore status report](results/SINGAPORE_PILOT.md). Building exposure will be updated only after the spatial hazard input and applicable processing rules are confirmed. Country totals cannot supply building-level classes.

The continued public-source audit checked nine publicly listed WSF layer-table versions and the current cyclone statistics file's schema. Those expose precomputed class areas, with no wind-input object or mask/classification specification. Both baseline and RCP8.5 2050 country observations remain separate from buildings. The user requested public-source research only; no external inquiry is being sent.

The user's candidate links are compared in [Cyclone data options](review/CYCLONE_DATA_OPTIONS.md). HDX GAR15 has nonzero Singapore raster samples, at approximately 30 km support, and uses a different gust convention from STORM. Zenodo is the existing masked-zero comparator; Climate Data Factory describes an assembly of the same STORM inputs. EnergyData references the GAR15 model family, but its tested GeoNode links currently return unrelated HTML, with no raster acquired; its catalogue licence also differs from HDX's terms. No alternative source has been adopted as a WSF reproduction or assigned to buildings.

![Inventory and separate WSF country reference](results/singapore_coverage.png)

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
