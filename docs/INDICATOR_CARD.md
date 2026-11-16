# Mapped building exposure to modelled tropical cyclone gusts

BIT-INDICATOR-CARD v1 · GAR15 research candidate v0.2 · 2026-11-16 · owner: Jian Zheng

Forge prospective lead: `pi-d9b8a908d0092d2322668768365e45bee7ac5d7934acf79c4f37482db8be233e`. Scientific adoption remains pending. Personal private staging: `jianzbit/indicator-cyclone-wind-exposure`. No BIT shared repository changes.

## 1. Quantity and intended use

Screen mapped building stock against GAR15 tropical-cyclone gust return levels. Atomic units are unique Overture building polygons and representative points; hazard support remains the native approximately 30 km grid. Singapore is the selected pilot boundary. This is broad research screening to identify where finer data are needed, without local planning or engineering claims.

**The user resumed execution and the Singapore pilot is computed.** All 232,804 selected buildings have valid positive GAR15 gust values at all five return periods, with zero unknown assignments. Each building's native-cell value is retained; all are below80 km/h. Original CRS verification, computational checks and the saved-output audit are complete. Independent wind-model validation and scientific adoption remain pending.

## 2. Data and support

HDX's UNDRR GAR15/CAPRA Surfer 6 binary grids provide RP50/100/250/500/1000. Coordinates are WGS84 (EPSG:4326), confirmed in all five original UNDRR layer Info panels. RP50/RP100 UNDRR and HDX GRD bytes have identical SHA-256 hashes. Other periods have matching original metadata titles and node bounds. Files themselves do not embed CRS or units. The node spacing is 0.2713213349009677 degrees. [Original-source evidence](../review/GAR15_ORIGINAL_CRS.json) separates metadata observation from byte identity checks.

The original CIMNE–INGENIAR method defines 3-second gusts at 10 m; GFDRR states km/h. No gust-to-sustained-wind conversion is made. GAR 2015 is a model vintage, not observed 2026 weather or a CMIP6 projection.

Overture release 2026-10-21.0, type=building only: 284,995 unique bbox records; 232,804 selected representative points in the pinned 2016 geoBoundaries Singapore boundary (SGP-ADM0-21272760, commit9469f09). The selected inventory is the denominator of the computed pilot. Later reclamation and source completeness remain limitations. Overture and boundary attribution follow ODbL.

## 3. Missingness and class semantics

The Surfer NoData sentinel is 1.701410009187828e38; masks are preserved. Nonfinite/negative and outside-grid assignments remain unknown. Unmasked zeros remain numeric model values, without a zero-risk interpretation. Unknown is never recoded as low wind. No country hazard class enters building assignment.

## 4. Dependence and coherence

Return periods are alternative levels of the same wind model, not independent scores. No component composite is constructed. The earlier STORM/WSF investigation shares lineage and cannot independently validate GAR15. WSF built-up area and Overture building counts describe different populations.

## 5. Scale and thresholds

Use an explicit 80 km/h gust threshold independently for each supplied return period: [0,80) below_threshold; [80,infinity) at_or_above_threshold; unknown retained. Equality is upper-bin, with no preclassification rounding. These are binary research screening bins, not Saffir-Simpson categories, WSF labels or damage probabilities. ThinkHazard's contradictory frequency bullets are not implemented as four-class risk labels. No resampling, wind downscaling or invented RP10 occurs.

## 6. Weights

Building counts give one weight per unique selected building. Physical footprint overlap uses boundary-clipped area in EPSG:6933, separately. Footprint area is not floor area, economic value, occupancy or population. No normative weights are used.

## 7. Aggregation

Each building receives the value of its own native nearest-node support cell using its representative point. Retain source row and column. Separate centroid sampling measures assignment sensitivity. Exact positive footprint/cell intersections give valid area, unknown area and threshold-exposed footprint area. Point and area denominators remain distinct.

For each RP, report valid/unknown coverage, raw gust summary, counts and conditional threshold shares. With no valid assignments, conditional shares are null. Exposed/total inventory and (exposed+unknown)/total give deterministic lower/upper bounds, not confidence intervals. Hazard values are not spatially refined by detailed building geometry.

## 8. Checks and uncertainty

Executed source checks: five HDX archive/member hashes and identical native headers; original publisher CRS for all five layers; two original UNDRR GRD identity controls. Thirteen fixture/legacy tests passed. Executed artificial-grid tests cover south-first row orientation, node centres and half-cell edges, 80 km/h equality, missingness, unknown denominators, different adjacent buildings receiving different local classes, and the execution hold.

Executed on the complete selected building frame: independent raw-node sampling at all five periods, full original-GDAL matrix/transform comparisons, centroid and coordinate-shift sensitivity, exact footprint accounting, return-level monotonicity and positive source-pixel controls. A separate saved-output audit matches original Overture IDs/representative points, raw GDAL values/masks and source-cell indices. Global masks and values are preserved. Building points occupy five native cells. Centroids change17 numeric assignments per period; +/-0.001-degree shifts change875–1230, with no80 km/h class change. There are zero monotonicity violations over931216 valid adjacent-period pairs. Projected split-area sums differ from the unsplit total by0.00190m², within declared numerical tolerance. No model is fitted and no independent wind-model validation is claimed. Source vintage, approximately 30 km support, inventory completeness and historical boundary limit interpretation.

## 9. Presentation and supported use

The [computed pilot report](../results/gar15/SINGAPORE_PILOT.md) includes a native wind-cell map, Overture building locations and per-RP gust summaries. Results retain resolution, unknown coverage, unit/averaging convention and source provenance. Gust ranges are1.87–2.60,6.02–7.61,16.90–19.44,28.36–31.77 and43.47–47.52km/h for RP50/100/250/500/1000. All80km/h threshold counts are0; this is not a zero-risk or damage-probability estimate. The earlier country-to-building scenario is withdrawn. Legacy comparator outputs remain unchanged and labelled separately.

## 10. Other indicators and next decisions

This is a new cyclone-wind exposure candidate, complementary to flood, heat, wildfire and landslide work. It excludes cyclone rainfall, storm surge, physical vulnerability, loss and damage probability. The authorized Singapore native-grid overlay is complete and retained in personal private staging. Wider rollout, scientific adoption and BIT integration require later review.

The full [GAR15 method verification](../review/GAR15_METHOD_VERIFICATION.md), [source lock](../config/singapore_gar15.json) and [legacy WSF audit](../review/WSF_PROCESSING_AUDIT.md) retain the respective evidence. The pre-GAR15 card remains in git history at commit58cef0c06b3c097f31bf2a20a65122d20c411f30.
