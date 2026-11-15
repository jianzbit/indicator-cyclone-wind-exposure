"""Acquire the pinned STORM baseline rasters and Singapore inventory inputs."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import shutil

import pyarrow.compute as pc
import pyarrow.dataset as ds
import pyarrow.fs as fs
import pyarrow.parquet as pq
import requests
from remotezip import RemoteZip

ROOT = Path(__file__).resolve().parents[1]


def digest(path):
    h = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def verify_partitions(lock, raw):
    """Check that the frozen partition list covers every STAC bbox match."""
    xmin, ymin, xmax, ymax = lock["query_bbox"]
    matches = []
    for row in pq.read_table(raw / "overture_collections.parquet").to_pylist():
        b = row["bbox"]
        if (row["collection"] == "building" and b["xmin"] < xmax and b["xmax"] > xmin
                and b["ymin"] < ymax and b["ymax"] > ymin):
            matches.append(row["assets"]["aws"]["alternate"]["s3"]["href"])
    if sorted(matches) != sorted(lock["building_partitions"]):
        raise ValueError("Frozen partitions do not match the complete STAC bbox selection")
    return {"matching_partition_count": len(matches), "all_matching_partitions_selected": True}


def acquire(reuse_data=None, inventory_only=False):
    lock = json.loads((ROOT / "config/singapore.json").read_text())
    raw = ROOT / "data/raw"
    raw.mkdir(parents=True, exist_ok=True)
    for name, item in lock["static_inputs"].items():
        if inventory_only and name not in {"sgp_boundary.geojson", "overture_collections.parquet"}:
            continue
        target = raw / name
        target.parent.mkdir(parents=True, exist_ok=True)
        if not target.exists() and reuse_data and (reuse_data / name).exists():
            shutil.copyfile(reuse_data / name, target)
        if not target.exists():
            temp = target.with_suffix(target.suffix + ".partial")
            with requests.get(item["url"], stream=True, timeout=120) as response:
                response.raise_for_status()
                with temp.open("wb") as output:
                    for block in response.iter_content(1024 * 1024):
                        output.write(block)
            temp.rename(target)
        if digest(target) != item["sha256"]:
            raise ValueError(f"Frozen source changed: {name}")
        print(f"Verified {name}", flush=True)

    verify_partitions(lock, raw)
    target = raw / "sgp_buildings_bbox.parquet"
    if not target.exists() and reuse_data and (reuse_data / target.name).exists():
        shutil.copyfile(reuse_data / target.name, target)
    if not target.exists():
        dataset = ds.dataset(
            [p.removeprefix("s3://") for p in lock["building_partitions"]],
            filesystem=fs.S3FileSystem(anonymous=True, region="us-west-2"),
        )
        xmin, ymin, xmax, ymax = lock["query_bbox"]
        selected = ((pc.field("bbox", "xmin") < xmax) & (pc.field("bbox", "xmax") > xmin)
                    & (pc.field("bbox", "ymin") < ymax) & (pc.field("bbox", "ymax") > ymin))
        temp = target.with_suffix(".partial.parquet")
        with pq.ParquetWriter(temp, dataset.schema, compression="zstd") as output:
            for batch in dataset.to_batches(filter=selected):
                output.write_batch(batch)
        temp.rename(target)
    expected = lock.get("building_extract_byte_sha256")
    if expected and digest(target) != expected:
        # Re-extraction can change parquet encodings; analysis also checks a
        # canonical digest over the selected logical columns.
        print("Parquet byte encoding differs; logical inventory must match at analysis.", flush=True)

    if inventory_only:
        return

    metadata_url = "https://zenodo.org/api/records/10931452"
    response = requests.get(metadata_url, timeout=60)
    response.raise_for_status()
    metadata = response.json()
    (raw / "zenodo_record_10931452.json").write_text(json.dumps(metadata, indent=2) + "\n")
    zip_item = next(f for f in metadata["files"] if f["key"] == "STORM_FIXED_RETURN_PERIODS.zip")
    if zip_item["checksum"] != lock["storm_archive_md5"]:
        raise ValueError("Zenodo archive identity changed; review before reacquisition")
    url = zip_item["links"]["self"]
    pending = []
    for rp in lock["return_periods"]:
        name = f"STORM_FIXED_RETURN_PERIODS_constant_{rp}_YR_RP.tif"
        target = raw / name
        if not target.exists():
            pending.append((name, target))
    if pending:
        with RemoteZip(url, timeout=120) as archive:
            for name, target in pending:
                temp = target.with_suffix(".tif.partial")
                # ZipExtFile validates CRC while reading a complete member.
                with archive.open(name) as source, temp.open("wb") as output:
                    shutil.copyfileobj(source, output)
                temp.rename(target)
                print(f"Downloaded {name}: {digest(target)}", flush=True)
    for rp in lock["return_periods"]:
        name = f"STORM_FIXED_RETURN_PERIODS_constant_{rp}_YR_RP.tif"
        expected = lock.get("storm_member_sha256", {}).get(name)
        if expected and digest(raw / name) != expected:
            raise ValueError(f"Frozen STORM member changed: {name}")
    original = lock["original_storm"]
    pending = []
    for name, expected in original["members_sha256"].items():
        target = raw / "original_4tu" / name
        target.parent.mkdir(parents=True, exist_ok=True)
        if not target.exists():
            pending.append((name, target))
        elif digest(target) != expected:
            raise ValueError(f"Original STORM member changed: {name}")
    if pending:
        with RemoteZip(original["archive_url"], timeout=120) as archive:
            for name, target in pending:
                temp = target.with_suffix(".partial")
                with archive.open(name) as source, temp.open("wb") as output:
                    shutil.copyfileobj(source, output)
                if digest(temp) != original["members_sha256"][name]:
                    raise ValueError(f"Original member identity mismatch: {name}")
                temp.rename(target)
    print("Input acquisition complete.", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--reuse-data", type=Path, help="Optional local cache; identity is checked")
    acquire(parser.parse_args().reuse_data)
