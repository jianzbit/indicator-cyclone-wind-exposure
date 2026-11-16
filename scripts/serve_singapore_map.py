"""Loopback-only viewer for the frozen, independently audited Singapore pilot.

Serves original selected Overture polygons on demand, never another building
release or administrative hazard labels. No cloud calls or data recomputation.
"""
from __future__ import annotations

import argparse
from collections import Counter
import gzip
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

import numpy as np
import pyarrow.parquet as pq
import shapely
from shapely.geometry import box, mapping

from acquire_inputs import ROOT, digest
from gar15 import NODATA, decode_surfer, screen_gust
from run_gar15_singapore import select_inventory

WEB = ROOT / "web/singapore"
PERIODS = [50, 100, 250, 500, 1000]
FOOTPRINT_LIMIT = 25000


def json_bytes(value):
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"), allow_nan=False).encode()


def parse_bbox(value):
    try:
        bounds = [float(v) for v in value.split(",")]
    except (ValueError, AttributeError):
        raise ValueError("bbox must contain four numeric coordinates") from None
    if (len(bounds) != 4 or not np.isfinite(bounds).all()
            or not (-180 <= bounds[0] < bounds[2] <= 180)
            or not (-90 <= bounds[1] < bounds[3] <= 90)):
        raise ValueError("bbox must be west,south,east,north in WGS84")
    return bounds


def native_value(value):
    return float(value) if np.isfinite(value) and 0 <= value < NODATA else None


class MapData:
    def __init__(self):
        out = ROOT / "results/gar15"
        self.config = json.loads((ROOT / "config/singapore_gar15.json").read_text())
        self.summary = json.loads((out / "summary.json").read_text())
        provenance = json.loads((out / "run_provenance.json").read_text())
        assignment_sha = digest(out / "singapore_building_exposure.parquet")
        if assignment_sha != provenance["assignment_sha256"]:
            raise ValueError("Saved assignment differs from audited artifact")
        self.table = pq.read_table(out / "singapore_building_exposure.parquet")
        lock = json.loads((ROOT / self.config["inventory_lock"]).read_text())
        frame, geometries, points, boundary, _, _, _ = select_inventory(ROOT, lock)
        if self.table["id"].to_pylist() != frame["id"].to_pylist():
            raise ValueError("Saved result and frozen original polygon identities differ")
        xy = shapely.get_coordinates(points)
        if not np.array_equal(xy, np.column_stack([
                self.table[c].to_numpy() for c in ["longitude", "latitude"]])):
            raise ValueError("Saved point coordinates differ from original polygon representatives")
        self.frame, self.geometries = frame, geometries
        self.tree = shapely.STRtree(geometries)
        self.rows = self.table["rp1000_source_row"].to_numpy()
        self.cols = self.table["rp1000_source_col"].to_numpy()
        self.cell_ids = [f"r{r}c{c}" for r, c in zip(self.rows, self.cols)]
        counts = Counter(self.cell_ids)
        arrays = {}
        transform = None
        for item in self.config["resources"]:
            path = ROOT / "data/raw/gar15" / item["member"]
            if digest(path) != item["member_sha256"]:
                raise ValueError("Original GAR15 bytes differ from frozen source")
            values, current_transform, _ = decode_surfer(path)
            if transform is not None and transform != current_transform:
                raise ValueError("Return-period grids are not aligned")
            transform = current_transform
            rp = item["return_period"]
            arrays[rp] = values
            direct = np.array([native_value(v) for v in values[self.rows, self.cols]], dtype=float)
            saved = self.table[f"rp{rp}_gust_kmh"].to_numpy()
            status = self.table[f"rp{rp}_status"].to_numpy()
            if not (np.array_equal(self.rows, self.table[f"rp{rp}_source_row"].to_numpy())
                    and np.array_equal(self.cols, self.table[f"rp{rp}_source_col"].to_numpy())
                    and np.allclose(saved, direct, rtol=0, atol=0, equal_nan=True)
                    and np.array_equal(screen_gust(saved, status, 80),
                                       self.table[f"rp{rp}_screening_class"].to_numpy())):
                raise ValueError(f"RP{rp} display join disagrees with native source or saved screening")
        # Display a complete native-cell window, including surrounding cells with
        # no selected building points. Never infer missing hazard from no buildings.
        west, south, east, north = boundary.bounds
        c0, r1 = ~transform * (west, south)
        c1, r0 = ~transform * (east, north)
        cells = []
        for r in range(max(0, int(np.floor(r0))-1), min(values.shape[0], int(np.ceil(r1))+1)):
            for c in range(max(0, int(np.floor(c0))-1), min(values.shape[1], int(np.ceil(c1))+1)):
                cell = f"r{r}c{c}"
                x0, y0 = transform * (c, r)
                x1, y1 = transform * (c+1, r+1)
                props = {"cell": cell, "row": r, "col": c,
                         "buildings": counts.get(cell, 0)}
                props.update({f"v{rp}": native_value(a[r, c]) for rp, a in arrays.items()})
                cells.append({"type": "Feature", "id": len(cells), "properties": props,
                              "geometry": mapping(box(x0, y1, x1, y0))})
        self.context = {
            "summary": self.summary, "periods": PERIODS,
            "bounds": list(boundary.bounds), "threshold_kmh": 80,
            "cells": {"type": "FeatureCollection", "features": cells},
            "boundary": {"type": "FeatureCollection", "features": [{
                "type": "Feature", "properties": {}, "geometry": mapping(boundary)}]},
            "verification": {"assignment_sha256": assignment_sha,
                "all_point_coordinates_match_original_geometry": True,
                "all_5_native_gust_and_screening_joins_match": True,
                "selected_original_footprints": len(geometries),
                "no_sampling": True, "country_class_transfer": False},
            "footprint_limit": FOOTPRINT_LIMIT,
            "hazard_bounds": list(shapely.total_bounds([
                shapely.geometry.shape(f["geometry"]) for f in cells]))}
        features = [{"type": "Feature", "id": i, "geometry": {
            "type": "Point", "coordinates": xy[i].tolist()},
            "properties": {"i": i, "cell": self.cell_ids[i]}} for i in range(len(xy))]
        self.points_gzip = gzip.compress(json_bytes({"type": "FeatureCollection", "features": features}), compresslevel=4)
        self.validation = {**self.context["verification"], "point_features": len(features),
                           "native_display_cells": len(cells),
                           "native_cells_with_building_points": len(counts),
                           "points_transfer_gzip_bytes": len(self.points_gzip)}

    def footprints(self, bounds):
        indices = np.sort(self.tree.query(box(*bounds), predicate="intersects"))
        limited = len(indices) > FOOTPRINT_LIMIT
        features = [] if limited else [{"type": "Feature", "id": int(i),
            "geometry": mapping(self.geometries[i]),
            "properties": {"i": int(i), "cell": self.cell_ids[i]}} for i in indices]
        return {"type": "FeatureCollection", "features": features,
                "matched": len(indices), "limited": limited,
                "limit": FOOTPRINT_LIMIT, "sampled": False,
                "geometry": "complete frozen original footprints; not boundary-clipped"}

    def building(self, index):
        if index < 0 or index >= self.table.num_rows:
            raise ValueError("Unknown building index")
        record = self.table.slice(index, 1).to_pylist()[0]
        attrs = self.frame.slice(index, 1).select([
            "names", "height", "num_floors", "version", "sources"]).to_pylist()[0]
        return {"index": index, "record": record, "attributes": attrs,
                "geometry": mapping(self.geometries[index]),
                "source": "HDX UNDRR GAR15; original selected Overture 2026-10-21.0 building",
                "qualification": "Modelled 3-second gust exposure at 10m. No damage probability estimated.",
                "assignment_sha256": self.context["verification"]["assignment_sha256"]}


class Handler(BaseHTTPRequestHandler):
    data: MapData

    def send_bytes(self, body, content_type="application/json; charset=utf-8", *, zipped=False, status=200):
        if not zipped and len(body) > 2048 and "gzip" in self.headers.get("Accept-Encoding", ""):
            body, zipped = gzip.compress(body, compresslevel=4), True
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-cache")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Vary", "Accept-Encoding")
        if zipped:
            self.send_header("Content-Encoding", "gzip")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        # No open file server, cloud credentials, repository browser or CORS.
        if self.headers.get("Host", "").split(":")[0] not in {"127.0.0.1", "localhost"}:
            self.send_bytes(json_bytes({"error": "Loopback host required"}), status=403)
            return
        url = urlsplit(self.path)
        try:
            if url.path == "/api/context":
                self.send_bytes(json_bytes(self.data.context))
            elif url.path == "/api/health":
                self.send_bytes(json_bytes({"ready": True, **self.data.validation}))
            elif url.path == "/api/points":
                body = self.data.points_gzip
                zipped = "gzip" in self.headers.get("Accept-Encoding", "")
                self.send_bytes(body if zipped else gzip.decompress(body), zipped=zipped)
            elif url.path == "/api/footprints":
                bounds = parse_bbox(parse_qs(url.query).get("bbox", [""])[0])
                self.send_bytes(json_bytes(self.data.footprints(bounds)))
            elif url.path.startswith("/api/building/"):
                self.send_bytes(json_bytes(self.data.building(int(url.path.rsplit("/", 1)[-1]))))
            elif url.path == "/downloads/singapore_building_exposure.parquet":
                self.send_bytes((ROOT/"results/gar15/singapore_building_exposure.parquet").read_bytes(),
                                "application/vnd.apache.parquet")
            elif url.path == "/downloads/summary.json":
                self.send_bytes(json_bytes(self.data.summary))
            elif url.path in {"/", "/index.html", "/styles.css", "/app.js", "/favicon.svg",
                              "/vendor/maplibre-gl.js", "/vendor/maplibre-gl.css", "/vendor/LICENSE.txt"}:
                path = WEB / ("index.html" if url.path == "/" else url.path.lstrip("/"))
                mime = {".html": "text/html", ".css": "text/css", ".js": "text/javascript",
                        ".svg": "image/svg+xml", ".txt": "text/plain"}[path.suffix]
                self.send_bytes(path.read_bytes(), mime + "; charset=utf-8")
            else:
                self.send_bytes(json_bytes({"error": "Not found"}), status=404)
        except (ValueError, KeyError) as error:
            self.send_bytes(json_bytes({"error": str(error)}), status=400)
        except (BrokenPipeError, ConnectionResetError):
            pass


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=8791)
    parser.add_argument("--verify-only", action="store_true")
    args = parser.parse_args()
    print("Verifying frozen Singapore geometry, result hashes and all native grid joins…", flush=True)
    data = MapData()
    print(json.dumps(data.validation, indent=2), flush=True)
    if args.verify_only:
        return
    Handler.data = data
    server = ThreadingHTTPServer(("127.0.0.1", args.port), Handler)
    print(f"Singapore Tropical Cyclone Atlas: http://127.0.0.1:{args.port}/", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
