# Singapore cyclone-wind pilot

Date: 14 November 2026. Status: private exploratory research, needs review.

## Observed platform classification and raw wind availability

WSF's official public API places all Singapore built-up area in **Very Low (<18 m/s)** at baseline RP10, RP100 and RP1000. The latest dated record for each return period covers 1 July–31 December 2025: 200.320527594 km² in this class, equal to the entire reported built-up denominator. Twenty dated semester records per return period confirm the same uniform classification. Metadata explicitly define class code 0 as Very Low.

Original STORM Western Pacific GeoTIFFs begin at 4.95°N. The selected Singapore inventory is south of that extent. The global mosaic explicitly declares numeric value 0 as NoData. Consequently, both the point and exact-footprint calculations have 0% valid numeric wind coverage. The raw mask does not establish that WSF has no classification.

These are different measurements: WSF reports an ordinal class for built-up area, while the original files provide numeric wind return levels within their extent. WSF's preprocessing outside that extent has not been obtained.

## Building inventory and conditional transfer

The frozen bounding-box extract has 284,995 unique records. Point-on-surface country selection retains **232,804 building features**; 52,191 lie outside the selected historical land boundary. There are no duplicate IDs or invalid-geometry exceptions. The boundary represents 2016; later reclamation and omitted outlying areas remain limitations.

The selected boundary-clipped footprints total **104,832,466.085 m²** (104.832466 km²), measured in EPSG:6933. Footprint area and WSF built-up area have different definitions and denominators.

An explicit inference scenario transfers WSF's uniform country built-up class to the selected Overture inventory. Under that assumption, all 232,804 buildings and 100% of the clipped footprint area are Very Low at each return period. Low-or-higher counts are zero **within that scenario**. The scenario does not recover a numerical wind value or validate a building-level hazard map. The observed WSF country classification and the inferred Overture assignments carry separate evidence-status fields.

## Computational checks

All Overture STAC bounding-box partition matches are selected. Logical inventory and source hashes are fixed. Point-on-surface versus centroid country selection changes 1 memberships; class coverage remains zero in the raw wind field. Exact positive-area overlap finds 16 native mosaic cells intersecting selected footprints; all are masked. A separate rasterio sampling implementation agrees with every selected point in each return period.

A known nonzero source pixel near Manila verifies the numeric-wind path independently of the Singapore gap:

| Return period | Source-pixel wind (m/s) |
| --- | ---: |
| 10 years | 35.682415 |
| 100 years | 46.031155 |
| 1000 years | 52.007187 |

These single-pixel engineering controls are not a second country pilot or independent validation of STORM's wind accuracy. Six synthetic-fixture tests pass, covering mask semantics, unknown denominators, invalid values, footprint crossings and line touches, identity conflicts, and contradictory WSF reference records.

## Limits and review

The initial wind-only interpretation was incomplete as an explanation of the WSF result shown by the user. This reconciliation preserves the valid source-mask diagnostic and adds the actual platform evidence. Review is required for WSF preprocessing, the aggregate-to-building class transfer, historical boundary support, inventory completeness and production threshold semantics. No generic filling of missing pixels has been implemented. No scientific adoption, independent wind validation, losses, population exposure, global run, publication or BIT merge is asserted.

Sources: [WSF Singapore statistics](https://worldsettlementfootprint.com/api/statistics/adm0?ids=SGP&category=Cyclone), [WSF classification metadata](https://worldsettlementfootprint.com/api/statistics/hazard_metadata), [original STORM v4](https://doi.org/10.4121/12705164.v4), [global GeoTIFF v2](https://doi.org/10.5281/zenodo.10931452), [wind-return-period methods](https://www.nature.com/articles/s41597-020-00720-x), [Overture Buildings](https://docs.overturemaps.org/guides/buildings/).
