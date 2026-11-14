# Mapped building exposure to modelled tropical cyclone wind

BIT-INDICATOR-CARD v1 · exploratory pilot v0.1 · 2026-11-14 · owner: Jian Zheng

Forge prospective lead: `pi-d9b8a908d0092d2322668768365e45bee7ac5d7934acf79c4f37482db8be233e`. Canonical indicator adoption and scientific approval are pending. Implementation: `jianzbit/indicator-cyclone-wind-exposure`, personal private staging.

## 1. Quantity and intended use

Screen mapped building stock against tropical cyclone wind return levels and ordinal hazard classes. Initial reporting unit: the selected Singapore land boundary. Atomic units: unique Overture building polygons and representative points; wind support remains the native grid. Users are building-stock analysts considering where further hazard and vulnerability assessment is needed. No stakeholder sign-off or commissioning approval is asserted.

Current outputs comprise a frozen numeric-comparator coverage diagnostic and an independent WSF country-statistic reference. No country-to-building transfer is permitted. Building exposure remains uncomputed until the actual WSF spatial hazard product and processing rules are confirmed.

## 2. Data and support

STORM original fixed-return-period Western Pacific GeoTIFFs, DOI [10.4121/12705164.v4](https://doi.org/10.4121/12705164.v4), and the globally mosaicked [Zenodo v2 derivative](https://doi.org/10.5281/zenodo.10931452), baseline/constant, RP10/100/1000. Winds represent 10-m-height, 10-minute sustained wind; delivered pixels are 0.1° by 0.1°, nominally about 10 km. No resampling or downscaling occurs. Calibration is historical baseline climate, not observed 2026 weather. Original WP raster bounds are 100.05°E to 180.15°E, 4.95°N to 59.95°N.

Overture release 2026-10-21.0, `theme=buildings/type=building`, contains 284,995 unique bounding-box records and 232,804 selected-country features. `building_part` is excluded by source partition. The pinned STAC snapshot independently confirms the single intersecting partition. IDs, selected lineage fields and geometries have a logical digest. This does not independently validate feature completeness.

The geoBoundaries gbOpen Singapore boundary, ID SGP-ADM0-21272760, represents 2016 and is pinned at commit 9469f09. Later reclamation and omitted outlying areas limit current-country interpretation. WSF's separate administrative boundary and built-up population are not identical to this building frame.

WSF public statistics and hazard metadata were retrieved on 2026-11-14 and checksummed. The observed reference is its baseline scenario labelled 2020, not the RCP8.5 future scenario. The repository input lock records every URL and checksum used for analysis.

## 3. Missingness and class semantics

Original STORM files do not contain Singapore. All selected Singapore cells in the global derivative have a zero value masked as NoData. Numeric wind coverage is 0% for points and exact footprint area, at all three return periods. Wind statistics and valid-denominator exposure shares remain null.

WSF `level=0` is a valid **ordinal Very Low class**, not a missing numeric value. Its API assigns 100% of Singapore built-up area to this class. These actual records are retained separately. The earlier optional transfer to Overture is withdrawn. No building class or share is generated. The WSF preprocessing rule has not been recovered. No generic NoData-to-VeryLow replacement is applied to other regions or masks.

## 4. Dependence and coherence

The three return periods are alternative hazard severities, not independent components. STORM and WSF share source lineage, so their agreement cannot provide independent validation. WSF built-up area and Overture building counts are different populations. No factor analysis or composite redundancy test is applicable to this single-hazard pilot.

## 5. Scale and thresholds

Keep physical wind units and ordinal labels. Raw numeric diagnostic thresholds are 20, 29, 37.6, 43.4, 51.1 and 61.6 m/s. The study stores event winds from 20 m/s upward and uses converted 10-minute thresholds. Its tables differ in threshold rounding, so these raw cutoffs are not asserted to reproduce WSF's category boundaries. WSF's labels are preserved verbatim in its reference output. No composite normalization or national ranking is used.

## 6. Weights

Building-count shares use one weight per unique selected building. A separate physical-area calculation uses boundary-clipped polygon area in EPSG:6933. Point-assigned full-footprint weights are an additional diagnostic. Footprint area is not gross floor area, asset value, occupancy or population. No normative component weights apply.

## 7. Aggregation

Numeric point exposure at threshold v is the count of valid point-assigned winds at least v divided by valid wind assignments. Coverage is valid assignments divided by the mapped inventory. Report lower/upper mapped-inventory bounds when unknown assignments exist. Zero valid assignments produces a null conditional share.

Exact area exposure intersects native wind cells with selected boundary-clipped footprints, then sums projected positive overlap areas. Shared cell edges contribute zero area. Valid-area exposure divides by valid-covered footprint area; separate unknown-area bounds remain visible. Native observations are not split into finer wind estimates.

No reference-transfer scenario is active. The 232,804 selected buildings and their 104,832,466.085 m² clipped footprints are an inventory frame, with no WSF-derived building hazard classes or class shares.

## 8. Checks and uncertainty

Actual checks include input hashes; ID uniqueness; geometry validity; complete STAC bbox partition selection; source original extent; point versus centroid sampling; exact area overlap; a separate rasterio sampler for every selected point; and positive source-pixel controls in Manila. Those control pixels are engineering checks, not a second country pilot or wind-model validation.

All Singapore point, centroid and area methods find the same missing numeric support. WSF baseline observations consistently put all dated Singapore built-up totals in class zero. Synthetic fixtures verify masked versus valid zeros, unknown denominators, out-of-bounds/nonfinite/negative inputs, thresholds, edge-only touches, conflicting identities, contradictory country-reference records, and a no-country-transfer regression.

Spatial holdout is inapplicable: no model is fitted here. Boundary/aggregation sensitivity and threshold accuracy cannot be scientifically assessed with an all-missing numeric local field. Overture completeness, the historical boundary, WSF classification preprocessing and exact input identity require confirmation. No probability distribution is available for these errors; deterministic bounds and scenario differences are not confidence intervals.

## 9. Presentation and supported use

Show WSF country statistics separately from the unclassified building inventory. No transfer to Overture is performed. The cumulative built-up chart on the WSF site describes change in built-up area within a fixed hazard class, not a measured change in cyclone wind. Current outputs are private research diagnostics. Scientific validation and publication approval are not asserted.

## 10. Other indicators and next decisions

This is a new candidate cyclone-wind indicator, complementary to wildfire, flood, heat and landslide exposure work. It does not replace those indicators or measure cyclone rainfall, storm surge, structural vulnerability or economic damage. WSF is a same-lineage comparison. Review should obtain its preprocessing or classified hazard raster, confirm the exact input product, missing-value and continuous-class rules before building exposure, and use an in-domain positive pilot if numeric wind diagnostics are required. Wider rollout and BIT integration await a later decision.

## Source-identity correction, 14 November 2026

The WSF homepage cites STORM synthetic tracks v4 (10.4121/12706085.v4). The fixed-return-period wind product used in the numeric comparator (10.4121/12705164.v4) is a separate product and is not established as WSF's exact input. The original comparator provenance remains tied to commit 1b98d5f913bc799b44e789022b75bbabf42c0871; no new building-exposure run is made. See the processing audit and evidence ledger. The country-to-building scenario has been withdrawn at the user's request.
