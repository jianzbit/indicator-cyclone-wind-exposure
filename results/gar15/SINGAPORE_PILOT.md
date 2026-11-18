# Singapore GAR15 × Overture pilot results

Run date: 2026-11-16. Status: **private research pilot computed, pending scientific review**. Results are held in `jianzbit/indicator-cyclone-wind-exposure`; no BIT shared repository was modified.

Within the frozen study boundary representing 2016, all **232,804 Overture buildings** received valid native-grid wind values at all five return periods. Building-point NoData / unknown assignments were **0**. Building footprints clipped to the boundary cover **104.832 km²**, with valid hazard coverage rounding to **100.00%** of that area.

Wind values represent **3-second gusts at 10 m, in km/h**. Each building was assigned the native-grid value at its own point on surface. Positive-area intersections between building footprints and grid cells were calculated separately. No country-level hazard classes or WSF country statistics were used to assign building values.

| Return period (years) | Gust range at building points (km/h) | Building-count-weighted mean (km/h) | Buildings with valid values | Buildings ≥80 km/h |
| --- | ---: | ---: | ---: | ---: |
| 50 | 1.87–2.60 | 2.46 | 232,804 | 0 |
| 100 | 6.02–7.61 | 7.31 | 232,804 | 0 |
| 250 | 16.90–19.44 | 18.94 | 232,804 | 0 |
| 500 | 28.36–31.77 | 31.07 | 232,804 | 0 |
| 1000 | 43.47–47.52 | 46.63 | 232,804 | 0 |

**Interpretation:** Under the GAR15 model, selected boundary and five supplied return periods, all sampled building values fall below the 80 km/h screening threshold. The threshold is drawn from the intensity-screening reference in the GFDRR cyclone methodology. This pilot applies a binary threshold separately at each return period and does not assign WSF Very Low classes. Values below the threshold do not establish an absence of cyclone risk or a probability of building damage.

## Native grid and building-level traceability

The original GAR15 Surfer grid spacing is 0.2713213349°, approximately 30 km here. Representative points for the 232,804 buildings occupy **5 native cells**. Detailed building geometry does not increase wind-field resolution; buildings in the same cell share a modelled wind value. Values at the 1000-year return period are:

| Native row and column | Buildings assigned by representative point | Native gust (km/h) |
| --- | ---: | ---: |
| r215c1045 | 8,037 | 46.57111 |
| r215c1046 | 168,579 | 47.09002 |
| r215c1047 | 20,962 | 47.51618 |
| r216c1045 | 5,704 | 43.46551 |
| r216c1046 | 29,522 | 43.96423 |

The building-level Parquet retains Overture IDs, representative-point coordinates, clipped footprint area and, for each return period, gust values in km/h and m/s, valid/missing status, screening class, and native row and column. Buildings crossing cell boundaries can appear in multiple rows of the area-intersection table; representative-point counts include each building once.

## NoData and verification

- All pixel values, masks and grid transforms agree between the original GRD files and the GeoTIFFs with attached coordinate metadata. No resampling was performed. None of the five original files contains pixels marked as NoData by the GDAL mask; the 180,160 unmasked numeric zeros in each file are preserved. All selected Singapore building points have positive values.
- Missing-value rules remain in place: source NoData, nonfinite values, negative values and locations outside the raster are unknown, with null building-level wind attributes. Artificial-grid tests distinguish missing values from valid zeros.
- All 232,804 × 5 saved building-level wind values, masks, classes, and native row and column indices passed an independent check against the original GRD files. IDs and coordinates also match the frozen Overture geometries.
- Substituting centroids changes 17 buildings' wind values at each return period, with 0 changes in the 80 km/h classification. Separate longitude and latitude shifts of ±0.001° change 875–1,230 buildings' wind values, again with 0 classification changes at each return period. These are sensitivity scenarios, not confidence intervals.
- Return levels increase with return period, with no inversions across 931,216 valid adjacent-period comparisons. High-wind control pixels in the original source also exceed the screening threshold; these controls are engineering checks only.
- Summed projected polygon-fragment areas differ from the unsplit area by approximately 0.00190 m², well below the verification tolerance. Machine-readable results retain unrounded projected areas, so raw percentages can be slightly above 100%.

These checks support mapping and computational consistency. No independent meteorological-reference validation was performed. Structural vulnerability, damage probability, economic losses, storm surge and rainfall impacts were not estimated. The study boundary represents 2016; subsequent reclamation and inventory completeness limit interpretation as a present-day national assessment.

![Native cyclone grid and Overture building locations](singapore_gar15_exposure.png)

## Outputs and reproduction

- [Building-level results](singapore_building_exposure.parquet) (Parquet, approximately 10.5 MB) and [first/last ID examples for each native cell](building_review_sample.csv) (for manual inspection, not a statistical validation sample).
- [Compact results](summary.json), [full statistics](singapore_results.json) and [native-cell accounting](native_cell_accounting.csv).
- [Run-kernel verification](validation.json), [independent saved-output audit](independent_audit.json), [run provenance](run_provenance.json) and [artifact checksum manifest](artifact_manifest.json).

Executed kernel commit: `c7b0bddbc867bee30241eac5287d0ef0e8b75bdf`. Building-level file SHA-256: `e190d7114068b0082c512eef05f05d93302b866c8a3a9c5a905b72e5ac3a9cd4`.

```bash
.venv/bin/python scripts/acquire_gar15.py
.venv/bin/python scripts/run_gar15_singapore.py
.venv/bin/python scripts/audit_gar15_singapore.py
.venv/bin/python scripts/plot_gar15_singapore.py
.venv/bin/python -m pytest -q
```

Raw inputs are retained under the ignored `data/` directory and pinned by the URLs and SHA-256 hashes in the configuration. Original wind archives and full Overture inputs were not committed to Git. HDX/UNDRR noncommercial scientific-use and attribution terms, together with Overture and boundary ODbL attribution, are retained.

Sources: [HDX GAR15](https://data.humdata.org/dataset/cyclone-wind-100-years-return-period), [original UNDRR coordinate declaration](https://risk.preventionweb.net/), [GFDRR cyclone threshold](https://gfdrr.github.io/thinkhazardmethods/#tropical-cyclone-hazard-levels), [frozen configuration](../../config/singapore_gar15.json), and [method verification](../../review/GAR15_METHOD_VERIFICATION.md).
