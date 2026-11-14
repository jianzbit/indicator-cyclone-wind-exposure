# WSF cyclone processing investigation

14 November 2026. Outcome: **partially resolved; actual geospatial preprocessing remains unconfirmed**. Singapore building exposure is not updated, and country-to-building assignment is withdrawn.

## Confirmed evidence

| Question | Direct evidence | Finding |
| --- | --- | --- |
| What does the website cite? | Homepage Cyclones link and the linked 4TU version-4 API record | STORM IBTrACS present-climate synthetic cyclone tracks, DOI 10.4121/12706085.v4. The record contains STORMV4.zip, a basin KML and a README. |
| Is this the previously selected wind product? | Separate 4TU metadata | Fixed-return-period wind rasters, DOI 10.4121/12705164.v4, are a different product. The citation does not establish which derived wind product WSF actually ingests. |
| Where do displayed levels come from? | Deployed map JavaScript, hazard transform function eM, and the public API response | The reviewed chart code reads existing `level` and `hazard_builtup_area` values. Relative mode divides by `total_builtup_area`; null hazard values and null/zero denominators stay null. It does not perform a wind-to-class geospatial calculation. |
| Does Singapore's level zero exist before chart rendering? | Public country-statistics JSON | Yes. The API already returns level 0 for all reported built-up area at the three baseline return periods. This is a server-side statistic, not evidence of the underlying pixel rule. |
| Are class labels published? | Public hazard_metadata endpoint | Yes, seven labels and descriptions shown below. It exposes no machine-readable continuous bounds, inclusivity, rounding, NoData or interpolation rules. |
| Is a cyclone raster exposed by inspected official data listings? | Public layer menu, official STAC catalogue at commit 8873a3bba4b07a0772502e0fe9e44251fdbe6430, WSF GeoZarr documentation and DOI record | The WSF asset documents wsf_tracker. The inspected menu lists Tracker only. These listings do not provide the cyclone processing raster or code. This bounded search is not proof that none exists elsewhere. |

## Published display categories

These descriptions are preserved from the API, not interpreted as continuous numeric intervals.

| Code | Label | API description |
| --- | --- | --- |
| 0 | Very Low | <18 m/s |
| 1 | Low | 18-28 m/s |
| 2 | Moderate | 29-37 m/s (Cat-1) |
| 3 | High | 38-43 m/s (Cat-2) |
| 4 | Very High | 44-51 m/s (Cat-3) |
| 5 | Severe | 52-61 m/s (Cat-4) |
| 6 | Extreme | >62 m/s (Cat-5) |

For example, the labels alone do not determine how 28.5 m/s or exactly 62 m/s is assigned. The baseline scenario is labelled 2020; the API also lists `rpc85-2050`. No future-scenario inference is used here.

## Processing not established

The inspected evidence does not identify the exact wind-input DOI/version/object; whether WSF computes wind fields from tracks or uses a derived raster; numeric class breaks and inclusivity; any rounding or averaging-period conversion; the treatment of outside-domain, missing and below-event-floor cells; grid reprojection/resampling; or how pixels are intersected with settlement and administrative units.

The original Western Pacific fixed-return-period comparator starts at a 4.95 N pixel edge. Its global derivative declares zero as NoData. Those facts apply to that comparator and do not establish WSF's preprocessing. In particular, neither an outside-domain-to-zero rule nor a NoData-to-VeryLow rule has been confirmed. The website's generic STORM citation neither confirms nor rules out use of the fixed-return-period files.

A country aggregate cannot recover any of these operations or provide a spatial hazard label for every Overture feature. No country, HEALPix or other aggregate has been substituted for a hazard raster.

## Search scope and evidence retention

Inspected: current official website and API documentation; deployed chart transform; cyclone metadata and country data; actual linked 4TU product metadata; the separate comparator metadata and rasters; official MindEarth open-data STAC and the four public organisation repositories; WSF's published GeoZarr documentation/DOI; and the 2025 ESA WSF Tracker presentation. The latter describes settlement processing and platform plans, and did not supply a cyclone processing specification. GitHub's indexed search for the distinctive hazard field returned no matching public source file. These are bounded retrieval results, not a claim that every possible source has been exhausted.

Downloaded source snapshots and the presentation are retained locally under ignored `data/investigation/`. The evidence ledger records URLs and hashes. Technical questions have been prepared for the publicly named scientific and data-access contacts; no external inquiry has been sent. The user subsequently selected **public-source research only**. The draft remains unsent; there is no pending permission request to contact the maintainers.

## Public storage continuation and alternative sources

The deployed client bundle exposes `https://wsf-platform.s3.eu-central-1.amazonaws.com/`. Its anonymous public listings supplied a new bounded search route. Current `data/layers/` lists the two WSF Tracker GeoZarr stores. The current `data/db/public/v8/layers.parquet` table contains one Tracker layer. Eight listed historical versions (`v1` through `v7`, including `v7.1`) contain only Tracker and, in early versions, Population. None of those nine layer tables records a cyclone raster. This does not establish absence from other storage or private processing.

The public `v8/stats_meta.parquet` identifies six cyclone scenario/return-period combinations: baseline 2020 and `rpc85-2050`, each at RP10/100/1000. All six cite the STORM **generation paper**, `s41597-020-0381-2.pdf`; no exact wind-input object, mask rule or class algorithm is recorded. The current Singapore API observations are uniform level 0 in both scenarios. Latest dated class area equals total built-up area, 200.32052759391757 km². These are WSF country observations only.

The public administrative cyclone statistics at `data/db/stats/20260101/v10/hazard_stats/admin/cyclone/` contain a 457,992-row Parquet table with already aggregated fields `hazard_builtup_area_0` through `_6`. A bounded 65,536-byte footer read found scenario, period and administrative identifiers, but no raw wind field, source raster, class thresholds or input provenance. The accompanying Hadoop `_SUCCESS` manifest records an output path under `data/global/20260101/v10_compress/...`; it does not disclose the input wind data or preprocessing code. No aggregate is substituted for a raster.

An additional World Bank STORM-derived candidate explicitly lists Singapore in its catalogue. Its actual downloaded RP100/1000/10000 grids contain **unmasked stored zeros** there, with no NoData declaration. This differs from the earlier Zenodo derivative's masked zeros. Neither the metadata nor this difference establishes what WSF uses or whether the World Bank zeros represent below-threshold values or domain padding. No building hazard or zero-risk result is generated from them.

The user's HDX link supplies a separate **GAR15/CAPRA** hazard source. Downloaded RP100 and RP1000 resources contain nonzero Singapore coordinate samples. Actual files are Surfer grids at about 30 km spacing, without embedded CRS/unit tags; source-family documentation uses km/h gusts. The user's Climate Data Factory link identifies an assembly of the same STORM v4 inputs as the existing comparator; no Singapore provider file has been examined. These findings support further source selection, not identification of WSF's raster. See [source comparison](CYCLONE_DATA_OPTIONS.md).

The continuation has 46 hash-verified local input records in [public_source_inputs.json](public_source_inputs.json), reproducible offline with `scripts/summarize_public_audit.py`. Its output is [public_source_audit.json](../results/public_source_audit.json). No new Overture overlay is performed.

## What would support a Singapore update

Obtain either the actual WSF classified cyclone raster with documented class/mask semantics, or the exact wind input and reproducible classification/preprocessing specification. Check it at representative valid, masked, outside-domain and class-boundary cells before spatially joining it to Overture. Retain country totals as a separate comparison. Until then, building class counts and shares remain uncomputed.

Sources: [WSF homepage](https://worldsettlementfootprint.com/), [linked STORM tracks record](https://data.4tu.nl/datasets/01b2ebc7-7903-42ef-b46b-f43b9175dbf4/4), [linked record API](https://data.4tu.nl/v2/articles/01b2ebc7-7903-42ef-b46b-f43b9175dbf4/versions/4), [cyclone metadata](https://worldsettlementfootprint.com/api/statistics/hazard_metadata?category=cyclone), [Singapore statistics](https://worldsettlementfootprint.com/api/statistics/adm0?ids=SGP&category=Cyclone), [API documentation](https://worldsettlementfootprint.com/api-access), [official STAC snapshot](https://github.com/mindearth/opendata/tree/8873a3bba4b07a0772502e0fe9e44251fdbe6430), [WSF download and contacts](https://worldsettlementfootprint.com/raster-download).
