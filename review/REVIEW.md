# Singapore pilot review

Status: private staging, prospective indicator needs_review. No merge to BIT is authorized by this package.

The user supplied a WSF screenshot showing Singapore in Very Low after the initial source-wind run. Direct checks confirmed the screenshot: WSF reports class zero for all built-up area at RP10, RP100 and RP1000. Original STORM files start north of Singapore, and the global derivative masks the area as NoData. The initial wind-only result was incomplete as an explanation of the platform; both evidence bases now appear in the outputs.

## Decisions needed for adoption

1. Obtain or document WSF's treatment outside STORM's native basin extent. The current API confirms classification totals, not its raster preprocessing.
2. Decide whether applying a uniform WSF built-up-area class to the different Overture building inventory is appropriate. The implemented transfer is conditional and inferred.
3. Confirm whether the indicator should report the WSF-consistent ordinal class, only numeric in-domain winds, or both with distinct evidence status.
4. Review the 2016 country boundary and completeness of the mapped Overture denominator.
5. Confirm any production threshold definitions and source/data redistribution terms before release. WSF's class labels and STORM paper thresholds have different rounding.

The pilot's tests concern computation and accounting. No independent wind accuracy, building completeness, population, loss or global-validity claim follows from passing them.

## Forge code-provenance scope

The new personal repository is outside Forge's tracked repository registry. An attempted exact-tree consultation returned `Repository is not in Forge's tracked repository registry` before a consultation or challenge was issued. The prospective lead, work session, source evidence and result artifact are linked in Forge; code approval is not asserted. This personal staging commit has no Forge-Challenge. Any later integration into a tracked BIT repository requires an applicable exact-tree consultation and provenance registration at that time.
