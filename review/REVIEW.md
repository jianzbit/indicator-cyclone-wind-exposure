# Singapore pilot review

Status: needs_review; WSF geospatial processing and exact wind-product identity remain unconfirmed. No BIT merge is authorized by this package.

The previous country-class transfer is withdrawn. It is prohibited to use Singapore's uniform WSF built-up-area statistic as a label for all Overture buildings. Current comparison output contains no building hazard classes or class shares. Historic local scenario assignments are archived outside active outputs, and the prior Git commit preserves the history.

The [source audit](WSF_PROCESSING_AUDIT.md) distinguishes verified backend statistics and display labels from unverified raster preprocessing. The website cites the tracks product 10.4121/12706085.v4; the numeric comparator uses the separate wind product 10.4121/12705164.v4. Their equivalence as WSF input is not established.

Before updating building exposure, obtain an actual classified hazard raster with mask semantics, or the exact wind source and reproducible processing rules. Confirm missing/outside-domain treatment, continuous class thresholds, wind averaging period, spatial resampling and overlay. A [technical inquiry](WSF_MAINTAINER_INQUIRY.txt) to the publicly named maintainers is ready but has not been sent.

Seven tests pass, including a regression that provides a uniform country classification and checks that the comparison produces no building assignments. Computational tests do not establish scientific validity. The old numeric-wind diagnostic and its provenance remain unchanged; no new Singapore exposure calculation has been run.

## Forge code-provenance scope

The personal repository is outside Forge's tracked repository registry. The earlier consultation returned `Repository is not in Forge's tracked repository registry`, with no challenge issued. Work and evidence are linked in Forge; code approval is not asserted. Later integration into a tracked BIT repository requires applicable consultation and review.
