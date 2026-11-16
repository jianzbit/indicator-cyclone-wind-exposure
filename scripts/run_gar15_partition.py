"""Streaming, restartable unit of global work: one immutable Overture object."""
from collections import Counter
import json
from pathlib import Path
import time

import numpy as np
import pyarrow as pa
import pyarrow.parquet as pq

from acquire_inputs import digest
from global_gar15 import Cube, process_batch


def merge_summary(target, value):
    for key in ["source_features", "invalid_geometry_features", "quantified_footprint_m2", "unquantified_footprint_features"]:
        if key in value:target[key] = target.get(key, 0) + value[key]
    for rp, item in value["return_periods"].items():
        dest = target.setdefault("return_periods", {}).setdefault(rp, {})
        for key, val in item.items():
            if key == "unknown_reasons":
                c = Counter(dest.get(key, {})); c.update(val); dest[key] = dict(c)
            elif key in {"gust_min_kmh", "gust_max_kmh"}:
                previous = dest.get(key)
                if val is not None:
                    dest[key] = val if previous is None else (min(previous, val) if key.endswith("min_kmh") else max(previous, val))
                else:
                    dest.setdefault(key, None)
            else:
                dest[key] = dest.get(key, 0) + val


def run_partition(source, output_dir, config_path, hazard_dir, item, max_output_bytes=2*1024**3):
    started = time.monotonic(); source = Path(source); out = Path(output_dir); out.mkdir(parents=True, exist_ok=True)
    config_path = Path(config_path); config = json.loads(config_path.read_text())
    cube = Cube(config_path, hazard_dir)
    file = pq.ParquetFile(source)
    if file.metadata.num_rows != item["rows"] or source.stat().st_size != item["bytes"]:
        raise ValueError("Frozen source dimensions differ")
    if file.metadata.num_row_groups != item["row_groups"]:
        raise ValueError("Frozen row-group count differs")
    output = out/"buildings.parquet"; writer = None; total = {}; seen = set(); cell_counts = Counter(); offset = 0
    coverage = {}
    try:
        for batch in file.iter_batches(batch_size=config["batch_rows"], columns=["id", "geometry"], use_threads=False):
            table = pa.Table.from_batches([batch]); ids = table["id"].to_pylist(); current = set(ids)
            if len(current) != len(ids) or seen.intersection(current):
                raise ValueError("Duplicate building ID within source object; no silent deduplication")
            seen.update(current)
            result, summary = process_batch(table, cube)
            result = result.append_column("input_feature_row", pa.array(np.arange(offset, offset+len(table)), type=pa.int64()))
            if writer is None:
                metadata = dict(result.schema.metadata or {})
                metadata[b"cyclone_provenance"] = json.dumps({"input":item,"config_sha256":digest(config_path),
                    "overture_release":config["overture_release"],"native_grid_resampled":False,
                    "country_class_input":False,"cross_object_unique_ID_audit":"not_independently_verified"}).encode()
                writer = pq.ParquetWriter(output, result.schema.with_metadata(metadata), compression="zstd")
            writer.write_table(result, row_group_size=config["batch_rows"])
            offset += len(table); merge_summary(total, summary)
            rows, cols = result["source_row"].to_numpy(), result["source_col"].to_numpy()
            inside = (rows >= 0) & (cols >= 0)
            labels, counts = np.unique(rows[inside].astype(np.int64)*cube.width+cols[inside], return_counts=True)
            cell_counts.update({int(k):int(v) for k,v in zip(labels, counts)})
            x,y=result['longitude'].to_numpy(),result['latitude'].to_numpy()
            located=np.isfinite(x)&np.isfinite(y)
            geo=(np.minimum(359,np.floor(x[located]+180).astype(int))*180+np.minimum(179,np.floor(y[located]+90).astype(int)))
            bins,inverse,ns=np.unique(geo,return_inverse=True,return_counts=True)
            valid_counts=[np.bincount(inverse,weights=(result[f'rp{rp}_status'].to_numpy()[located]=='valid'),minlength=len(bins)).astype(int)
                          for rp in cube.periods]
            for j,key in enumerate(bins):
                current=coverage.setdefault(str(int(key)),[0]*(1+len(cube.periods)))
                for k,value in enumerate([ns[j]]+[c[j] for c in valid_counts]):current[k]+=int(value)
            if output.stat().st_size > max_output_bytes:
                raise RuntimeError("Partition output-size guard exceeded")
    finally:
        if writer is not None:
            writer.close()
    if offset != item["rows"] or len(seen) != offset:
        raise AssertionError("Source row/identity accounting incomplete")
    if output.stat().st_size > max_output_bytes:
        raise RuntimeError("Partition output-size guard exceeded after finalization")
    total.update({"partition_index":item["index"],"input":item,"source_sha256":digest(source),
                  "config_sha256":digest(config_path),"output_sha256":digest(output),
                  "output_bytes":output.stat().st_size,"elapsed_seconds":time.monotonic()-started,
                  "unique_ids_within_partition_verified":True,"cross_partition_unique_ids_verified":False,
                  "footprint_frame":"full source polygons, without country clipping"})
    (out/"summary.json").write_text(json.dumps(total, indent=2, allow_nan=False)+"\n")
    (out/"native_cells.json").write_text(json.dumps(dict(cell_counts), sort_keys=True)+"\n")
    (out/"coverage_1deg.json").write_text(json.dumps(coverage, sort_keys=True)+"\n")
    return total


if __name__ == "__main__":
    import argparse
    p=argparse.ArgumentParser();p.add_argument("--source",required=True);p.add_argument("--output",required=True)
    p.add_argument("--index",type=int,required=True);p.add_argument("--config",default="config/global_gar15.json")
    p.add_argument("--manifest",default="config/global_overture_manifest.json");p.add_argument("--hazard-dir",required=True)
    args=p.parse_args();m=json.loads(Path(args.manifest).read_text())
    print(json.dumps(run_partition(args.source,args.output,args.config,args.hazard_dir,m["partitions"][args.index])))
