# Tropical cyclone wind exposure of mapped buildings

This new indicator is an exploratory Singapore pilot in the **private, personal** repository [jianzbit/indicator-cyclone-wind-exposure](https://github.com/jianzbit/indicator-cyclone-wind-exposure). Forge lead `pi-d9b8a908d0092d2322668768365e45bee7ac5d7934acf79c4f37482db8be233e` remains **needs_review**. No BIT repository was created, populated or merged by this work.

## Singapore result and the WSF comparison

The selected 2016 land boundary contains **232,804 unique mapped Overture building features** from release **2026-10-21.0**. This is a mapped-inventory denominator with a historical boundary; it is not a census of all present-day physical buildings.

| Result | RP10 | RP100 | RP1000 |
| --- | ---: | ---: | ---: |
| WSF's actual Singapore built-up classification | 100% Very Low | 100% Very Low | 100% Very Low |
| WSF class code and label | 0, <18 m/s | 0, <18 m/s | 0, <18 m/s |
| Buildings assigned Very Low **if the country class is transferred to the Overture inventory** | 232,804 | 232,804 | 232,804 |
| Buildings with an available numeric STORM return-level wind | 0 | 0 | 0 |
| Numeric building wind estimate | unavailable | unavailable | unavailable |

The public [WSF Singapore statistics](https://worldsettlementfootprint.com/api/statistics/adm0?ids=SGP&category=Cyclone) contain real class-zero observations. The latest dated baseline records, covering July–December 2025, place **200.320527594 km² of 200.320527594 km² built-up area** in Very Low at all three return periods. All 20 dated semesters checked per return period have the same uniform class. The [official classification metadata](https://worldsettlementfootprint.com/api/statistics/hazard_metadata) define `level=0` as `Very Low`, `<18 m/s`.

The original Western Pacific STORM files start at **4.95°N** at the raster edge. Singapore is south of that extent. The globally mosaicked derivative sets `NoDataValue=0`; every selected Singapore point and footprint has that mask. **A masked numeric zero in the derivative and WSF's valid ordinal class zero have different meanings.** The original raster extent was checked directly, so the numeric coverage gap is not merely a mosaic-read error.

The first wind-only diagnostic omitted the WSF classification. The comparison now records both. WSF's classification is observable; its preprocessing outside the original basin extent has not been recovered. A uniform country class can be transferred to Overture as an **explicit inferred scenario**. It is not an independently observed building hazard class, a recovered numeric wind or a validated reproduction of WSF preprocessing. Missing cells elsewhere remain unknown.

![Singapore mapped inventory and WSF classification](results/singapore_coverage.png)

## Reproduce

Use Python 3.12 and the frozen dependencies:

```bash
uv venv --python 3.12
uv pip install --python .venv/bin/python -r requirements.txt
.venv/bin/python scripts/acquire_inputs.py
.venv/bin/python scripts/run_singapore.py
.venv/bin/python scripts/compare_wsf.py
.venv/bin/python scripts/plot_singapore.py
.venv/bin/python -m pytest -q
```

Acquisition uses HTTP ranges to extract only the needed archive members and checks their SHA-256 identities. It verifies all Overture STAC partitions intersecting the study bounding box, then extracts building records. Source bytes, selected logical records and dependency versions are pinned. A changed live WSF endpoint causes an identity error; retained local input snapshots support replay. Re-extraction of identical logical building records may change Parquet byte encodings, so the analysis verifies a canonical logical digest as well.

The already-acquired pilot runs offline from `run_singapore.py` onwards. Raw inputs and per-building assignments stay under ignored `data/`. The repository contains code, aggregate results and provenance. Public Overture release retention can limit future reacquisition.

## Outputs and review

- [WSF comparison and conditional building-class scenario](results/wsf_reference_comparison.json).
- [Strict source-wind and exact footprint coverage diagnostic](results/singapore_results.json).
- [Ten-step method card](docs/INDICATOR_CARD.md), [pilot report](results/SINGAPORE_PILOT.md) and [review questions](review/REVIEW.md).
- [Source manifest](source_manifest.json), [input lock](config/singapore.json) and [run provenance](results/run_provenance.json).

Review must resolve WSF preprocessing and the validity of transferring its built-up-area class to the selected building inventory before treating the conditional result as an adopted indicator. This pilot establishes source access, computational accounting and an observed platform comparison. It does not establish building damage, economic loss, wind-model accuracy, all-hazard cyclone risk or global applicability. All later BIT integration remains a separate reviewed action.

Forge's code consultation currently accepts registered repositories only; this new personal repository is untracked. No code-approval challenge was issued. The candidate, work session, source evidence and result artifact are recorded in Forge. See [the provenance scope](review/REVIEW.md#forge-code-provenance-scope) before later integration.
