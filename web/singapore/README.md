# Singapore Tropical Cyclone Atlas

Local, private map of the **completed Singapore GAR15 × Overture pilot**. The
layout follows the existing local Building Landslide Atlas: full-screen map,
layer controls, source inspector, neighbourhood shortcuts and presentation mode.

```sh
.venv/bin/python scripts/serve_singapore_map.py --port 8791
```

Open <http://127.0.0.1:8791/>. Keep the terminal process running while using the
map. Ctrl+C stops the viewer. The service binds only to loopback and serves an
explicit asset/API allowlist, not the repository directory. It creates no AWS
resources. No hosting or BIT shared publication is configured.

Input files are the existing ignored frozen inputs in `data/raw/` and audited
outputs in `results/gar15/`. On another checkout call
`acquire(inventory_only=True)` from `scripts/acquire_inputs.py`, acquire GAR15
with `scripts/acquire_gar15.py`, and retain the checked-in audited pilot results.
The inventory acquisition verifies logical identity even if a fresh Parquet
encoding differs. The viewer does not run a new indicator calculation.

Before serving, startup verifies:

- Saved assignment SHA-256 against the pilot provenance.
- Frozen boundary/STAC hashes, complete partition roster, Overture logical
  digest, all 232,804 selected IDs and exact representative coordinates.
- Five original GAR15 member hashes, aligned transforms, and **all 1,164,020
  saved gust assignments and screening classes** against original native cells.

`--verify-only` performs these checks and exits. `/api/health` exposes compact
verification results, with no credentials or private system configuration.

All selected original building representatives are loaded without sampling.
Full original footprints are requested only at zoom 13 or above. A window with
more than 25,000 footprints displays a zoom-in message and no partial sample.
Geometry loaded for display is unsimplified original Overture geometry; pilot
area fields remain the original boundary-clipped areas. The browser renderer
does not change saved analysis geometry or wind values.

Wind stays at native ~30 km support. Neighbouring complete wind cells are shown
as context even when they contain no selected Singapore buildings. Country
hazard classes are never read. NoData/nonfinite/negative/outside values remain
unknown; valid zero is distinct. The selected pilot has no unknown points.
There is no building vulnerability, loss or damage probability model.

The fixed colour scale (0–80+ km/h) supports comparison across all five return
periods. The 80 km/h screen is a separate binary display mode, not WSF classes
or a Saffir–Simpson classification. The map includes source/method notes,
selected-record JSON export, audited full Parquet download and PNG export.
Hash URLs retain view, return period, colour mode and layer switches.

MapLibre GL JS **5.6.1** is vendored from the official npm package (unpkg
distribution); its BSD and bundled notices are in `vendor/LICENSE.txt`.
The optional online street basemap uses [OpenFreeMap](https://openfreemap.org/quick_start/),
OpenMapTiles and OpenStreetMap with attribution. Contextual basemap building
layers are suppressed to avoid mixing them with the selected original Overture
stock. Wind, study boundary, points and footprints are served locally; no data
is uploaded to the basemap service. Its network requests contain ordinary tile
coordinates.

Source terms and scientific limitations follow
[`GAR15_METHOD_VERIFICATION.md`](../../review/GAR15_METHOD_VERIFICATION.md) and
the [audited pilot report](../../results/gar15/SINGAPORE_PILOT.md). This remains
a private noncommercial research artifact pending review.
