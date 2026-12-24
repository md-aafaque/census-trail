"""Trim, check and write the basemap bundle (only if both checks pass)."""

import json
from pathlib import Path
from typing import Any

from popmap import __version__
from popmap.bundles.basemap import BUNDLE_ID, LAYERS, SOURCE_ID, VERSION
from popmap.bundles.basemap.checks import Trimmed, drawn, validate
from popmap.bundles.basemap.pmtiles import Archive, pack, read, write
from popmap.hashing import sha256_bytes
from popmap.report import git_version, write_report
from popmap.staging import StageError, write_json


def trim(source: Archive) -> bytes:
    """The archive with only the drawn layers. Each layer's own bytes are kept as they are."""
    packed: dict[int, bytes] = {}
    for entry in source.entries:
        if entry.offset not in packed:
            packed[entry.offset] = pack(b"".join(body for _, body in drawn(source.tile(entry))))
    metadata = {
        **source.metadata,
        "vector_layers": [v for v in source.metadata["vector_layers"] if v["id"] in LAYERS],
    }
    return write(source, metadata, ((e.tile_id, e.run, packed[e.offset]) for e in source.entries))


def run(root: Path) -> tuple[dict[str, Any], Path, Path | None]:
    raw = root / "raw" / SOURCE_ID
    record_path = raw / "basemap.json"
    if not record_path.is_file():
        raise StageError(f"{record_path} not found: it records how the extracts were made")
    record = json.loads(record_path.read_text("utf-8"))

    files: list[Trimmed] = []
    inputs = []
    for item in record["files"]:
        path = raw / item["file"]
        data = path.read_bytes() if path.is_file() else b""
        if sha256_bytes(data) != item["sha256"]:
            raise StageError(f"{path} is missing or differs from basemap.json")
        inputs.append({"input": f"{SOURCE_ID}/{item['file']}", "sha256": item["sha256"]})
        source = read(data)
        files.append(Trimmed(item["serve_as"], source, trim(source)))

    report = validate(files)
    manifest = {
        "bundle": BUNDLE_ID,
        "version": VERSION,
        "popmapVersion": __version__,
        "code": git_version(),
        "inputs": inputs,
        "layers": sorted(LAYERS),
        "source": {
            "build": record["build"],
            "basemapVersion": record["basemap_version"],
            "osmReplicationTime": record["osm_replication_time"],
        },
        "licence": record["licence"],
        "files": {f.name: {"sha256": sha256_bytes(f.data), "bytes": len(f.data)} for f in files},
        "validation": "pass",
    }
    written: Path | None = None
    if report["result"] == "pass":
        written = root / "web" / f"{BUNDLE_ID}@{VERSION}"
        written.mkdir(parents=True, exist_ok=True)
        for f in files:
            temporary = written / f"{f.name}.tmp"
            temporary.write_bytes(f.data)
            temporary.replace(written / f.name)
        write_json(written / "manifest.json", manifest)
    _, md_path = write_report(
        report, root / "reports" / BUNDLE_ID, BUNDLE_ID, sha256_bytes(files[0].data)
    )
    return report, md_path, written
