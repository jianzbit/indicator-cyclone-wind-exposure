# Singapore pilot status after source-method investigation

14 November 2026. **Building hazard classes and exposure shares remain uncomputed.**

The selected Overture inventory contains 232,804 building features. The previous optional transfer of WSF's country class to that inventory is withdrawn. No current output assigns these buildings to Very Low or reports zero buildings in higher classes.

WSF's own country API reports 100% of Singapore built-up area as level 0, Very Low (<18 m/s), for baseline RP10/100/1000. That observation remains a separate reference about WSF built-up area.

A new source check establishes that the homepage cites STORM tracks v4, DOI 10.4121/12706085.v4. The older pilot's fixed-return-period numeric comparator, DOI 10.4121/12705164.v4, is a separate product. The actual WSF wind raster and its processing are not identified by that citation. The comparator's missing Singapore support cannot establish WSF's treatment of that area.

The reviewed frontend reads backend levels and areas; it does not create wind classes. Published class labels do not document continuous threshold endpoints, rounding, domain extension, missing values, resampling or pixel aggregation. The inspected public asset listings expose WSF Tracker, not a cyclone processing raster. See the [complete audit](../review/WSF_PROCESSING_AUDIT.md).

The older comparator coverage result, exact-area diagnostic, positive source-pixel controls and their run provenance are retained unchanged from commit 1b98d5f913bc799b44e789022b75bbabf42c0871. They remain diagnostics of those frozen files. No new Singapore hazard/exposure computation is made in this correction.

The country-reference comparison now produces no building assignment file. Seven tests pass, including a no-transfer regression. An inquiry to the official maintainers is drafted and unsent. Building exposure will be recalculated only after the actual spatial hazard product and applicable processing rules are confirmed. Scientific adoption, publication and BIT integration remain pending.

The continued public-source audit verifies current RCP8.5 2050 country statistics as well as baseline, and inspects nine public WSF layer-table versions and the actual precomputed cyclone statistics schema. It still does not identify WSF's wind raster or its Singapore processing. The user selected public-source research only, so no maintainer inquiry is sent.

Alternative-source file checks now include the user's HDX GAR15 link, which has nonzero Singapore coordinate probes in RP100 and RP1000. Its approximately 30 km Surfer grids lack embedded CRS/unit tags and use a different source-family gust convention. The World Bank alternative has unmasked stored zeros with unresolved semantics. Climate Data Factory documents the same STORM lineage as Zenodo. These are source diagnostics only; no new building hazard classes, loss estimates or alternate-source pilot results have been created. See [data options](../review/CYCLONE_DATA_OPTIONS.md) and [public audit](public_source_audit.json).
