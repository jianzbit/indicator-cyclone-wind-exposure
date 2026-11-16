# GAR15 native-grid method verification

16 November 2026. The user selected HDX GAR15 for a Singapore building-stock pilot, with coordinate system, wind units and classification checked before overlay. The user explicitly resumed the Singapore pilot after original-CRS confirmation. The native-grid overlay is now computed and independently audited; scientific review remains pending. Personal private `jianzbit` repository only. No BIT shared repository or national-class assignment is used.

## Coordinate encoding and datum status

All five HDX downloads are **Surfer 6 binary grids**, identified by `DSBB`, rather than the catalogue's ARC/INFO format label. Each has 1,327 columns and 424 rows, with the same node coordinates:

- X nodes: -180.0 to 179.77209007868316.
- Y nodes: -55.0 to 59.768924663109345.
- Spacing: 0.2713213349009677 degrees in each direction, approximately 30 km near Singapore.
- Payload: 56-byte little-endian header plus 562,648 float32 node values.

The [Golden Software specification](https://surferhelp.goldensoftware.com/topics/surfer_6_grid_file_format.htm) defines node-coordinate extents, west-to-east columns, and south-to-north stored rows. The analysis flips the row order and places the outer raster edges half a spacing beyond the outermost nodes. It does not treat the node coordinates as outer pixel edges. An independently specified asymmetric fixture checks the orientation and centres; each selected building will also be checked using a second sampler reading the raw south-first payload.

**Original publisher metadata confirms WGS84.** On the [UNDRR GAR download page](https://risk.preventionweb.net/), open the Info link for each cyclone layer. All five metadata panels explicitly declare `Reference system: GCS_WGS_1984`. Their four node bounds exactly match the HDX headers. `pyproj.CRS.from_user_input('GCS_WGS_1984').to_authority()` returns `EPSG:4326`; analysis uses longitude/X first.

For stronger source identity, the original UNDRR RP50 and RP100 archives were downloaded. Despite different archive/member filenames, their unpacked GRD SHA-256 values are identical to HDX: RP50 `15db685184dfa82d9f0ce4340e805de9826f2773ae35cdd40ba7c4a2ac1e9a72`, RP100 `10582d9c05578a200248f785ddb426a175856dfc1fb5feb28035c30100619f3c`. The other three original metadata panels were checked, but their UNDRR archives were not additionally downloaded. [The evidence ledger](GAR15_ORIGINAL_CRS.json) distinguishes metadata checks from byte comparisons. The untagged file is assigned the publisher-declared reference system; this is no longer a working-datum assumption. JRC's adapted WGS84 layer and the AmeriGEOSS GFDRR metadata are corroboration only.

The user resumed execution; `execution_hold` is now false under that explicit instruction. The working-assumption override remains removed. The actual run produced per-building values/statuses/cell indices, exact footprint statistics, validation outputs and a native-grid plot. Thirteen fixture/legacy tests and a full saved-output original-GRD audit passed. Alignment shifts of +/-0.001 degree are executed sensitivity checks, not confidence intervals or claimed error bounds.

Direct HTTP access to the legacy source returned 403; normal browser access to the original download page and its Info panels worked. The now-unrelated GeoNode domain and absence of exact-path Wayback snapshots did not establish source absence. The original UNDRR metadata resolves the earlier CRS evidence gap.

## Wind units and averaging convention

The [GFDRR ThinkHazard methodology](https://gfdrr.github.io/thinkhazardmethods/#tropical-cyclone-hazard-levels) explicitly describes these GAR15 maps as **peak wind velocity in km/h**. The [original CIMNE–INGENIAR method](https://www.preventionweb.net/english/hyogo/gar/2015/en/bgdocs/CIMNE-INGENIAR,%202014a.pdf), PDF pages 41–42 and 48, defines the strong-wind intensity as **3-second gust speed at 10 m over the surface** and explains the gust conversion. The original grids lack unit tags, so the future normalization will attach this convention explicitly. Dividing km/h by 3.6 changes units only; it does not convert gusts into sustained winds. The retained method PDF SHA-256 is `59836c22e64768ebfb501f89c6998ca2f55f8c67f3b122802bb872dffcc9def4`.

Return periods are 50, 100, 250, 500 and 1000 years. There is no 10-year resource, and none is invented or extrapolated. Hazard vintage is GAR 2015; building inventory vintage is Overture 2026-10-21.0. These are not observed 2026 cyclone conditions or future climate projections.

## Classification used for the pilot

GFDRR's cyclone-specific summary and intensity discussion define an **80 km/h** screening threshold for GAR15. For each return period independently:

| Code | Explicit interval and status |
| --- | --- |
| `below_threshold` | Valid native gust value in [0, 80) km/h. |
| `at_or_above_threshold` | Valid native gust value >=80 km/h. |
| `unknown` | Source NoData, nonfinite/negative value, or outside-raster location. |

No rounding is applied before comparison; equality belongs to the upper bin. Raw km/h and converted m/s gusts are retained. These are research screening bins, not building damage probabilities, WSF intensity classes, or Saffir-Simpson categories.

ThinkHazard's generic table labels the intensity as mean wind, while its cyclone-specific section identifies peak wind. The frequency summary/table uses 50/100/1000-year thresholds, but later bullets inconsistently list 10/50/1000. This implementation uses the documented cyclone-specific 80 km/h intensity threshold separately at each supplied return period; it does not reproduce four-class frequency labels or resolve those contradictions by guessing.

## Spatial assignment and accounting

The selected-country Overture frame is frozen by its existing STAC, geometry/identity digest and 2016 boundary. Each unique building receives the value of its own representative point's native node-support cell. Separate centroid sampling measures assignment sensitivity. Exact positive-area intersections between boundary-clipped building footprints and native cells provide area coverage and threshold-exposed footprint statistics. This is a piecewise-constant nearest-node representation of a coarse model, with no interpolation or wind downscaling.

Source NoData is 1.701410009187828e38 under [GDAL's GSBG convention](https://gdal.org/en/stable/drivers/raster/gsbg.html); its mask is retained. NoData is never replaced by zero or a low class. A zero without a missing mask remains a numeric source value, without a zero-risk interpretation. The actual Singapore candidate probes examined so far are nonzero.

Representative-point counts and footprint areas have different denominators and are reported separately. Unknown coverage stays visible; a completely unknown population produces null conditional shares. Every assigned row retains the source row and column, so the result can be traced back to the spatial grid. Neither WSF nor any country-level hazard classification is an input.

## Verification and research limits

Checks cover archive/member hashes, source header encoding, half-cell positioning, row reversal, exact threshold equality, masks, unknown denominators, adjacent buildings receiving different source classes, complete STAC partition selection and logical building identity. The completed full run checked all selected points against raw node sampling, original-GDAL decoding when available, monotonic return levels, centroid/coordinate shifts, exact-area accounting and an in-domain positive source-pixel control. Positive controls are engineering checks, not validation of the wind model.

HDX's GAR15 terms allow noncommercial scientific research with attribution. The source limits intended use to broad screening and identifying where finer data are needed, and excludes local planning/critical decisions. This pilot is a private building-stock research comparison at approximately 30 km hazard support. It does not estimate structural vulnerability, rainfall, surge, damage probability or economic loss. The EnergyData catalogue's broader licence label has not been applied to the HDX resources. Overture and the boundary retain their ODbL attribution.

## Executed Singapore findings, 16 November 2026

All232804 selected building points have valid positive gust values at all five periods, spanning five native cells. NoData/unknown point counts are0. RP50/100/250/500/1000 ranges are1.86577–2.60079,6.01875–7.61148,16.90399–19.43608,28.36085–31.76968 and43.46551–47.51618km/h. All values remain below80km/h; no damage/zero-risk claim follows.

The original GRD and normalized grids have identical values, transforms and masks. Original global masks have0 NoData pixels; each source has180160 unmasked numeric zeros, all retained. The selected Singapore values are positive. Missing-value behavior is checked with artificial masked/valid-zero inputs; it was not exercised by a missing Singapore pixel. Every saved building row matches its original Overture ID and representative-point coordinates; all five saved gusts and cell indices match the independent original GDAL path.

Centroid choice changes17 gust assignments per period; coordinate shifts change875–1230, with0 threshold-class changes. Return levels pass931216 valid adjacent-period comparisons. The split projected footprint-area sum exceeds the unsplit total by0.0019006m², within rtol1e-10 plus atol0.01m²; unrounded percentages are retained in machine data. These are numerical consistency/sensitivity checks, not independent wind-model validation.

See [the pilot report](../results/gar15/SINGAPORE_PILOT.md), [raw statistics](../results/gar15/singapore_results.json), [saved-output audit](../results/gar15/independent_audit.json) and [execution provenance](../results/gar15/run_provenance.json). The executed kernel is commit`c7b0bddbc867bee30241eac5287d0ef0e8b75bdf`.
