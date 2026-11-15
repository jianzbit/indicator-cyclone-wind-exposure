"""Acquire only frozen GAR15 files and shared Overture/boundary inputs."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import zipfile

import requests

from acquire_inputs import ROOT, acquire, digest


def acquire_gar15(inventory=True):
    lock = json.loads((ROOT / "config/singapore_gar15.json").read_text())
    raw = ROOT / "data/raw/gar15"
    raw.mkdir(parents=True, exist_ok=True)
    for item in lock["resources"]:
        path = raw / f"gar15_rp{item['return_period']}.zip"
        if not path.exists():
            with requests.get(item["url"], timeout=60) as response:
                response.raise_for_status()
                path.write_bytes(response.content)
        if digest(path) != item["zip_sha256"]:
            raise ValueError(f"Frozen GAR15 archive changed: {path.name}")
        with zipfile.ZipFile(path) as archive:
            if archive.namelist() != [item["member"]]:
                raise ValueError("Unexpected GAR15 archive members")
            target = raw / item["member"]
            target.write_bytes(archive.read(item["member"]))
        if digest(target) != item["member_sha256"]:
            raise ValueError("Frozen GAR15 member changed")
        print(f"Verified GAR15 RP{item['return_period']}", flush=True)
    if inventory:
        acquire(inventory_only=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--hazard-only", action="store_true")
    args = parser.parse_args()
    acquire_gar15(inventory=not args.hazard_only)
