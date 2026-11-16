"""GAR15 Surfer-grid decoding and explicit km/h gust screening semantics."""
from __future__ import annotations

from pathlib import Path
import struct

import numpy as np
from rasterio.transform import Affine

NODATA = float(np.float32(1.70141e38))


def decode_surfer(path):
    """Read documented DSBB node coordinates; convert south-first to north-first.

    A Surfer 6 header contains node positions, not the outer pixel edges.
    This parser avoids relying on the optional/retired GDAL GSBG driver.
    """
    data = Path(path).read_bytes()
    if len(data) < 56:
        raise ValueError("Truncated Surfer header")
    magic, nx, ny, xlo, xhi, ylo, yhi, zlo, zhi = struct.unpack("<4shh6d", data[:56])
    if magic != b"DSBB" or nx < 2 or ny < 2:
        raise ValueError("Expected a little-endian Surfer 6 DSBB grid")
    if len(data) != 56 + nx * ny * 4:
        raise ValueError("Surfer dimensions do not match payload length")
    if not np.isfinite([xlo, xhi, ylo, yhi]).all() or xlo >= xhi or ylo >= yhi:
        raise ValueError("Invalid Surfer node extents")
    dx, dy = (xhi - xlo) / (nx - 1), (yhi - ylo) / (ny - 1)
    south_first = np.frombuffer(data, dtype="<f4", offset=56).reshape(ny, nx)
    north_first = south_first[::-1].copy()
    transform = Affine(dx, 0, xlo - dx / 2, 0, -dy, yhi + dy / 2)
    header = {"columns": nx, "rows": ny, "node_xmin": xlo, "node_xmax": xhi,
              "node_ymin": ylo, "node_ymax": yhi, "dx": dx, "dy": dy,
              "header_min": zlo, "header_max": zhi,
              "file_order": "south-to-north rows; west-to-east columns",
              "embedded_crs": None, "embedded_units": None}
    return north_first, transform, header


def independent_node_sample(path, longitude, latitude):
    """Nearest-node sampling from the raw south-first payload, without GDAL."""
    data = Path(path).read_bytes()
    _, nx, ny, xlo, xhi, ylo, yhi, _, _ = struct.unpack("<4shh6d", data[:56])
    dx, dy = (xhi-xlo)/(nx-1), (yhi-ylo)/(ny-1)
    cc = np.floor((np.asarray(longitude)-xlo)/dx + 0.5).astype(int)
    rr = np.floor((yhi + dy/2 - np.asarray(latitude))/dy).astype(int)
    inside = (cc >= 0) & (cc < nx) & (rr >= 0) & (rr < ny)
    values = np.full(len(cc), np.nan)
    raw = np.frombuffer(data, dtype="<f4", offset=56).reshape(ny, nx)
    values[inside] = raw[ny-1-rr[inside], cc[inside]]
    return values, inside


def screen_gust(values_kmh, status, threshold_kmh=80.0):
    """Per-return-period bins; unknown inputs never enter the below-threshold bin."""
    values_kmh, status = np.asarray(values_kmh), np.asarray(status)
    valid = (status == "valid") & np.isfinite(values_kmh) & (values_kmh >= 0)
    classes = np.full(len(values_kmh), "unknown", dtype=object)
    classes[valid & (values_kmh < threshold_kmh)] = "below_threshold"
    classes[valid & (values_kmh >= threshold_kmh)] = "at_or_above_threshold"
    return classes


def gust_summary(values, status, threshold_kmh=80.0):
    classes = screen_gust(values, status, threshold_kmh)
    valid = classes != "unknown"
    n, known = len(classes), int(valid.sum())
    hits = int((classes == "at_or_above_threshold").sum())
    return {
        "mapped_buildings": n, "valid_buildings": known, "unknown_buildings": n-known,
        "unknown_reasons": {str(reason):int(np.count_nonzero((status == reason) & ~valid))
                            for reason in np.unique(np.asarray(status)[~valid])},
        "valid_numeric_zero_buildings": int(np.count_nonzero(valid & (values == 0))),
        "coverage_percent": 100*known/n if n else None,
        "gust_kmh_min": float(values[valid].min()) if known else None,
        "gust_kmh_max": float(values[valid].max()) if known else None,
        "gust_kmh_mean": float(values[valid].mean()) if known else None,
        "gust_ms_min": float(values[valid].min()/3.6) if known else None,
        "gust_ms_max": float(values[valid].max()/3.6) if known else None,
        "threshold_kmh": threshold_kmh, "threshold_ms": threshold_kmh/3.6,
        "below_threshold_buildings": int((classes == "below_threshold").sum()),
        "at_or_above_threshold_buildings": hits,
        "at_or_above_percent_valid": 100*hits/known if known else None,
        "all_mapped_exposure_lower_percent": 100*hits/n if n else None,
        "all_mapped_exposure_upper_percent": 100*(hits+n-known)/n if n else None,
        "classification": "Native km/h gust >= threshold; no sustained-wind conversion.",
    }
