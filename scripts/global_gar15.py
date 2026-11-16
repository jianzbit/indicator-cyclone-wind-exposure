"""Bounded-memory GAR15 sampling and full-footprint overlay, without admin classes."""
from collections import Counter
import json
from pathlib import Path

import numpy as np
import pyarrow as pa
from pyproj import Transformer
import shapely

from acquire_inputs import digest
from gar15 import NODATA, decode_surfer


class Cube:
    def __init__(self, config_path, hazard_dir):
        self.config = json.loads(Path(config_path).read_text())
        if not self.config.get("source_datum_confirmed"):
            raise ValueError("Original CRS must be verified")
        self.periods, arrays = [], []
        for item in self.config["resources"]:
            path = Path(hazard_dir) / item["member"]
            if digest(path) != item["member_sha256"]:
                raise ValueError("Frozen hazard member hash mismatch")
            a, transform, header = decode_surfer(path)
            if arrays and transform != self.transform:
                raise ValueError("Return-period grids are not aligned")
            self.transform = transform
            self.periods.append(item["return_period"])
            arrays.append(a)
        self.values = np.stack(arrays)
        self.height, self.width = self.values.shape[1:]
        self.dx, self.dy = transform.a, -transform.e
        self.left, self.top = transform.c, transform.f
        self.project = Transformer.from_crs(4326, 6933, always_xy=True).transform

    def indices(self, x, y):
        rows, cols = np.full(len(x), -1, dtype=np.int32), np.full(len(x), -1, dtype=np.int32)
        finite = np.isfinite(x) & np.isfinite(y)
        rows[finite] = np.floor((self.top-y[finite])/self.dy).astype(np.int32)
        cols[finite] = np.floor((x[finite]-self.left)/self.dx).astype(np.int32)
        inside = finite & (rows >= 0) & (rows < self.height) & (cols >= 0) & (cols < self.width)
        return rows, cols, inside

    def sample(self, x, y, geometry_ok):
        rows, cols, inside = self.indices(x, y)
        values = np.full((len(self.periods), len(x)), np.nan)
        status = np.full(values.shape, "invalid_geometry", dtype=object)
        status[:, geometry_ok] = "outside_raster"
        ii = np.flatnonzero(inside & geometry_ok)
        values[:, ii] = self.values[:, rows[ii], cols[ii]]
        v = values[:, ii]
        status[:, ii] = np.where(~np.isfinite(v), "nonfinite", np.where(
            v >= NODATA, "source_nodata", np.where(v < 0, "negative_wind", "valid")))
        rows[~inside], cols[~inside] = -1, -1
        return values, status, rows, cols


def footprint_overlap(cube, geometries, geometry_ok, max_cells=64):
    """Vectorize ordinary cells; explicitly split positive-area boundary crossings.

    Unsupported/invalid geometries remain unknown, with separate flags. Global
    footprints are un-clipped; the Singapore parity test supplies clipped polygons.
    """
    n, nr = len(geometries), len(cube.periods)
    area = np.full(n, np.nan)
    valid_area, exposed_area = np.zeros((nr, n)), np.zeros((nr, n))
    state = np.full(n, "invalid_geometry", dtype=object)
    ii = np.flatnonzero(geometry_ok)
    if len(ii):
        area[ii] = shapely.area(shapely.transform(geometries[ii], cube.project, interleaved=False))
        state[ii] = "computed"
    bounds = shapely.bounds(geometries)
    safe = geometry_ok & np.isfinite(bounds).all(axis=1) & np.isfinite(area)
    c0, c1, r0, r1 = [np.zeros(n, dtype=np.int32) for _ in range(4)]
    c0[safe] = np.floor((bounds[safe, 0]-cube.left)/cube.dx).astype(np.int32)
    c1[safe] = np.ceil((bounds[safe, 2]-cube.left)/cube.dx).astype(np.int32)-1
    r0[safe] = np.floor((cube.top-bounds[safe, 3])/cube.dy).astype(np.int32)
    r1[safe] = np.ceil((cube.top-bounds[safe, 1])/cube.dy).astype(np.int32)-1
    pairs = (c1.astype(np.int64)-c0+1)*(r1.astype(np.int64)-r0+1)
    too_large = safe & (pairs > max_cells)
    state[too_large] = "too_many_native_cells"
    supported = safe & ~too_large
    single = supported & (c0 == c1) & (r0 == r1)
    single_inside = single & (c0 >= 0) & (c0 < cube.width) & (r0 >= 0) & (r0 < cube.height)
    jj = np.flatnonzero(single_inside)
    if len(jj):
        v = cube.values[:, r0[jj], c0[jj]]
        good = np.isfinite(v) & (v >= 0) & (v < NODATA)
        valid_area[:, jj] = np.where(good, area[jj], 0)
        exposed_area[:, jj] = np.where(good & (v >= cube.config["threshold_kmh"]), area[jj], 0)
    # Crossings are rare relative to small buildings on a ~30km grid. Candidate
    # pairs are bounded by max_cells; intersections and projection are vectorized.
    pi, rr, cc = [], [], []
    for i in np.flatnonzero(supported & ~single):
        for row in range(max(0, int(r0[i])), min(cube.height-1, int(r1[i]))+1):
            for col in range(max(0, int(c0[i])), min(cube.width-1, int(c1[i]))+1):
                pi.append(i); rr.append(row); cc.append(col)
    if pi:
        pi, rr, cc = np.asarray(pi), np.asarray(rr), np.asarray(cc)
        left, top = cube.left+cc*cube.dx, cube.top-rr*cube.dy
        cells = shapely.box(left, top-cube.dy, left+cube.dx, top)
        overlap = shapely.intersection(geometries[pi], cells)
        weights = shapely.area(shapely.transform(overlap, cube.project, interleaved=False))
        v = cube.values[:, rr, cc]
        good = np.isfinite(v) & (v >= 0) & (v < NODATA) & (weights > 0)
        for k in range(nr):
            np.add.at(valid_area[k], pi[good[k]], weights[good[k]])
            hit = good[k] & (v[k] >= cube.config["threshold_kmh"])
            np.add.at(exposed_area[k], pi[hit], weights[hit])
    unknown_area = np.maximum(0, area[None, :]-valid_area)
    return area, valid_area, exposed_area, unknown_area, state


def process_batch(table, cube, with_footprints=True):
    """Retain every input row; bad geometry/coverage never becomes a low class."""
    if table["id"].null_count:
        raise ValueError("Null source identity")
    geometry = shapely.from_wkb(table["geometry"].combine_chunks().to_numpy(zero_copy_only=False), on_invalid="ignore")
    bounds = shapely.bounds(geometry)
    ok = (shapely.is_valid(geometry) & ~shapely.is_empty(geometry)
          & np.isin(shapely.get_type_id(geometry), [3, 6]) & np.isfinite(bounds).all(axis=1)
          & ((bounds[:, 2]-bounds[:, 0]) <= 180)
          & (bounds[:,0]>=-180) & (bounds[:,2]<=180) & (bounds[:,1]>=-90) & (bounds[:,3]<=90))
    points = np.empty(len(geometry), dtype=object); points[:] = None
    points[ok] = shapely.point_on_surface(geometry[ok])
    x, y = shapely.get_x(points), shapely.get_y(points)
    values, status, rows, cols = cube.sample(x, y, ok)
    columns = {"id": table["id"], "longitude": pa.array(x, mask=~ok),
               "latitude": pa.array(y, mask=~ok), "source_row": rows, "source_col": cols,
               "geometry_status": np.where(ok, "valid", "invalid_or_antimeridian_geometry").tolist()}
    if with_footprints:
        area, va, ea, ua, footprint_state = footprint_overlap(cube, geometry, ok, cube.config.get('max_cells_per_footprint',64))
        columns["footprint_m2"] = pa.array(area, mask=~np.isfinite(area))
        columns["footprint_status"] = footprint_state.tolist()
    summary = {"source_features": len(geometry), "invalid_geometry_features": int((~ok).sum()),
               "return_periods": {}}
    if with_footprints:
        summary['quantified_footprint_m2']=float(np.nansum(area))
        summary['unquantified_footprint_features']=int(np.count_nonzero(~np.isfinite(area)))
    for k, rp in enumerate(cube.periods):
        good = status[k] == "valid"
        hit = good & (values[k] >= cube.config["threshold_kmh"])
        classification = np.full(len(geometry), "unknown", dtype=object)
        classification[good] = "below_threshold"; classification[hit] = "at_or_above_threshold"
        columns[f"rp{rp}_gust_kmh"] = pa.array(values[k], mask=~good)
        columns[f"rp{rp}_gust_ms"] = pa.array(values[k]/3.6, mask=~good)
        columns[f"rp{rp}_status"] = status[k].tolist()
        columns[f"rp{rp}_screening_class"] = classification.tolist()
        s = {"valid_features": int(good.sum()), "unknown_features": int((~good).sum()),
             "unknown_reasons": dict(Counter(status[k, ~good])), "at_or_above_threshold_features": int(hit.sum()),
             "gust_sum_kmh": float(values[k, good].sum()),
             "valid_zero_features": int(np.count_nonzero(good & (values[k] == 0))),
             "gust_min_kmh": float(values[k, good].min()) if good.any() else None,
             "gust_max_kmh": float(values[k, good].max()) if good.any() else None}
        if with_footprints:
            for name, a in [("valid_footprint_m2", va[k]), ("exposed_footprint_m2", ea[k]), ("unknown_footprint_m2", ua[k])]:
                columns[f"rp{rp}_{name}"] = pa.array(a, mask=~np.isfinite(a))
                s[name] = float(np.nansum(a))
            s["unquantified_footprint_features"] = int(np.count_nonzero(~np.isfinite(area)))
            s["unsupported_footprint_features"] = int(np.count_nonzero(footprint_state == "too_many_native_cells"))
        summary["return_periods"][str(rp)] = s
    return pa.table(columns), summary
